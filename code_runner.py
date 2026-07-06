"""Extract and execute model-generated Blender Python code."""

import re
import traceback

import bpy

_FENCE_RE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL)

GENERATED_TEXT_NAME = "BlenderLLM_Generated.py"


def extract_code(text):
    """Return the Python code from a model response.

    Handles fenced blocks with or without a language tag (concatenating
    multiple blocks), and falls back to treating the whole response as code
    when no fences are present.
    """
    blocks = _FENCE_RE.findall(text)
    if blocks:
        return "\n\n".join(block.strip() for block in blocks)
    return text.strip()


def run_code(code):
    """Execute generated code. Returns an error string, or None on success."""
    namespace = {"__name__": "__main__", "bpy": bpy}
    try:
        exec(compile(code, GENERATED_TEXT_NAME, "exec"), namespace)
    except Exception:
        return traceback.format_exc(limit=8)
    return None


def show_in_text_editor(context, code):
    """Write code to a text datablock and display it in a Text Editor area."""
    text = bpy.data.texts.get(GENERATED_TEXT_NAME)
    if text is None:
        text = bpy.data.texts.new(GENERATED_TEXT_NAME)
    text.clear()
    text.write(code)

    area = next((a for a in context.screen.areas if a.type == 'TEXT_EDITOR'), None)
    if area is None:
        area = _split_area_to_text_editor(context)
    if area is not None:
        area.spaces.active.text = text
    return text


def _split_area_to_text_editor(context):
    area = context.area
    if area is None:
        return None
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    if region is None:
        return None
    if hasattr(context, "temp_override"):  # Blender 3.2+
        with context.temp_override(area=area, region=region):
            bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
    else:  # Blender 3.0/3.1 context-override dict
        bpy.ops.screen.area_split({'area': area, 'region': region},
                                  direction='VERTICAL', factor=0.5)
    new_area = context.screen.areas[-1]
    new_area.type = 'TEXT_EDITOR'
    return new_area
