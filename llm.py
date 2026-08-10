"""
llm.py — provider-flexible LLM layer.

Reads everything from environment variables (loaded from .env) so you can plug in
whatever API key you have without touching the code:

    LLM_PROVIDER   anthropic | openai
    LLM_API_KEY    your key
    LLM_MODEL      model name for that provider
    LLM_BASE_URL   only for OpenAI-compatible providers (Groq, OpenRouter, ...)
    LLM_MAX_TOKENS max tokens per reply

The rest of the app only calls two things: `is_configured()` and `stream_reply()`.
"""

import os


class LLMError(Exception):
    """Raised when the provider is misconfigured or the API call fails."""


def _cfg():
    return {
        "provider": os.getenv("LLM_PROVIDER", "anthropic").strip().lower(),
        "api_key": os.getenv("LLM_API_KEY", "").strip(),
        "model": os.getenv("LLM_MODEL", "").strip(),
        "base_url": os.getenv("LLM_BASE_URL", "").strip(),
        "max_tokens": int(os.getenv("LLM_MAX_TOKENS", "2000") or "2000"),
    }


def _default_model(provider):
    return "claude-opus-5" if provider == "anthropic" else "gpt-4o-mini"


def is_configured():
    """True once an API key is present in the environment."""
    return bool(_cfg()["api_key"])


def status():
    """Small dict the UI uses to show what's connected (never exposes the key)."""
    c = _cfg()
    return {
        "configured": bool(c["api_key"]),
        "provider": c["provider"],
        "model": c["model"] or _default_model(c["provider"]),
    }


def stream_reply(system, messages):
    """
    Yield the assistant's reply as a stream of text chunks.

    system   : str  — the system prompt (resume context + instructions)
    messages : list — [{"role": "user"|"assistant", "content": str}, ...]
    """
    c = _cfg()
    if not c["api_key"]:
        raise LLMError(
            "No API key found. Copy .env.example to .env and set LLM_API_KEY."
        )

    model = c["model"] or _default_model(c["provider"])

    if c["provider"] == "anthropic":
        yield from _stream_anthropic(c, model, system, messages)
    elif c["provider"] == "openai":
        yield from _stream_openai(c, model, system, messages)
    else:
        raise LLMError(
            f"Unknown LLM_PROVIDER '{c['provider']}'. Use 'anthropic' or 'openai'."
        )


# --------------------------------------------------------------------------- #
#  Anthropic (Claude) — official `anthropic` SDK, streaming + prompt caching
# --------------------------------------------------------------------------- #
def _stream_anthropic(c, model, system, messages):
    try:
        import anthropic
    except ImportError as e:  # pragma: no cover
        raise LLMError("The 'anthropic' package isn't installed. Run: pip install -r requirements.txt") from e

    client = anthropic.Anthropic(api_key=c["api_key"])

    # Mark the (large, stable) resume system prompt as cacheable to cut cost/latency.
    system_blocks = [{
        "type": "text",
        "text": system,
        "cache_control": {"type": "ephemeral"},
    }]

    try:
        with client.messages.stream(
            model=model,
            max_tokens=c["max_tokens"],
            system=system_blocks,
            messages=messages,
        ) as stream:
            for text in stream.text_stream:
                yield text
    except Exception as e:  # surface a clean message to the UI
        raise LLMError(f"Anthropic API error: {e}") from e


# --------------------------------------------------------------------------- #
#  OpenAI + OpenAI-compatible (Groq, OpenRouter, Together, local, ...)
# --------------------------------------------------------------------------- #
def _stream_openai(c, model, system, messages):
    try:
        from openai import OpenAI
    except ImportError as e:  # pragma: no cover
        raise LLMError("The 'openai' package isn't installed. Run: pip install -r requirements.txt") from e

    client = OpenAI(api_key=c["api_key"], base_url=c["base_url"] or None)

    oai_messages = [{"role": "system", "content": system}] + messages

    try:
        stream = client.chat.completions.create(
            model=model,
            messages=oai_messages,
            max_tokens=c["max_tokens"],
            temperature=0.8,  # a little variety so answers don't repeat verbatim
            stream=True,
        )
        for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
    except Exception as e:
        raise LLMError(f"OpenAI API error: {e}") from e
