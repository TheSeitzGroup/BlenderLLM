# BlenderLLM
### BlenderLLM is a Multi-Provider Natural-Language Blender Add-on

The repo (TheSeitzGroup/BlenderLLM) is a fork of gd3kr's BlenderGPT v2.0: an OpenAI-only
Blender add-on with a chat panel that turns natural language into Blender Python. It has
four structural problems:

1. **OpenAI-only**, using the legacy `openai.ChatCompletion` API (removed in openai>=1.0).
2. **~40MB of vendored libraries** (`lib/`) compiled for Python 3.9 on Windows (`.pyd`
   binaries) — broken on macOS/Linux and on modern Blender (Python 3.11).
3. **UI-blocking requests** — Blender freezes while the LLM responds.
4. **Unconditional `exec()`** of generated code the moment it arrives.

Goal: rearchitect into **BlenderLLM** — a chat sidebar in the 3D View connected to
**Anthropic Claude, OpenAI GPT, Google Gemini, or a local OpenAI-compatible server**
(Ollama / LM Studio), with non-blocking requests and review-before-run code execution.
User confirmed: delete `lib/` and go stdlib-only; default to review-then-run with an
auto-execute preference toggle.




# Key Architecture decisions

- **Zero dependencies.** All four providers speak plain HTTPS+JSON; implement them with
  stdlib `urllib.request`. (Raw HTTP instead of the official SDKs is deliberate: Blender
  ships its own Python and end users can't pip-install, so vendoring SDKs is exactly the
  fragility being removed.) Delete `lib/`.
- **Repo root stays the add-on package** (has `__init__.py` with `bl_info`), so install
  remains "download ZIP → Install Add-on". Split the monolith into modules.
- **Non-blocking requests.** Operator spawns a `threading.Thread` for the HTTP call;
  a `bpy.app.timers` callback polls a `queue.Queue` on the main thread and applies the
  result (chat history update, optional execution). All `bpy` data access stays on the
  main thread.
- **Review-then-run default.** Assistant responses land in chat history with
  *Show Code* / *Run* buttons; code executes only when clicked. An `auto_execute`
  preference restores one-click behavior. Execution wraps `exec()` in try/except and
  reports errors to the UI.
- **Scene context injection.** Prompt includes a compact scene summary (object names,
  types, selection, active object, mode) so "move the cube up" works.
- **Provider abstraction.** One `send_chat(provider, model, system, messages, prefs)`
  entry point; per-provider request builders/parsers:

  | Provider | Endpoint | Auth | Default model |
  |---|---|---|---|
  | Anthropic | `POST https://api.anthropic.com/v1/messages` (`anthropic-version: 2023-06-01`) | `x-api-key` | `claude-opus-4-8` |
  | OpenAI | `POST https://api.openai.com/v1/chat/completions` | `Authorization: Bearer` | `gpt-4o` |
  | Gemini | `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` | `x-goog-api-key` header | `gemini-2.5-flash` |
  | Local | `{base_url}/chat/completions` (OpenAI-compatible; default `http://localhost:11434/v1`) | optional Bearer | `llama3.1` |

  Anthropic uses the Messages API shape (`system` top-level, `messages`, `max_tokens`);
  Gemini uses `system_instruction` + `contents` with `user`/`model` roles; OpenAI/local
  share one builder. Model IDs are editable string prefs per provider, so new models
  need no code change. No streaming in v1 (Phase 2).

### File layout (new)

```
BlenderLLM/                      # repo root == add-on package
├── __init__.py                  # bl_info, module reload support, register/unregister
├── preferences.py               # AddonPreferences: provider enum, per-provider API key +
│                                #   model + (local) base_url, auto_execute, max_tokens, timeout
├── properties.py                # PropertyGroups: chat message (role, content, code),
│                                #   Scene props (input text, busy flag, history collection)
├── llm_client.py                # provider abstraction; urllib request/response per provider;
│                                #   normalized LLMError with readable messages (401/429/etc.)
├── prompts.py                   # system prompt + build_scene_context(context)
├── code_runner.py               # extract_code(markdown) regex; run_code(code) with
│                                #   error capture; open-in-Text-Editor helper
├── operators.py                 # SendMessage (thread + timer), RunCode, ShowCode,
│                                #   DeleteMessage, ClearChat
├── ui.py                        # VIEW3D sidebar panel "BlenderLLM": history box,
│                                #   provider/model row, input + Send, busy state
├── docs/ARCHITECTURE.md         # this architecture + data flow + roadmap
├── README.md                    # rewrite: features, install, per-provider key setup, usage
└── LICENSE.md                   # keep (MIT)
```




## Original Fork circa 2023: BlenderGPT

Blender can be controlled using program scripts written in Python. Recent Large Language Models like OpenAI's GPT-4 can generate these Python scripts from simple English and execute them. This plugin provides an easy to use interface that integrates OpenAI's GPT-4/GPT-3.5 right in the UI, allowing you to use natural language commands to control Blender.

# Note

Access to GPT-4 in this addon can ONLY be obtained through the OpenAI waitlist (https://openai.com/waitlist/gpt-4-api), which in turn grants your account access to this model via the API.


**GPT-4 access via the API is different from GPT-4 access via ChatGPT-Plus ($20/month subscription). This addon will only work with GPT-4 if you have been accepted into the waitlist (https://openai.com/waitlist/gpt-4-api) and have access to the API via your OpenAI API key**

## Installation

1. Clone this repository by clicking `Code > Download ZIP` on GitHub
2. Open Blender, go to `Edit > Preferences > Add-ons > Install`
3. Select the downloaded ZIP file and click `Install Add-on`
4. Enable the add-on by checking the checkbox next to `GPT-4 Blender Assistant`
5. Paste your OpenAI API key in the Addon preferences menu.
5. To view the code generations in realtime, go to `Window > Toggle System Console`

## Usage

1. In the 3D View, open the sidebar (press `N` if not visible) and locate the `GPT-4 Assistant` tab
2. Type a natural language command in the input field, e.g., "create a cube at the origin"
3. Click the `Execute` button to generate and execute the Blender Python code


## Requirements

- Blender 3.1 or later
- OpenAI API key (Accessible at https://platform.openai.com/account/api-keys)


## Demonstration
https://user-images.githubusercontent.com/63528145/227158577-d92c6e8d-df21-4461-a69b-9e7cde8c8dcf.mov
