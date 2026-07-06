"""Provider-agnostic LLM client for BlenderLLM.

Every provider is called over plain HTTPS+JSON with Python's standard library,
so the add-on has zero third-party dependencies and works with any Blender
Python version. Nothing in this module touches bpy — it is safe to call from a
background thread.

Messages are provider-neutral dicts: {"role": "user"|"assistant", "content": str}.
"""

import json
import ssl
import urllib.error
import urllib.request

ANTHROPIC = "ANTHROPIC"
OPENAI = "OPENAI"
GEMINI = "GEMINI"
LOCAL = "LOCAL"

DEFAULT_MODELS = {
    ANTHROPIC: "claude-opus-4-8",
    OPENAI: "gpt-4o",
    GEMINI: "gemini-2.5-flash",
    LOCAL: "llama3.1",
}

DEFAULT_LOCAL_BASE_URL = "http://localhost:11434/v1"


class LLMError(Exception):
    """A request failed; str(err) is a user-presentable message."""


def send_chat(provider, model, system, messages, api_key="", base_url="",
              max_tokens=4096, timeout=120):
    """Send a chat request and return the assistant's text response."""
    if provider == ANTHROPIC:
        url, headers, body = _build_anthropic(model, system, messages, api_key, max_tokens)
    elif provider == GEMINI:
        url, headers, body = _build_gemini(model, system, messages, api_key, max_tokens)
    elif provider in (OPENAI, LOCAL):
        url, headers, body = _build_openai_compatible(
            provider, model, system, messages, api_key, base_url, max_tokens)
    else:
        raise LLMError(f"Unknown provider: {provider}")

    data = _post_json(url, headers, body, timeout)

    if provider == ANTHROPIC:
        return _parse_anthropic(data)
    if provider == GEMINI:
        return _parse_gemini(data)
    return _parse_openai_compatible(data)


# --- Anthropic (Messages API) ---

def _build_anthropic(model, system, messages, api_key, max_tokens):
    if not api_key:
        raise LLMError("No Anthropic API key set. Add one in the add-on preferences.")
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    body = {
        "model": model,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": m["role"], "content": m["content"]} for m in messages],
    }
    return url, headers, body


def _parse_anthropic(data):
    if data.get("stop_reason") == "refusal":
        raise LLMError("The model declined this request (safety refusal). "
                       "Try rephrasing your prompt.")
    parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
    text = "".join(parts).strip()
    if not text:
        raise LLMError("The model returned an empty response.")
    return text


# --- OpenAI and OpenAI-compatible local servers (Ollama, LM Studio, ...) ---

def _build_openai_compatible(provider, model, system, messages, api_key, base_url,
                             max_tokens):
    if provider == OPENAI:
        if not api_key:
            raise LLMError("No OpenAI API key set. Add one in the add-on preferences.")
        base = "https://api.openai.com/v1"
    else:
        base = (base_url or DEFAULT_LOCAL_BASE_URL).rstrip("/")
    url = f"{base}/chat/completions"
    headers = {"content-type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    body = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": system}]
                    + [{"role": m["role"], "content": m["content"]} for m in messages],
    }
    return url, headers, body


def _parse_openai_compatible(data):
    try:
        text = (data["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError, TypeError):
        raise LLMError("Unexpected response format from the server.")
    if not text:
        raise LLMError("The model returned an empty response.")
    return text


# --- Google Gemini ---

def _build_gemini(model, system, messages, api_key, max_tokens):
    if not api_key:
        raise LLMError("No Gemini API key set. Add one in the add-on preferences.")
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{model}:generateContent")
    headers = {"x-goog-api-key": api_key, "content-type": "application/json"}
    contents = []
    for m in messages:
        role = "model" if m["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": m["content"]}]})
    body = {
        "system_instruction": {"parts": [{"text": system}]},
        "contents": contents,
        "generationConfig": {"maxOutputTokens": max_tokens},
    }
    return url, headers, body


def _parse_gemini(data):
    try:
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts).strip()
    except (KeyError, IndexError, TypeError):
        feedback = data.get("promptFeedback", {})
        if feedback.get("blockReason"):
            raise LLMError(f"Gemini blocked the request: {feedback['blockReason']}")
        raise LLMError("Unexpected response format from Gemini.")
    if not text:
        raise LLMError("The model returned an empty response.")
    return text


# --- HTTP ---

def _post_json(url, headers, body, timeout):
    payload = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=ctx) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        raise LLMError(_describe_http_error(err))
    except urllib.error.URLError as err:
        raise LLMError(f"Could not reach the server: {err.reason}")
    except TimeoutError:
        raise LLMError(f"The request timed out after {timeout}s.")
    except json.JSONDecodeError:
        raise LLMError("The server returned a response that is not valid JSON.")


def _describe_http_error(err):
    detail = ""
    try:
        error_body = json.loads(err.read().decode("utf-8", errors="replace"))
        detail = (error_body.get("error", {}).get("message")
                  or error_body.get("message") or "")
    except Exception:
        pass
    hints = {
        401: "Invalid API key. Check the key in the add-on preferences.",
        403: "The API key does not have permission for this model.",
        404: "Model not found. Check the model name in the add-on preferences.",
        429: "Rate limit exceeded. Wait a moment and try again.",
        529: "The service is overloaded. Try again shortly.",
    }
    hint = hints.get(err.code, f"The server returned HTTP {err.code}.")
    return f"{hint} {detail}".strip()
