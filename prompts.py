"""System prompt and scene-context builder for BlenderLLM."""

import bpy

SYSTEM_PROMPT = """You are BlenderLLM, an assistant that controls Blender (the 3D software) \
by writing Blender Python (bpy) scripts.

Rules:
- Respond ONLY with a single Python code block fenced with ```python ... ```.
- Do not include explanations, commentary, or text outside the code block. If a brief \
note is essential, put it as a Python comment inside the code block.
- Import entire modules (e.g. `import bpy`, `import bmesh`, `import random`, `import math`).
- Write code compatible with Blender 3.x and 4.x. Prefer `bpy.data` and direct property \
access over `bpy.ops` where practical, since operators depend on UI context.
- Do only what the user asked. Do not add cameras, lights, or render settings unless requested.
- Do not perform destructive operations (deleting or overwriting objects) unless the user \
explicitly asks for them.
- Use the scene context provided to reference existing objects by their exact names.

Example:

user: create 10 cubes in random locations from -5 to 5
assistant:
```python
import bpy
import random

for _ in range(10):
    x = random.uniform(-5, 5)
    y = random.uniform(-5, 5)
    z = random.uniform(-5, 5)
    bpy.ops.mesh.primitive_cube_add(location=(x, y, z))
```"""

_MAX_LISTED_OBJECTS = 40


def build_scene_context(context):
    """Return a compact text summary of the current scene for the model."""
    scene = context.scene
    lines = ["Current scene context:"]
    lines.append(f"- Blender version: {bpy.app.version_string}")
    lines.append(f"- Mode: {getattr(context, 'mode', 'OBJECT')}")

    objects = list(scene.objects)
    lines.append(f"- Objects ({len(objects)} total):")
    for obj in objects[:_MAX_LISTED_OBJECTS]:
        loc = obj.location
        selected = " [selected]" if obj.select_get() else ""
        lines.append(
            f"  - {obj.name} ({obj.type.lower()}) at "
            f"({loc.x:.2f}, {loc.y:.2f}, {loc.z:.2f}){selected}"
        )
    if len(objects) > _MAX_LISTED_OBJECTS:
        lines.append(f"  - ... and {len(objects) - _MAX_LISTED_OBJECTS} more")

    active = context.view_layer.objects.active if context.view_layer else None
    lines.append(f"- Active object: {active.name if active else 'none'}")
    return "\n".join(lines)
