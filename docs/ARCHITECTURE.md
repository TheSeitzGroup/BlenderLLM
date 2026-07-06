# BlenderLLM Architecture

BlenderLLM is a Blender add-on that adds a chat panel to the 3D View sidebar.
The user describes what they want in natural language; the selected LLM
(Anthropic Claude, OpenAI GPT, Google Gemini, or a local OpenAI-compatible
server) responds with Blender Python, which the user reviews and runs.

## Design principles

1. **Zero dependencies.** Every provider is called over plain HTTPS+JSON using
   Python's standard library (`urllib.request`). Blender ships its own Python
   and end users cannot `pip install`, so vendoring SDKs (as the original
   BlenderGPT fork did — ~40MB of Python-3.9 Windows binaries) is fragile by
   construction. The whole add-on is a few small `.py` files.
2. **Never block the UI.** HTTP requests run in a background thread; results
   are handed back to the main thread through a `queue.Queue` polled by a
   `bpy.app.timers` callback. All `bpy` data access happens on the main thread.
3. **Review before run.** Generated code is shown with *Run* / *Show Code*
   buttons and only executes when clicked. An *Auto-execute* preference
   restores one-click behavior for users who accept the risk.
4. **Provider-agnostic core.** Adding a provider means adding one request
   builder and one response parser in `llm_client.py`. Model IDs are editable
   preference strings, so new models require no code change.

## Module map

| File | Responsibility |
|---|---|
| `__init__.py` | `bl_info`, class registration, reload support |
| `preferences.py` | AddonPreferences: provider, per-provider API key/model, local base URL, auto-execute, scene-context toggle, max tokens, timeout |
| `properties.py` | `BLENDERLLM_ChatMessage` PropertyGroup (role, content, code) and Scene properties (history, input, busy flag) |
| `llm_client.py` | Thread-safe, bpy-free provider client: `send_chat()` + per-provider builders/parsers + normalized `LLMError` |
| `prompts.py` | System prompt and `build_scene_context()` (object list, selection, active object, mode) |
| `code_runner.py` | `extract_code()` (markdown fence parsing), `run_code()` (guarded `exec`), Text Editor display helper |
| `operators.py` | Send (thread + timer), Run, Show Code, Delete, Clear |
| `ui.py` | Sidebar panel: chat history, provider/model header, input row |

## Request flow

```
User types prompt → blenderllm.send_message
  main thread:  snapshot prefs + chat history + scene context,
                append user turn, set busy flag
  worker thread: llm_client.send_chat() → result_queue.put((text, error))
  timer (0.2s):  poll queue → append assistant/error message,
                 extract code, optionally auto-execute,
                 clear busy flag, redraw 3D View
```

The worker thread never touches `bpy`; the timer callback (which Blender runs
on the main thread) is the only place results are applied.

## Provider wire formats

| Provider | Endpoint | Auth | Notes |
|---|---|---|---|
| Anthropic | `POST /v1/messages` on `api.anthropic.com` | `x-api-key` + `anthropic-version: 2023-06-01` | top-level `system`; response `content[].text`; handles `stop_reason: refusal` |
| OpenAI | `POST /v1/chat/completions` on `api.openai.com` | `Authorization: Bearer` | system message inline in `messages` |
| Gemini | `POST /v1beta/models/{model}:generateContent` | `x-goog-api-key` | `system_instruction` + `contents` with `user`/`model` roles |
| Local | `{base_url}/chat/completions` | optional Bearer | OpenAI-compatible: Ollama (`http://localhost:11434/v1`), LM Studio (`http://localhost:1234/v1`) |

Errors are normalized into `LLMError` with user-readable messages (invalid
key, rate limit, model not found, unreachable server, timeout).

## Prompting

The system prompt (`prompts.py`) instructs the model to reply with a single
fenced Python block, prefer `bpy.data` over `bpy.ops` where practical, and
avoid destructive or unrequested operations. Each request optionally prepends
a compact scene summary (object names/types/locations, selection, active
object, mode) so commands like "move the cube up 2 units" resolve to real
object names. The last 10 chat turns are replayed for conversational context;
assistant turns are replayed as their code blocks.

## Roadmap

**Phase 2**
- Streaming responses (SSE parsing in the worker thread, incremental UI updates via the timer)
- "Fix it" button: send the captured traceback back to the model for a corrected script
- Richer scene context: modifiers, materials, constraints, collections
- Persistent chat history across sessions (`.blend` text datablock or JSON sidecar)
- Undo-step grouping so one generated script is one Ctrl+Z step

**Phase 3**
- Tool-use / agentic mode: expose typed scene operations (add object, set
  transform, assign material) as provider tool calls instead of raw code, for
  safer and more reliable edits
- Vision feedback loop: send viewport screenshots so the model can see its work
- Blender 4.2+ Extensions platform packaging (`blender_manifest.toml`) and
  publication to extensions.blender.org
