import asyncio
import json
import logging
from pathlib import Path
from typing import Any, Callable, Optional

from ..agent.gpt import async_chat
from ..agent.gpt import load_prompt

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


async def run_survey(
    trace_dirs: list[Path],
    questionnaire: dict[str, Any],
    *,
    concurrency: int = 4,
    on_progress: Optional[Callable[[int, int], None]] = None,
) -> list[dict[str, Any]]:
    """
    Answer the questionnaire from each session's memory_trace.json. Writes
    survey_result.json into each trace folder and returns the answers.
    """
    SURVEY_PROMPT = load_prompt("survey")

    def _safe_json_loads(text: str) -> Any:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            logger.warning("Model did not return valid JSON; returning raw text.")
            return {"raw": text}

    async def _generate_response_dict(trace_dir: Path) -> dict[str, Any]:
        # System prompt from your prompt loader; user content is questionnaire + memory
        memory_str = (trace_dir / "memory_trace.json").read_text(encoding="utf-8")
        request = [
            {"role": "system", "content": SURVEY_PROMPT},
            {
                "role": "user",
                "content": json.dumps(questionnaire) + "\n" + memory_str,
            },
        ]
        result_text = await async_chat(request, json_mode=True, purpose="survey")
        return _safe_json_loads(result_text)

    total = len(trace_dirs)
    done = 0
    lock = asyncio.Lock()

    # Initial ping so UI can set up the bar
    if on_progress:
        try:
            on_progress(done, total)
        except Exception:  # progress should never crash the job
            logger.warning("progress callback failed", exc_info=True)

    sem = asyncio.Semaphore(concurrency)

    async def _one(trace_dir: Path):
        nonlocal done
        async with sem:
            res = await _generate_response_dict(trace_dir)
            (trace_dir / "survey_result.json").write_text(
                json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8"
            )

        async with lock:
            done += 1
            if on_progress:
                try:
                    on_progress(done, total)
                except Exception:
                    logger.warning("progress callback failed", exc_info=True)

        return res

    tasks = [_one(trace_dir) for trace_dir in trace_dirs]
    results: list[dict[str, Any]] = []
    if tasks:
        for fut in asyncio.as_completed(tasks):
            try:
                results.append(await fut)
            except Exception as e:
                logger.exception("Error processing a memory trace: %s", e)
    return results
