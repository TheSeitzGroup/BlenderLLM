bl_info = {
    "name": "BlenderLLM — AI Assistant",
    "author": "TheSeitzGroup (based on BlenderGPT by Aarya @gd3kr)",
    "version": (3, 0, 0),
    "blender": (3, 0, 0),
    "location": "3D View > Sidebar (N) > BlenderLLM",
    "description": "Control Blender with natural language via Claude, GPT, "
                   "Gemini, or a local LLM",
    "category": "3D View",
    "doc_url": "https://github.com/TheSeitzGroup/BlenderLLM",
    "tracker_url": "https://github.com/TheSeitzGroup/BlenderLLM/issues",
}

if "bpy" in locals():  # add-on reload (F8 / Reload Scripts)
    import importlib
    for _module in (llm_client, prompts, code_runner, properties, preferences,
                    operators, ui):
        importlib.reload(_module)
else:
    from . import (llm_client, prompts, code_runner, properties, preferences,
                   operators, ui)

import bpy

CLASSES = (
    properties.BLENDERLLM_ChatMessage,
    preferences.BLENDERLLM_Preferences,
    operators.BLENDERLLM_OT_SendMessage,
    operators.BLENDERLLM_OT_RunCode,
    operators.BLENDERLLM_OT_ShowCode,
    operators.BLENDERLLM_OT_DeleteMessage,
    operators.BLENDERLLM_OT_ClearChat,
    ui.BLENDERLLM_PT_Panel,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    properties.register_props()


def unregister():
    properties.unregister_props()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
