"""Offline tests for the cost optimisations. No API key or browser needed:
model calls are replaced with fakes that return canned responses and usage."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from simulated_web_agent.agent import agent as agent_mod
from simulated_web_agent.agent import context, gpt
from simulated_web_agent.agent import memory as memory_mod
from simulated_web_agent.agent.agent import Agent
from simulated_web_agent.agent.memory import Plan, Thought, _parse_scores
from simulated_web_agent.agent.usage import ledger, usage_from_response
from simulated_web_agent.main.model import AgentPolicy


def fake_response(content="{}", prompt=100, completion=10, cache_read=0, cache_write=0):
    usage = SimpleNamespace(
        prompt_tokens=prompt,
        completion_tokens=completion,
        cache_read_input_tokens=cache_read,
        cache_creation_input_tokens=cache_write,
        prompt_tokens_details=None,
    )
    message = {"content": content}
    choice = SimpleNamespace(message=message, finish_reason="stop")
    return SimpleNamespace(choices=[choice], usage=usage)


@pytest.fixture(autouse=True)
def clean_ledger():
    ledger.total.reset()
    yield
    ledger.total.reset()


# ---------------------------------------------------------------- caching


def test_prompt_cache_marks_system_prompt_on_anthropic_and_bedrock():
    msgs = [
        {"role": "system", "content": "long instructions"},
        {"role": "user", "content": "page"},
    ]
    for provider in ("anthropic", "aws"):
        out = gpt.with_prompt_cache(msgs, provider)
        assert out[0]["content"][0]["cache_control"] == {"type": "ephemeral"}
        assert out[0]["content"][0]["text"] == "long instructions"
        assert out[1] == msgs[1]  # volatile part untouched
    assert msgs[0]["content"] == "long instructions"  # input not mutated


def test_prompt_cache_leaves_openai_alone():
    msgs = [{"role": "system", "content": "x"}, {"role": "user", "content": "y"}]
    assert gpt.with_prompt_cache(msgs, "openai") == msgs


# ---------------------------------------------------------------- usage ledger


def test_async_chat_records_usage_by_purpose(monkeypatch):
    sent = {}

    async def fake_acompletion(**kwargs):
        sent.update(kwargs)
        return fake_response('{"ok": true}', prompt=1000, completion=50, cache_read=800)

    monkeypatch.setattr(gpt, "provider", "aws")  # the LiteLLM path
    monkeypatch.setattr(gpt.chat_router, "acompletion", fake_acompletion)

    out = asyncio.run(
        gpt.async_chat(
            [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}],
            json_mode=True,
            purpose="perceive",
        )
    )
    assert json.loads(out) == {"ok": True}
    assert "cache_control" in sent["messages"][0]["content"][0]

    t = ledger.total.to_dict()["by_purpose"]["perceive"]
    assert (t["calls"], t["input_tokens"], t["output_tokens"], t["cache_read_tokens"]) == (
        1,
        1000,
        50,
        800,
    )


def test_usage_reads_openai_cached_tokens():
    usage = SimpleNamespace(
        prompt_tokens=500,
        completion_tokens=5,
        prompt_tokens_details=SimpleNamespace(cached_tokens=300),
    )
    t = usage_from_response(SimpleNamespace(usage=usage))
    assert t.cache_read_tokens == 300


def test_concurrent_sessions_keep_separate_ledgers():
    async def session(n):
        mine = ledger.start_session()
        for _ in range(n):
            ledger.record("plan", usage_from_response(fake_response(prompt=10)))
            await asyncio.sleep(0)
        return mine

    async def main():
        return await asyncio.gather(
            asyncio.create_task(session(2)), asyncio.create_task(session(5))
        )

    a, b = asyncio.run(main())
    assert a.total().calls == 2
    assert b.total().calls == 5
    assert ledger.total.total().calls == 7


# ---------------------------------------------------------------- memory importance


def test_importance_is_scored_in_batches(monkeypatch):
    calls = []

    async def fake_chat(messages, **kwargs):
        payload = json.loads(messages[1]["content"])
        calls.append(payload)
        assert kwargs["purpose"] == "memory_importance"
        return json.dumps(
            {"scores": [{"id": m["id"], "score": 7} for m in payload["memories"]]}
        )

    monkeypatch.setattr(memory_mod, "async_chat", fake_chat)
    agent = SimpleNamespace(persona="P", intent="I", current_plan=None)

    scores = asyncio.run(memory_mod.score_importance(agent, [f"m{i}" for i in range(45)]))

    assert scores == [7.0] * 45
    # 45 memories used to cost 45 calls, each repeating persona and prompt
    assert len(calls) == 3
    assert all(c["persona"] == "P" for c in calls)


def test_missing_or_invalid_scores_fall_back_to_default():
    raw = json.dumps({"scores": [{"id": 0, "score": 9}, {"id": 2, "score": "bad"}]})
    assert _parse_scores(raw, 3) == [9.0, 5.0, 5.0]
    assert _parse_scores("not json", 2) == [5.0, 5.0]
    assert _parse_scores(json.dumps({"scores": [{"id": 0, "score": 42}]}), 1) == [10.0]


# ---------------------------------------------------------------- slow loop


def test_slow_loop_waits_for_steps_instead_of_spinning():
    async def main():
        policy = AgentPolicy("persona", "intent")
        counts = {"reflect": 0, "wonder": 0, "update": 0}

        async def count(name):
            counts[name] += 1

        policy.agent.reflect = lambda: count("reflect")
        policy.agent.wonder = lambda: count("wonder")
        policy.agent.memory.update = lambda: count("update")

        policy.slow_loop_task = asyncio.create_task(policy.slow_loop())
        await asyncio.sleep(0.05)
        idle = dict(counts)  # the old loop would have run thousands of times here

        policy.new_step.set()
        await asyncio.sleep(0.05)
        after_one_step = dict(counts)

        await policy.close()
        return idle, after_one_step

    idle, after_one_step = asyncio.run(main())
    assert idle == {"reflect": 0, "wonder": 0, "update": 0}
    assert after_one_step == {"reflect": 1, "wonder": 1, "update": 1}


def test_reflect_skips_model_call_when_nothing_is_new(monkeypatch):
    calls = []

    async def fake_chat(*args, **kwargs):
        calls.append(kwargs.get("purpose"))
        return json.dumps({"insights": ["i"]})

    monkeypatch.setattr(agent_mod, "async_chat", fake_chat)

    async def main():
        a = Agent("persona", "intent")
        await a.memory.add_memory_piece(Thought("t", a.memory))
        await a.reflect()  # one new memory: calls the model
        await a.reflect()  # only its own insight is new: no call
        await a.memory.add_memory_piece(Thought("t2", a.memory))
        await a.reflect()  # a new thought: calls again
        return a

    asyncio.run(main())
    assert calls == ["reflect", "reflect"]


# ---------------------------------------------------------------- perceive


def test_perceive_falls_back_only_when_the_observation_list_is_empty(
    monkeypatch, tmp_path
):
    (tmp_path / "api_trace").mkdir()
    context.run_path.set(tmp_path)
    reply = {"observations": []}

    async def fake_chat(messages, **kwargs):
        return json.dumps(reply)

    monkeypatch.setattr(agent_mod, "async_chat", fake_chat)
    a = Agent("persona", "intent")
    asyncio.run(a.perceive("<body/>"))
    assert a.observation == "The page is empty."
    assert [m.content for m in a.memory.memories] == ["The page is empty."]

    del reply["observations"]
    with pytest.raises(KeyError):
        asyncio.run(a.perceive("<body/>"))


# ---------------------------------------------------------------- act targets


def test_act_sends_input_and_select_ids_not_three_copies_of_clickables(
    monkeypatch, tmp_path
):
    (tmp_path / "api_trace").mkdir()
    context.run_path.set(tmp_path)
    captured = {}

    async def fake_chat(messages, **kwargs):
        captured["payload"] = json.loads(messages[1]["content"])
        return json.dumps({"actions": [{"description": "click", "type": "click"}]})

    monkeypatch.setattr(agent_mod, "async_chat", fake_chat)

    async def main():
        a = Agent("persona", "intent")
        a.current_plan = Plan("plan", a.memory, "next step")
        env = {
            "html": "<body/>",
            "clickable_elements": ["buy", "search_input", "size"],
            "input_elements": [{"id": "search_input"}],
            "select_elements": [{"id": "size"}],
        }
        await a.act(env)

    asyncio.run(main())
    targets = captured["payload"]["valid_targets"]
    assert targets == {
        "inputs": ["search_input"],
        "clickable": ["buy", "search_input", "size"],
        "selects": ["size"],
    }
