"""3D View sidebar panel for BlenderLLM."""

import textwrap

import bpy

from . import llm_client
from .preferences import get_prefs

_PROVIDER_LABELS = {
    llm_client.ANTHROPIC: "Anthropic Claude",
    llm_client.OPENAI: "OpenAI GPT",
    llm_client.GEMINI: "Google Gemini",
    llm_client.LOCAL: "Local model",
}


def _wrap(text, width=44, max_lines=6):
    lines = []
    for paragraph in text.splitlines():
        lines.extend(textwrap.wrap(paragraph, width=width) or [""])
    if len(lines) > max_lines:
        lines = lines[:max_lines] + ["..."]
    return lines


class BLENDERLLM_PT_Panel(bpy.types.Panel):
    bl_label = "BlenderLLM"
    bl_idname = "BLENDERLLM_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "BlenderLLM"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        prefs = get_prefs(context)
        model, _, _ = prefs.get_active_settings()

        row = layout.row()
        row.label(text=f"{_PROVIDER_LABELS.get(prefs.provider, prefs.provider)}  ·  {model}",
                  icon='OUTLINER_OB_LIGHT')
        row.operator("preferences.addon_show", text="", icon='PREFERENCES',
                     emboss=False).module = __package__

        column = layout.column(align=True)
        column.label(text="Chat:")
        box = column.box()
        history = scene.blenderllm_chat_history
        if not history:
            box.label(text="Describe what to build or change.", icon='INFO')
        for index, message in enumerate(history):
            self._draw_message(box, index, message)

        column.separator()
        column.prop(scene, "blenderllm_chat_input", text="")
        row = column.row(align=True)
        if scene.blenderllm_busy:
            row.enabled = False
            row.operator("blenderllm.send_message", text="Waiting for response...")
        else:
            row.operator("blenderllm.send_message", text="Send", icon='PLAY')
        row2 = column.row(align=True)
        row2.operator("blenderllm.clear_chat", text="Clear Chat", icon='TRASH')

    def _draw_message(self, box, index, message):
        sub = box.box()
        header = sub.row()
        if message.role == 'USER':
            header.label(text="You", icon='USER')
            body = sub.column(align=True)
            for line in _wrap(message.content):
                body.label(text=line)
        elif message.role == 'ASSISTANT':
            header.label(text="Assistant", icon='OUTLINER_OB_LIGHT')
            actions = sub.row(align=True)
            run = actions.operator("blenderllm.run_code", text="Run", icon='PLAY')
            run.message_index = index
            show = actions.operator("blenderllm.show_code", text="Show Code",
                                    icon='TEXT')
            show.message_index = index
        else:  # ERROR
            header.label(text="Error", icon='ERROR')
            body = sub.column(align=True)
            for line in _wrap(message.content, max_lines=4):
                body.label(text=line)
        delete = header.operator("blenderllm.delete_message", text="",
                                 icon='TRASH', emboss=False)
        delete.message_index = index
