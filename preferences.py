"""Add-on preferences: provider selection, API keys, models, behavior."""

import bpy

from . import llm_client


class BLENDERLLM_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    provider: bpy.props.EnumProperty(
        name="Provider",
        description="Which LLM service to use",
        items=[
            (llm_client.ANTHROPIC, "Anthropic Claude", "Use the Anthropic API"),
            (llm_client.OPENAI, "OpenAI GPT", "Use the OpenAI API"),
            (llm_client.GEMINI, "Google Gemini", "Use the Google Gemini API"),
            (llm_client.LOCAL, "Local (OpenAI-compatible)",
             "Use a local server such as Ollama or LM Studio"),
        ],
        default=llm_client.ANTHROPIC,
    )

    anthropic_api_key: bpy.props.StringProperty(
        name="Anthropic API Key", subtype='PASSWORD', default="")
    anthropic_model: bpy.props.StringProperty(
        name="Model", default=llm_client.DEFAULT_MODELS[llm_client.ANTHROPIC])

    openai_api_key: bpy.props.StringProperty(
        name="OpenAI API Key", subtype='PASSWORD', default="")
    openai_model: bpy.props.StringProperty(
        name="Model", default=llm_client.DEFAULT_MODELS[llm_client.OPENAI])

    gemini_api_key: bpy.props.StringProperty(
        name="Gemini API Key", subtype='PASSWORD', default="")
    gemini_model: bpy.props.StringProperty(
        name="Model", default=llm_client.DEFAULT_MODELS[llm_client.GEMINI])

    local_base_url: bpy.props.StringProperty(
        name="Base URL",
        description="OpenAI-compatible endpoint, e.g. Ollama or LM Studio",
        default=llm_client.DEFAULT_LOCAL_BASE_URL,
    )
    local_api_key: bpy.props.StringProperty(
        name="API Key (optional)", subtype='PASSWORD', default="")
    local_model: bpy.props.StringProperty(
        name="Model", default=llm_client.DEFAULT_MODELS[llm_client.LOCAL])

    auto_execute: bpy.props.BoolProperty(
        name="Auto-execute generated code",
        description="Run generated code immediately instead of waiting for "
                    "the Run button (use with care)",
        default=False,
    )
    send_scene_context: bpy.props.BoolProperty(
        name="Send scene context",
        description="Include a summary of scene objects with each request so "
                    "the model can reference them by name",
        default=True,
    )
    max_tokens: bpy.props.IntProperty(
        name="Max response tokens", default=4096, min=256, max=64000)
    timeout: bpy.props.IntProperty(
        name="Request timeout (s)", default=120, min=10, max=600)

    def get_active_settings(self):
        """Return (model, api_key, base_url) for the selected provider."""
        if self.provider == llm_client.ANTHROPIC:
            return self.anthropic_model, self.anthropic_api_key, ""
        if self.provider == llm_client.OPENAI:
            return self.openai_model, self.openai_api_key, ""
        if self.provider == llm_client.GEMINI:
            return self.gemini_model, self.gemini_api_key, ""
        return self.local_model, self.local_api_key, self.local_base_url

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "provider")

        box = layout.box()
        if self.provider == llm_client.ANTHROPIC:
            box.prop(self, "anthropic_api_key")
            box.prop(self, "anthropic_model")
        elif self.provider == llm_client.OPENAI:
            box.prop(self, "openai_api_key")
            box.prop(self, "openai_model")
        elif self.provider == llm_client.GEMINI:
            box.prop(self, "gemini_api_key")
            box.prop(self, "gemini_model")
        else:
            box.prop(self, "local_base_url")
            box.prop(self, "local_model")
            box.prop(self, "local_api_key")

        layout.prop(self, "auto_execute")
        layout.prop(self, "send_scene_context")
        row = layout.row()
        row.prop(self, "max_tokens")
        row.prop(self, "timeout")


def get_prefs(context):
    return context.preferences.addons[__package__].preferences
