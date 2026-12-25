"""The part of Forge sbox that needs Blender: builds one recipe, writes its files and its views, says what it did as JSON."""
import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit as K  # noqa: E402
import marks  # noqa: E402
import pack  # noqa: E402
import sheet  # noqa: E402
from common import load  # noqa: E402


def solids(kit):
    """The triangles of each piece as the recipe made it, before hidden faces go: audit.py measures how they hold."""
    said, out = [], {}
    for i, p in enumerate(kit.parts):
        me = p["solid"].me
        me.calc_loop_triangles()
        v, t = np.empty(len(me.vertices) * 3), np.empty(len(me.loop_triangles) * 3, int)
        me.vertices.foreach_get("co", v)
        me.loop_triangles.foreach_get("vertices", t)
        out[str(i)] = v.reshape(-1, 3)[t.reshape(-1, 3)]
        said.append((p["name"], p["on"], p["look"], p["colour"]))
    return said, out


def painted(ob, kit, pixels):
    """For each marking: its name, the share that lands on the model, the share hidden behind something, the pixels of its height."""
    if not kit.marks:
        return []
    me = ob.data
    density = pixels * (pack.spread(ob) / sum(p.area for p in me.polygons)) ** .5
    names = [p["name"] for p in kit.parts]
    return [(m["name"], *marks.landing(ob, m, names), m["tall"] * density) for m in kit.marks]


def build(source, key, folder, material, full, assets, views, values, how, seed, metal, flats):
    """values: what a variant gives to `make`; how: the settings of the recipe (SIZE, DENSITY...); flats: the views to compare."""
    t = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    module = load(source)
    k = K.Kit(1 + seed, Path(source).parent / "ref")
    try:
        module.make(k, **values)
        said, triangles = solids(k)
        np.savez(views / "solids.npz", **triangles)
        shape = time.time() - t
        buried = pack.hidden(k.parts)
        width = how.get("WEAR_WIDTH", min(.03, max(.004, max(how.get("SIZE", (1,))) * .02)))
        ob, materials = pack.assemble(k, key, width, full, metal, seed)
    except K.RecipeError as e:
        return dict(failed=str(e))
    out = assets / folder
    out.mkdir(parents=True, exist_ok=True)
    pixels = pack.texture_size(ob, how.get("DENSITY", 700))
    pack.unwrap(ob, pixels)
    stamps = painted(ob, k, pixels)
    if full:
        maps = [m for m in pack.MAPS if metal or m != "metal"]
        pack.bake(ob, materials, out, key, pixels, maps)
        pack.finished(ob, key, out, maps)
    pack.write(ob, k, key, assets, folder, how.get("SURFACE", "default"), material)
    sheet.render(ob, k, views, 24 if full else 8, flats, how.get("CLOSE"))
    return dict(shape=round(shape, 1), seconds=round(time.time() - t), buried=buried, solids=said, marks=stamps, used=float(pack.spread(ob)), pixels=pixels if full else 0)


if __name__ == "__main__":
    job = json.loads(sys.argv[sys.argv.index("--") + 1])
    job.update(assets=Path(job["assets"]), views=Path(job["views"]))
    print("FORGE_JSON " + json.dumps(build(**job)), flush=True)
