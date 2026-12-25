"""The part of Forge sbox that needs Blender: builds one recipe, writes its files and three views, says what it did as JSON."""
import json
import sys
import time
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit as K  # noqa: E402
import pack  # noqa: E402
import sheet  # noqa: E402
from common import load  # noqa: E402


def build(source, key, folder, material, full, assets, views):
    t = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    module = load(source)
    k = K.Kit(seed=1)
    try:
        module.make(k)
        shape = time.time() - t
        buried = pack.hidden(k.parts)
        width = getattr(module, "WEAR_WIDTH", min(.03, max(.004, max(getattr(module, "SIZE", (1,))) * .02)))
        ob, materials = pack.assemble(k, key, width, full)
    except K.RecipeError as e:
        return dict(failed=str(e))
    out = assets / folder
    out.mkdir(parents=True, exist_ok=True)
    pixels = pack.texture_size(ob, getattr(module, "DENSITY", 700))
    pack.unwrap(ob, pixels)
    if full:
        pack.bake(ob, materials, out, key, pixels)
        pack.finished(ob, key, out)
    pack.write(ob, k, key, assets, folder, getattr(module, "SURFACE", "default"), material)
    sheet.render(ob, k, views, 24 if full else 8)
    return dict(shape=round(shape, 1), seconds=round(time.time() - t), buried=buried, pixels=pixels if full else 0)


if __name__ == "__main__":
    job = json.loads(sys.argv[sys.argv.index("--") + 1])
    job.update(assets=Path(job["assets"]), views=Path(job["views"]))
    print("FORGE_JSON " + json.dumps(build(**job)), flush=True)
