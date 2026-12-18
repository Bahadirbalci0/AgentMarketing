import asyncio
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, cast

# anthropic import for claude computer use
import anthropic
import yaml
from anthropic.types.beta import (
    BetaContentBlockParam,
    BetaTextBlock,
    BetaTextBlockParam,
    BetaToolUseBlockParam,
)

# client and model for claude compute use tool
from dotenv import load_dotenv

# from litellm import drop_params, token_counter
from litellm import register_model
from litellm.router import Router

from . import anthropic_provider, context, local_embeddings
from .usage import BudgetExceeded, ledger, usage_from_response

# "anthropic" (default: Claude API directly, local embeddings, only an
# ANTHROPIC_API_KEY needed), "openai" or "aws" (both through LiteLLM).
provider = "anthropic"
# "local" computes embeddings on this machine; "provider" uses the chat
# provider's embedding model (OpenAI or Bedrock). Anthropic always uses local.
embedding_provider = "local"

# Mark the system prompt as a cache breakpoint on providers that support it
# (Anthropic, Bedrock). Every agent step re-sends the same long system prompts,
# so cached reads are billed at a fraction of the input price. Prompts shorter
# than the model's minimum cacheable length are processed normally.
prompt_caching = True
CACHING_PROVIDERS = {"anthropic", "aws"}

prompt_dir = Path(__file__).parent.absolute() / "shop_prompts"

# Keep cost tracking available with the project's pinned LiteLLM release.
register_model({
    model: {
        "litellm_provider": "openai",
        "mode": "chat",
        "input_cost_per_token": input_price / 1_000_000,
        "output_cost_per_token": output_price / 1_000_000,
        "cache_read_input_token_cost": cached_price / 1_000_000,
    }
    for model, input_price, output_price, cached_price in (
        ("gpt-6.1-terra", 1.0, 5.0, 0.05),
        ("gpt-6.2-sol", 2.0, 10.0, 0.10),
    )
})

chat_router = Router(
    model_list=[
        {
            "model_name": "openai",
            "litellm_params": {
                "model": "openai/gpt-6.1-terra",
                "extra_body": {"reasoning_effort": "low"},
            },
        },
        {
            "model_name": "aws",
            "litellm_params": {
                "model": "bedrock/global.anthropic.claude-haiku-4-5-20251001-v1:0",
                "thinking": {
                    "type": "disabled",
                },
            },
        },
        {
            "model_name": "anthropic",
            "litellm_params": {
                "model": "anthropic/claude-sonnet-4-20250514",
            },
        },
        {
            "model_name": "openai_thinking",
            "litellm_params": {
                "model": "openai/gpt-6.1-terra",
                "extra_body": {"reasoning_effort": "high"},
            },
        },
        {
            "model_name": "aws_thinking",
            "litellm_params": {
                "model": "bedrock/global.anthropic.claude-sonnet-4-5-20250929-v1:0",
                "thinking": {
                    "type": "enabled",
                    "budget_tokens": 32000,
                },
            },
        },
        {
            "model_name": "anthropic_thinking",
            "litellm_params": {
                "model": "anthropic/claude-sonnet-4-20250514",
                "thinking": {
                    "type": "enabled",
                    "budget_tokens": 32000,
                },
            },
        },
    ]
)

slow_chat_router = Router(
    model_list=[
        {
            "model_name": "openai",
            "litellm_params": {"model": "openai/gpt-6.2-sol", "extra_body": {"reasoning_effort": "low"}},
        },
        {
            "model_name": "aws",
            "litellm_params": {
                "model": "bedrock/global.anthropic.claude-sonnet-4-5-20250929-v1:0",
                "thinking": {
                    "type": "disabled",
                },
            },
        },
        {
            "model_name": "anthropic",
            "litellm_params": {
                "model": "anthropic/claude-sonnet-4-20250514",
            },
        },
        {
            "model_name": "openai_thinking",
            "litellm_params": {"model": "openai/gpt-6.2-sol", "extra_body": {"reasoning_effort": "high"}},
        },
        {
            "model_name": "aws_thinking",
            "litellm_params": {
                "model": "bedrock/global.anthropic.claude-sonnet-4-5-20250929-v1:0",
                "thinking": {
                    "type": "enabled",
                    "budget_tokens": 32000,
                },
            },
        },
        {
            "model_name": "anthropic_thinking",
            "litellm_params": {
                "model": "anthropic/claude-sonnet-4-20250514",
                "thinking": {
                    "type": "enabled",
                    "budget_tokens": 32000,
                },
            },
        },
    ]
)

embed_router = Router(
    model_list=[
        {
            "model_name": "openai",
            "litellm_params": {"model": "openai/text-embedding-3-small"},
        },
        {
            "model_name": "aws",
            "litellm_params": {
                "model": "bedrock/cohere.embed-english-v3",
                "input_type": "search_document",
                "truncate": "END",
            },
        },
    ]
)


load_dotenv()  # load API keys from .env
anthropic_model = anthropic_provider.LARGE_MODEL

# Errors that a retry cannot fix: stop at once instead of paying for retries.
NON_RETRYABLE = (BudgetExceeded, anthropic_provider.MissingApiKey, anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.NotFoundError, anthropic.BadRequestError)  # fmt: skip


def async_retry(times=10):
    def func_wrapper(f):
        async def wrapper(*args, **kwargs):
            wait = 1
            max_wait = 5
            last_exc = None
            for _ in range(times):
                # noinspection PyBroadException
                try:
                    return await f(*args, **kwargs)
                except NON_RETRYABLE:
                    raise
                except Exception as exc:
                    last_exc = exc
                    print("got exc", exc)
                    await asyncio.sleep(wait)
                    wait = min(wait * 2, max_wait)
                    pass
            if last_exc:
                raise last_exc

        return wrapper

    return func_wrapper


def retry(times=10):
    def func_wrapper(f):
        def wrapper(*args, **kwargs):
            wait = 1
            max_wait = 5
            last_exc = None
            for _ in range(times):
                # noinspection PyBroadException
                try:
                    return f(*args, **kwargs)
                except NON_RETRYABLE:
                    raise
                except Exception as exc:
                    print("got exc", exc)
                    last_exc = exc
                    # await asyncio.sleep(wait)
                    time.sleep(wait)
                    wait = min(wait * 2, max_wait)
                    pass
            if last_exc:
                raise last_exc

        return wrapper

    return func_wrapper


def apply_config(cfg) -> None:
    """Read provider, embedding and budget settings from a Hydra/OmegaConf config."""
    global provider, embedding_provider
    provider = cfg.get("llm_provider", provider)
    embedding_provider = cfg.get("embedding_provider", embedding_provider)
    if ledger.budget_override is None:  # a limit set in the app wins over the file
        budget = cfg.get("budget_usd", None)
        ledger.budget_usd = float(budget) if budget is not None else None


def with_prompt_cache(messages, provider_name=None):
    """Return messages with a cache breakpoint on the system prompt.

    Only the system message is marked: it is the long, identical prefix that
    every call of the same kind shares. The volatile part (page, memories)
    stays after the breakpoint, so it never invalidates the cached prefix.
    """
    provider_name = provider_name or provider
    if not prompt_caching or provider_name not in CACHING_PROVIDERS:
        return messages
    out = []
    for i, m in enumerate(messages):
        if i == 0 and m.get("role") == "system" and isinstance(m.get("content"), str):
            m = {
                **m,
                "content": [
                    {
                        "type": "text",
                        "text": m["content"],
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
            }
        out.append(m)
    return out


def _extract_json_string(text: str) -> str:
    import regex

    # Improved pattern to match JSON objects. Note: This is still not foolproof for deeply nested or complex JSON.
    json_pattern = r"\{(?:[^{}]*|(?R))*\}"
    matches = regex.findall(json_pattern, text, regex.DOTALL)
    if matches:
        return matches[0]
    else:
        raise Exception("No JSON object found in the response")


@async_retry()
async def async_chat(
    messages,
    model="small",
    json_mode=False,
    log=True,
    max_tokens=64000,
    enable_thinking=None,
    purpose=None,
    **kwargs,
):
    """
    Async chat completion that returns the string LLM output.

    For model and provider information, check the head of /src/simulated_web_agent/agent/gpt.py.

    To add your own preferred LLM for chat completion, simply add the model into each of the liteLLM routers,
    and change the provider global variable to your custom provider.

    Args:
        model: "small" for lightweight version of the model
        json_mode: whether the result should be in json deserializable
        log: whether to log the output
        max_tokens: the maximum number of tokens
        enable_thinking: whether to enable thinking, if supported (supported by bedrock and anthropic, not supported by openai)
        purpose: label used to account tokens and cost in the usage ledger (e.g. "perceive")

    Returns:
        A single string object outputted by the LLM.
    """

    if context.api_call_manager.get() and log:
        context.api_call_manager.get().request.append(messages)

    ledger.check_budget()
    if provider == "anthropic":
        content, usage = await anthropic_provider.complete(
            messages,
            size="small" if model == "small" else "large",
            purpose=purpose,
            max_tokens=max_tokens,
        )
        # Record before parsing: a call whose JSON fails and is retried was still paid for.
        ledger.record(purpose, usage)
    else:
        router = chat_router if model == "small" else slow_chat_router
        call_kwargs: Dict[str, Any] = dict(**kwargs)
        if enable_thinking:
            router_model = provider + "_thinking"
        else:
            router_model = provider
        if provider == "openai":
            call_kwargs.setdefault("max_completion_tokens", max_tokens)
            max_tokens = None
            # LiteLLM may have cached a client before the web app saved a new key.
            if key := os.getenv("OPENAI_API_KEY"):
                call_kwargs.setdefault("api_key", key)
            if json_mode:
                call_kwargs["response_format"] = {"type": "json_object"}
        response = await router.acompletion(
            model=router_model,
            messages=with_prompt_cache(messages),
            max_tokens=max_tokens,
            drop_params=True,  # do not forward unused params, such as thinking for openai
            **call_kwargs,
            tools=None,
        )
        ledger.record(purpose, usage_from_response(response))
        content = response.choices[0].message.get("content", "")

        finish_reason = response.choices[0].finish_reason
        if finish_reason != "stop":
            print("finish_reason:", finish_reason)
            print("content:", content)
            print("response:", response)

    if context.api_call_manager.get() and log:
        context.api_call_manager.get().response.append(content)

    if json_mode:
        # Extract JSON substring from the content
        try:
            json_str = _extract_json_string(content)
            _ = json.loads(json_str)
            return json_str
        except Exception as e:
            print(e)
            print(content)
            raise Exception("Invalid JSON in response") from e
    return content


@retry()
def chat(
    messages,
    model="small",
    enable_thinking=None,
    json_mode=False,
    purpose=None,
    **kwargs,
) -> str:
    """
    Returns LLM text completion given list of formatted messages.

    Args:
        model: set to "small" to use the lightweight version of the chat model.
        messages: List of previous messages
        enable_thinking: Whether to enable thinking or not. Pass in an integer for custom thinking budget.
        json_mode: Whether to enable JSON mode or not.

    Returns:
        String output of the LLM model
    """

    ledger.check_budget()
    if provider == "anthropic":
        content, usage = asyncio.run(
            anthropic_provider.complete(
                messages, size="small" if model == "small" else "large", purpose=purpose
            )
        )
        ledger.record(purpose, usage)
        return content

    router = chat_router if model == "small" else slow_chat_router
    call_kwargs: Dict[str, Any] = dict(**kwargs)
    if enable_thinking:
        call_kwargs["thinking"] = {
            "type": "enabled",
            "budget_tokens": enable_thinking
            if isinstance(enable_thinking, int)
            else 1024,
        }
    if provider == "openai":
        if key := os.getenv("OPENAI_API_KEY"):
            call_kwargs.setdefault("api_key", key)
        if json_mode:
            call_kwargs["response_format"] = {"type": "json_object"}

    try:
        response = router.completion(
            model=provider,
            messages=with_prompt_cache(messages),
            drop_params=True,  # do not forward unused params, such as thinking for openai
            **call_kwargs,
        )
        ledger.record(purpose, usage_from_response(response))
        return response.choices[0].message["content"]
    except Exception as e:
        print(messages)
        print(e)
        raise e


async def embed_text(texts: list[str]) -> list[list[float]]:
    """
    Embed a list of texts using the provider configured in /src/simulated_web_agent/agent/gpt.py

    Returns:
        List of list[float] representing each of the embedded texts
    """
    if provider == "anthropic" or embedding_provider == "local":
        return await local_embeddings.embed(texts)
    try:
        response = await embed_router.aembedding(model=provider, input=texts)
        ledger.record("embedding", usage_from_response(response))
        return [e["embedding"] for e in response.data]
    except Exception as e:
        print(texts)
        print(e)
        raise e


def chat_anthropic_computer_use(
    messages,
    system: BetaTextBlockParam,
    model=anthropic_model,
    screen_width: int = 1024,
    screen_height: int = 768,
) -> (list[BetaToolUseBlockParam], list[Dict, Any]):
    """
    Given a system block and JSON messages, return the tool use block generated by the computer use tool
    """
    response = anthropic.Anthropic().beta.messages.create(
        model=model,
        max_tokens=1024,
        tools=[
            {
                "type": "computer_20250124",
                "name": "computer",
                "display_width_px": screen_width,
                "display_height_px": screen_height,
                "display_number": 1,
            },
            {
                "name": "web_browser",
                "description": "High-level browser controls",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": [
                                "switch_tab",
                                "forward",
                                "back",
                                "new_tab",
                                "goto_url",
                                "close_tab",
                                "terminate",
                            ],
                        },
                        "tab_index": {
                            "type": "integer",
                            "minimum": 0,
                            "description": "Zero-based index for switch_tab and close_tab",
                        },
                        "url": {
                            "type": "string",
                            "description": "URL input, only required for goto_url and new_tab",
                        },
                    },
                    "required": ["action"],
                },
            },
        ],
        system=[system],
        messages=messages,
        betas=["computer-use-2025-01-24"],
    )

    return response


def load_prompt(prompt_name):
    p = prompt_dir / f"{prompt_name}.txt"
    return open(p, "r", encoding="utf-8").read()
