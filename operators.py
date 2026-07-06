"""Operators: send a chat message (non-blocking), run/show generated code."""

import os
import queue
import threading

import bpy

from . import code_runner, llm_client, prompts
from .preferences import get_prefs

# Only one request runs at a time (guarded by scene.blenderllm_busy), so a
# module-level queue is enough to hand the worker thread's result back to the
# main thread, where the timer callback applies it to bpy data.
_result_queue = queue.Queue()

_HISTORY_TURNS = 10

_ENV_KEYS = {
    llm_client.ANTHROPIC: "ANTHROPIC_API_KEY",
    llm_client.OPENAI: "OPENAI_API_KEY",
    llm_client.GEMINI: "GEMINI_API_KEY",
}


def _build_messages(scene, prompt, scene_context):
    messages = []
    for message in scene.blenderllm_chat_history[-_HISTORY_TURNS:]:
        if message.role == 'USER':
            messages.append({"role": "user", "content": message.content})
        elif message.role == 'ASSISTANT':
            messages.append({
                "role": "assistant",
                "content": f"```python\n{message.code}\n```",
            })
    content = prompt
    if scene_context:
        content = f"{scene_context}\n\nRequest: {prompt}"
    messages.append({"role": "user", "content": content})
    return messages


def _redraw_view3d():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


def _poll_result():
    try:
        text, error = _result_queue.get_nowait()
    except queue.Empty:
        return 0.2  # keep polling

    scene = bpy.context.scene
    try:
        if error:
            message = scene.blenderllm_chat_history.add()
            message.role = 'ERROR'
            message.content = error
        else:
            message = scene.blenderllm_chat_history.add()
            message.role = 'ASSISTANT'
            message.content = text
            message.code = code_runner.extract_code(text)

            prefs = get_prefs(bpy.context)
            if prefs.auto_execute and message.code:
                run_error = code_runner.run_code(message.code)
                if run_error:
                    err_message = scene.blenderllm_chat_history.add()
                    err_message.role = 'ERROR'
                    err_message.content = f"Code failed:\n{run_error}"
    finally:
        scene.blenderllm_busy = False
        _redraw_view3d()
    return None  # stop the timer


class BLENDERLLM_OT_SendMessage(bpy.types.Operator):
    bl_idname = "blenderllm.send_message"
    bl_label = "Send"
    bl_description = "Send the message to the selected LLM provider"

    def execute(self, context):
        scene = context.scene
        prompt = scene.blenderllm_chat_input.strip()
        if not prompt:
            self.report({'WARNING'}, "Type a message first.")
            return {'CANCELLED'}
        if scene.blenderllm_busy:
            self.report({'WARNING'}, "A request is already in progress.")
            return {'CANCELLED'}

        prefs = get_prefs(context)
        model, api_key, base_url = prefs.get_active_settings()
        if not api_key:
            api_key = os.getenv(_ENV_KEYS.get(prefs.provider, ""), "")

        scene_context = ""
        if prefs.send_scene_context:
            scene_context = prompts.build_scene_context(context)
        messages = _build_messages(scene, prompt, scene_context)

        # Record the user turn and clear the input before going async.
        message = scene.blenderllm_chat_history.add()
        message.role = 'USER'
        message.content = prompt
        scene.blenderllm_chat_input = ""
        scene.blenderllm_busy = True

        # Snapshot everything the worker needs; it must not touch bpy.
        request = dict(
            provider=prefs.provider,
            model=model,
            system=prompts.SYSTEM_PROMPT,
            messages=messages,
            api_key=api_key,
            base_url=base_url,
            max_tokens=prefs.max_tokens,
            timeout=prefs.timeout,
        )

        def worker():
            try:
                text = llm_client.send_chat(**request)
                _result_queue.put((text, None))
            except llm_client.LLMError as err:
                _result_queue.put((None, str(err)))
            except Exception as err:  # never let the thread die silently
                _result_queue.put((None, f"Unexpected error: {err}"))

        threading.Thread(target=worker, daemon=True).start()
        bpy.app.timers.register(_poll_result, first_interval=0.2)
        return {'FINISHED'}


class BLENDERLLM_OT_RunCode(bpy.types.Operator):
    bl_idname = "blenderllm.run_code"
    bl_label = "Run"
    bl_description = "Execute this generated code"
    bl_options = {'REGISTER', 'UNDO'}

    message_index: bpy.props.IntProperty()

    def execute(self, context):
        history = context.scene.blenderllm_chat_history
        if not (0 <= self.message_index < len(history)):
            return {'CANCELLED'}
        code = history[self.message_index].code
        if not code:
            self.report({'WARNING'}, "This message has no code to run.")
            return {'CANCELLED'}
        error = code_runner.run_code(code)
        if error:
            message = context.scene.blenderllm_chat_history.add()
            message.role = 'ERROR'
            message.content = f"Code failed:\n{error}"
            self.report({'ERROR'}, "Generated code failed — see chat for details.")
            return {'CANCELLED'}
        self.report({'INFO'}, "Code executed.")
        return {'FINISHED'}


class BLENDERLLM_OT_ShowCode(bpy.types.Operator):
    bl_idname = "blenderllm.show_code"
    bl_label = "Show Code"
    bl_description = "Open this generated code in a Text Editor"

    message_index: bpy.props.IntProperty()

    def execute(self, context):
        history = context.scene.blenderllm_chat_history
        if not (0 <= self.message_index < len(history)):
            return {'CANCELLED'}
        code_runner.show_in_text_editor(context, history[self.message_index].code)
        return {'FINISHED'}


class BLENDERLLM_OT_DeleteMessage(bpy.types.Operator):
    bl_idname = "blenderllm.delete_message"
    bl_label = "Delete Message"
    bl_description = "Remove this message from the chat history"

    message_index: bpy.props.IntProperty()

    def execute(self, context):
        history = context.scene.blenderllm_chat_history
        if 0 <= self.message_index < len(history):
            history.remove(self.message_index)
        return {'FINISHED'}


class BLENDERLLM_OT_ClearChat(bpy.types.Operator):
    bl_idname = "blenderllm.clear_chat"
    bl_label = "Clear Chat"
    bl_description = "Remove all messages from the chat history"

    def execute(self, context):
        context.scene.blenderllm_chat_history.clear()
        return {'FINISHED'}
