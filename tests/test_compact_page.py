import asyncio
import json

import pytest

from simulated_web_agent.agent import agent as agent_mod
from simulated_web_agent.agent import context
from simulated_web_agent.agent.agent import Agent
from simulated_web_agent.executor.compact import (
    FORMAT_NOTE,
    compact_html,
    semantic_ids,
)

# Shaped like the parser's output: one line, wrapper divs, semantic ids.
PRODUCTS = "".join(
    f'<li><div><a parser-semantic-id="product{i}" parser-clickable="true" '
    f'title="Product {i}">Product {i}</a><p>£{10 + i}.99</p><p>In stock</p>'
    f'<button parser-semantic-id="add_to_basket{i}" parser-clickable="true" '
    f'type="submit">Add to basket</button></div></li>'
    for i in range(20)
)
PAGE = (
    '<html><body parser-is-focused="true"><header><div><a parser-semantic-id="home" '
    'parser-clickable="true">Home</a></div></header><div><form method="get">'
    '<input parser-semantic-id="search" type="text" value="" placeholder="Search" '
    'parser-can-edit="true"><select parser-semantic-id="sort" parser-value="price">'
    '<option parser-semantic-id="sort.price" value="price">Price</option></select>'
    '<input parser-semantic-id="in_stock" type="checkbox" checked></form>'
    f"<ul>{PRODUCTS}</ul></div></body></html>"
)


def test_every_semantic_id_survives():
    out = compact_html(PAGE)
    ids = semantic_ids(PAGE)
    assert len(ids) == 45
    for i in ids:
        assert f"#{i}" in out


def test_text_and_input_state_are_kept():
    out = compact_html(PAGE)
    assert "[a#product3! title=Product 3] Product 3" in out
    assert "£13.99" in out
    assert "[input#search type=text value= placeholder=Search parser-can-edit=true]" in out
    assert "[input#in_stock type=checkbox checked]" in out
    assert "parser-value=price" in out


def test_compact_is_much_smaller():
    out = compact_html(PAGE)
    assert len(out) < 0.6 * len(PAGE)


def test_bad_input_is_returned_unchanged():
    assert compact_html("") == ""
    assert compact_html("plain text") == "plain text"


@pytest.mark.parametrize("fmt", ["html", "compact"])
def test_agent_sends_page_in_configured_format(monkeypatch, tmp_path, fmt):
    (tmp_path / "api_trace").mkdir()
    context.run_path.set(tmp_path)
    monkeypatch.setattr(agent_mod, "observation_format", fmt)
    sent = {}

    async def fake_chat(messages, **kwargs):
        sent["system"] = messages[0]["content"]
        sent["user"] = json.loads(messages[1]["content"])
        return json.dumps({"observations": ["a page"]})

    monkeypatch.setattr(agent_mod, "async_chat", fake_chat)
    asyncio.run(Agent("persona", "intent").perceive(PAGE))

    if fmt == "compact":
        assert sent["user"] == compact_html(PAGE)
        assert sent["system"].endswith(FORMAT_NOTE)
    else:
        assert sent["user"] == PAGE
        assert FORMAT_NOTE not in sent["system"]
