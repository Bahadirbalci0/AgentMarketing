from types import SimpleNamespace

import pytest

from simulated_web_agent.agent.usage import (
    CostUnknown,
    UsageTotals,
    base_model_name,
    ledger,
    table_cost,
    usage_from_response,
)
from simulated_web_agent.campaign import Study, estimate_cost
from simulated_web_agent.campaign.pricing import cost_factors


def response(model, prompt=1_000_000, completion=0, cached=0):
    return SimpleNamespace(
        model=model,
        usage=SimpleNamespace(
            prompt_tokens=prompt,
            completion_tokens=completion,
            prompt_tokens_details=SimpleNamespace(cached_tokens=cached),
        ),
    )


@pytest.mark.parametrize(
    "name",
    ["gpt-6.1-terra", "openai/gpt-6.1-terra", "gpt-6.1-terra-2026-10-26", "GPT-6.1-Terra-20261026"],
)
def test_dated_snapshot_names_map_to_the_base_model(name):
    assert base_model_name(name) == "gpt-6.1-terra"


def test_table_cost_bills_cached_tokens_at_cached_price():
    # 1M prompt tokens of which 400k cached, 100k output on Terra ($1 / $5 / $0.05)
    cost = table_cost("gpt-6.1-terra-2026-10-26", 1_000_000, 100_000, 400_000)
    assert cost == pytest.approx(0.6 + 0.02 + 0.5)
    assert table_cost("some-unknown-model", 10, 10, 0) is None


def test_dated_openai_response_gets_a_known_cost():
    u = usage_from_response(response("gpt-6.1-terra-2026-10-26", completion=200_000))
    assert u.cost_known and u.cost_usd == pytest.approx(1.0 + 1.0)


def test_unknown_price_stops_a_run_that_has_a_limit():
    totals = usage_from_response(response("mystery-model-9"))
    assert not totals.cost_known
    old = ledger.budget_usd
    try:
        ledger.budget_usd = None
        ledger.record("x", totals)  # no limit: nothing to protect, carry on
        ledger.budget_usd = 5.0
        with pytest.raises(CostUnknown):
            ledger.record("x", totals)
        ledger.record("x", UsageTotals(calls=1, cost_usd=0.01))  # known cost is fine
    finally:
        ledger.budget_usd = old


def test_openai_estimates_are_higher_and_large_model_is_on_par():
    small, large = cost_factors("openai")
    assert small == pytest.approx(10.0) and large == pytest.approx(1.0)
    study = Study(product_name="x", product_description="y", audience="z", personas=40)
    claude, openai = estimate_cost(study), estimate_cost(study, "openai")
    assert openai["expected"] > 3 * claude["expected"]
