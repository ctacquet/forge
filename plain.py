"""A finished model as SkinTokens wants it: one bare shape, lighter, at the size and place that `f.scan` gives it. Runs in Blender."""
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit as K  # noqa: E402

TRIS = 50000                    # what it was tried with


def plain(source, size, turn, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    k = K.Kit(1, Path(source).parent, None)
    solid = k.scan(source, size, tris=TRIS, turn=turn)
    me = solid.me.copy()
    me.materials.clear()
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    ob = bpy.data.objects.new("model", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_materials="NONE", export_yup=True)


if __name__ == "__main__":
    plain(**json.loads(sys.argv[sys.argv.index("--") + 1]))
