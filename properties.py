"""Property groups and scene properties for BlenderLLM."""

import bpy


class BLENDERLLM_ChatMessage(bpy.types.PropertyGroup):
    role: bpy.props.EnumProperty(
        name="Role",
        items=[
            ('USER', "User", ""),
            ('ASSISTANT', "Assistant", ""),
            ('ERROR', "Error", ""),
        ],
        default='USER',
    )
    content: bpy.props.StringProperty(name="Content", default="")
    code: bpy.props.StringProperty(name="Code", default="")


def register_props():
    bpy.types.Scene.blenderllm_chat_history = bpy.props.CollectionProperty(
        type=BLENDERLLM_ChatMessage)
    bpy.types.Scene.blenderllm_chat_input = bpy.props.StringProperty(
        name="Message",
        description="Describe what you want to do in the scene",
        default="",
    )
    bpy.types.Scene.blenderllm_busy = bpy.props.BoolProperty(default=False)


def unregister_props():
    del bpy.types.Scene.blenderllm_chat_history
    del bpy.types.Scene.blenderllm_chat_input
    del bpy.types.Scene.blenderllm_busy
