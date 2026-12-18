import asyncio
import json
import logging
from abc import ABC, abstractmethod
from math import exp

import json_fix
import numpy as np
import openai

from . import context, gpt
from .gpt import async_chat, embed_text, load_prompt

MEMORY_IMPORTANCE_PROMPT = load_prompt("memory_importance_batch")
# Memories scored per call. One call per batch instead of one per memory means
# the prompt, persona, intent and plan are sent once per batch, not per memory.
IMPORTANCE_BATCH_SIZE = 20
DEFAULT_IMPORTANCE = 5  # on the 1-10 scale, used when a score is missing
logger = logging.getLogger(__name__)


def _parse_scores(raw: str, n: int) -> list[float]:
    """Map a batch response to n scores; missing or invalid ones get the default."""
    scores = [float(DEFAULT_IMPORTANCE)] * n
    try:
        entries = json.loads(raw).get("scores", [])
    except Exception:
        logger.warning("Importance batch returned invalid JSON; using defaults")
        return scores
    seen = set()
    for pos, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        idx = entry.get("id", pos)
        try:
            idx = int(idx)
            score = float(entry["score"])
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= idx < n:
            scores[idx] = min(max(score, 1.0), 10.0)
            seen.add(idx)
    if len(seen) < n:
        logger.warning(
            "Importance batch scored %d of %d memories; defaults for the rest",
            len(seen),
            n,
        )
    return scores


async def score_importance(agent, contents: list[str]) -> list[float]:
    """Score memories in batches. Returns raw 1-10 scores, one per memory."""
    plan = agent.current_plan.content if agent.current_plan else None
    batches = [
        contents[i : i + IMPORTANCE_BATCH_SIZE]
        for i in range(0, len(contents), IMPORTANCE_BATCH_SIZE)
    ]

    async def score_batch(batch: list[str]) -> list[float]:
        request = [
            {"role": "system", "content": MEMORY_IMPORTANCE_PROMPT},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "persona": agent.persona,
                        "intent": agent.intent,
                        "plan": plan,
                        "memories": [
                            {"id": i, "memory": c} for i, c in enumerate(batch)
                        ],
                    }
                ),
            },
        ]
        raw = await async_chat(
            request, json_mode=True, log=False, purpose="memory_importance"
        )
        return _parse_scores(raw, len(batch))

    results = await asyncio.gather(*[score_batch(b) for b in batches])
    return [score for batch_scores in results for score in batch_scores]


class Memory:
    memories: list["MemoryPiece"] = []
    embeddings: np.ndarray
    importance: np.ndarray
    timestamp: int

    def __init__(self, agent):
        self.memories = []
        self.embeddings = np.array([])
        self.importance = np.array([])
        self.timestamp = 0
        self.agent = agent
        self.read_lock = asyncio.Lock()
        self.write_lock = asyncio.Lock()

        # NEW: track counts
        self.added_since_last_update: int = 0
        self.add_count_history: list[int] = []

    async def add_memory_piece(self, memory_piece):
        # async with self.update_lock:
        memory_piece.timestamp = self.timestamp
        self.memories.append(memory_piece)
        # NEW: increment and log
        self.added_since_last_update += 1
        logger.debug(
            f"Memory added (+1). Queued since last update = {self.added_since_last_update}; "
            f"total pieces = {len(self.memories)}"
        )

    def __getstate__(self):
        state = self.__dict__.copy()
        del state["read_lock"]
        del state["write_lock"]
        return state

    def __setstate__(self, state):
        self.__dict__ = state
        self.read_lock = asyncio.Lock()
        self.write_lock = asyncio.Lock()

    async def update(self):
        async with self.write_lock:
            if self.embeddings is not None and len(self.memories) == len(
                self.embeddings
            ):
                # nothing new to process
                return

            logger.info(
                "Updating memory: computing embeddings & importance for new pieces"
            )

            async def get_embeddings():
                # first get memories with no embeddings
                start_idx = len(self.embeddings) if self.embeddings is not None else 0
                memory_to_embed = self.memories[start_idx:]
                if not memory_to_embed:
                    return np.array([]), 0
                inputs = [m.content for m in memory_to_embed]
                embeds = await embed_text(inputs)
                embeds = np.array(embeds)
                for i, m in enumerate(memory_to_embed):
                    m.embedding = embeds[i]
                return embeds, len(memory_to_embed)

            async def update_importance():
                # update importance for new items
                start_idx = (
                    len(self.importance)
                    if isinstance(self.importance, np.ndarray)
                    else 0
                )
                memory_to_update = self.memories[start_idx:]
                if not memory_to_update:
                    return np.array([]), 0
                new_importance = await score_importance(
                    self.agent, [m.content for m in memory_to_update]
                )
                new_importance = np.array(new_importance) / 10
                for i, m in enumerate(memory_to_update):
                    m.importance = new_importance[i]
                return new_importance, len(memory_to_update)

            (embeds, n_embeds), (new_importance, n_imps) = await asyncio.gather(
                get_embeddings(), update_importance()
            )

            async with self.read_lock:
                # merge embeddings
                if self.embeddings.size == 0:
                    self.embeddings = embeds
                elif embeds.size > 0:
                    self.embeddings = np.concatenate([self.embeddings, embeds])

                # merge importance
                if (
                    not isinstance(self.importance, np.ndarray)
                    or self.importance.size == 0
                ):
                    self.importance = new_importance
                elif new_importance.size > 0:
                    self.importance = np.concatenate([self.importance, new_importance])

            # NEW: summary logging and bookkeeping
            processed = max(n_embeds, n_imps)
            self.add_count_history.append(processed)
            logger.info(
                f"Updated memory: +{processed} new piece(s) this cycle "
                f"(embeddings: +{n_embeds}, importance: +{n_imps}). "
                f"Totals — pieces={len(self.memories)}, "
                f"embedded={self.embeddings.shape[0] if self.embeddings.size else 0}, "
                f"with_importance={self.importance.shape[0] if isinstance(self.importance, np.ndarray) else 0}"
            )
            # reset the counter now that we've processed the batch
            self.added_since_last_update = 0

    async def retrieve(
        self,
        query,
        n=20,
        include_recent_observation=False,
        include_recent_action=False,
        include_recent_plan=False,
        include_recent_thought=False,
        trigger_update=True,
        kind_weight={},
    ):
        if trigger_update:
            await self.update()
        async with self.read_lock:
            results = []
            if include_recent_observation:
                # must include the most recent observation
                results += [
                    m
                    for m in self.memories
                    if m.kind == "observation" and m.timestamp >= self.timestamp - 3
                ]
            if include_recent_action:
                # must include the most recent action
                results += [
                    m
                    for m in self.memories
                    if m.kind == "action" and m.timestamp >= self.timestamp - 5
                ]
            if include_recent_plan:
                results += [
                    m
                    for m in self.memories
                    if m.kind == "plan" and m.timestamp >= self.timestamp - 5
                ]
            if include_recent_thought:
                results += [
                    m
                    for m in self.memories
                    if m.kind == "thought" and m.timestamp >= self.timestamp - 5
                ]
            # make a copy for read
            # embedding = self.embeddings.copy()
            # importance = self.importance.copy()
            # memories = [m for m in self.memories]
            if self.embeddings.size == 0:
                if context.api_call_manager.get():
                    context.api_call_manager.get().retrieve_result.append(results)
                return results

            query_embedding = (await embed_text([query]))[0]
            similarities = np.dot(self.embeddings, query_embedding)
            recencies = np.array([m.timestamp - self.timestamp for m in self.memories])
            recencies = np.exp(recencies)
            kind_weights = np.array([kind_weight.get(m.kind, 1) for m in self.memories])
            # print(similarities.size, recencies.size, self.importance.size)
            smallest_size = min(similarities.size, recencies.size, self.importance.size)
            scores = (
                similarities[:smallest_size]
                + recencies[:smallest_size]
                + self.importance[:smallest_size]
            ) * kind_weights[:smallest_size]
            # scores = (similarities + recencies + self.importance) * kind_weights
            top_indices = np.argsort(-scores)[:n]
            results += [self.memories[i] for i in top_indices]
            if context.api_call_manager.get():
                context.api_call_manager.get().retrieve_result.append(results)
            return results


class MemoryPiece(ABC):
    kind: str
    content: str
    embedding: np.ndarray
    importance: float
    memory: Memory
    timestamp: int

    def __init__(self, content, memory):
        self.kind = self.__class__.__name__.lower()
        self.embedding = np.array([])  # Initialize with an empty numpy array
        self.importance = -1
        self.memory = memory
        self.content = content
        # self.memory.add_memory_piece(self)

    def __json__(self):
        return {
            "kind": self.kind,
            "content": self.content,
            "timestamp": self.timestamp,
            "importance": self.importance,
        }


class Observation(MemoryPiece):
    original: str

    def __init__(self, content, memory, original):
        super().__init__(content, memory)
        self.original = original


class Reflection(MemoryPiece):
    def __init__(self, content, memory):
        super().__init__(content, memory)


class Plan(MemoryPiece):
    next_step: str

    def __init__(self, content, memory, next_step):
        super().__init__(content, memory)
        self.next_step = next_step


class Action(MemoryPiece):
    raw_action: dict

    def __init__(self, content, memory, raw_action):
        super().__init__(content, memory)
        self.raw_action = raw_action


class Thought(MemoryPiece):
    def __init__(self, content, memory):
        super().__init__(content, memory)
