"""The default Claude provider, tested against a fake SDK client."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from simulated_web_agent.agent import anthropic_provider as ap
from simulated_web_agent.agent import gpt
from simulated_web_agent.agent.usage import BudgetExceeded, ledger


class FakeMessages:
    def __init__(self, text='{"ok": true}', model="claude-haiku-5-5"):
        self.requests = []
        self.text = text
        self.model = model

    async def create(self, **request):
        self.requests.append(request)
        return SimpleNamespace(
            model=self.model,
            content=[
                SimpleNamespace(type="thinking", thinking="..."),
                SimpleNamespace(type="text", text=self.text),
            ],
            usage=SimpleNamespace(
                input_tokens=200,
                cache_read_input_tokens=1000,
                cache_creation_input_tokens=0,
                output_tokens=100,
            ),
        )


@pytest.fixture
def fake_client(monkeypatch):
    messages = FakeMessages()
    monkeypatch.setattr(ap, "_client", SimpleNamespace(messages=messages))
    monkeypatch.setattr(gpt, "provider", "anthropic")
    ledger.total.reset()
    ledger.budget_usd = None
    yield messages
    ledger.total.reset()
    ledger.budget_usd = None


def call(**kw):
    msgs = [{"role": "system", "content": "rules"}, {"role": "user", "content": "page"}]
    return asyncio.run(gpt.async_chat(msgs, json_mode=True, **kw))


def test_request_uses_current_model_adaptive_thinking_and_cached_system(fake_client):
    out = call(purpose="perceive")
    assert json.loads(out) == {"ok": True}  # thinking block is not in the answer
    req = fake_client.requests[0]
    assert req["model"] == "claude-haiku-5-5"
    assert req["thinking"] == {"type": "adaptive"}
    assert req["output_config"] == {"effort": "low"}
    assert req["system"] == [
        {"type": "text", "text": "rules", "cache_control": {"type": "ephemeral"}}
    ]
    assert req["messages"] == [{"role": "user", "content": "page"}]
    assert req["max_tokens"] <= ap.MAX_TOKENS_CAP
    assert "temperature" not in req


def test_large_calls_use_the_large_model_and_purpose_effort(fake_client):
    call(model="large", purpose="plan")
    req = fake_client.requests[0]
    assert req["model"] == "claude-sonnet-5-5"
    assert req["output_config"] == {"effort": "medium"}


def test_cost_counts_cached_reads_at_the_cached_price(fake_client):
    call(purpose="perceive")
    t = ledger.total.to_dict()["by_purpose"]["perceive"]
    assert t["input_tokens"] == 1200 and t["cache_read_tokens"] == 1000
    # 200 fresh * 0.10 + 1000 cached * 0.01 + 100 out * 0.50, per million
    assert t["cost_usd"] == pytest.approx((200 * 0.10 + 1000 * 0.01 + 100 * 0.50) / 1e6)


def test_budget_stops_calls_without_retrying(fake_client):
    ledger.budget_usd = 0.00001
    call(purpose="perceive")  # spends ~$0.00008, over the limit
    with pytest.raises(BudgetExceeded):
        call(purpose="perceive")
    assert len(fake_client.requests) == 1


def test_missing_key_fails_fast(monkeypatch):
    monkeypatch.setattr(ap, "_client", None)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(gpt, "provider", "anthropic")
    with pytest.raises(ap.MissingApiKey):
        call(purpose="perceive")
