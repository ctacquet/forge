"""The part of Forge sbox that needs Blender: builds one recipe, writes its files and its views, says what it did as JSON."""
import json
import sys
import time
import traceback
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import drawing  # noqa: E402
import kit as K  # noqa: E402
import marks  # noqa: E402
import motion  # noqa: E402
import pack  # noqa: E402
import sheet  # noqa: E402
from common import load  # noqa: E402
from rig import RigError  # noqa: E402
from sketch import SketchError  # noqa: E402


def solids(kit):
    """The triangles of each piece as the recipe made it, before hidden faces go: audit.py measures how they hold."""
    said = [(p["name"], p["on"], p["look"], p["colour"]) for p in kit.parts]
    return said, {str(i): K.triangles(p["solid"]) for i, p in enumerate(kit.parts)}


def painted(ob, kit, pixels):
    """For each marking: its name, the share that lands on the model, the share hidden behind something, the pixels of its height."""
    if not kit.marks:
        return []
    me = ob.data
    density = pixels * (pack.spread(ob) / sum(p.area for p in me.polygons)) ** .5
    names = [p["name"] for p in kit.parts]
    return [(m["name"], *marks.landing(ob, m, names), m["tall"] * density) for m in kit.marks]


def build(source, key, folder, material, full, assets, views, values, how, seed, metal, flats, game=None, draw=None):
    """values: what a variant gives to `make`; how: the settings of the recipe (SIZE, DENSITY...); flats: the views to compare;
    draw: where to write the drawing."""
    t = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    module = load(source)
    k = K.Kit(1 + seed, Path(source).parent / "ref", game)
    try:
        module.make(k, **values)
        said, triangles = solids(k)
        np.savez(views / "solids.npz", **triangles)
        shape = time.time() - t
        if draw:
            Path(draw).write_text(drawing.svg([p["solid"].me for p in k.parts], key), encoding="utf-8")
        pack.skins(k)
        buried = pack.hidden(k.parts, k.rig)
        width = how.get("WEAR_WIDTH", min(.03, max(.004, max(how.get("SIZE", (1,))) * .02)))
        ob, materials = pack.assemble(k, key, width, full, metal, seed)
    except (K.RecipeError, SketchError, RigError) as e:
        return dict(failed=str(e))
    except AssertionError as e:                          # a check of the recipe itself: its message, or its own line
        step = traceback.extract_tb(e.__traceback__)[-1]
        return dict(failed=f"line {step.lineno}: {e or step.line}")
    out = assets / folder
    out.mkdir(parents=True, exist_ok=True)
    pixels = pack.texture_size(ob, how.get("DENSITY", 700))
    pack.unwrap(ob, pixels)
    stamps = painted(ob, k, pixels)
    names = {p["name"]: i for i, p in enumerate(k.parts)}
    links = k.rig.weights(pack.points(ob), pack.points(ob, "owner"), [p["bone"] for p in k.parts],
                          {i: names[p["follow"]] for i, p in enumerate(k.parts) if p["follow"]}, [p["soft"] for p in k.parts]) if k.rig else None
    if full:
        at_rest = pack.spread_out(ob, k)
        maps = [m for m in pack.MAPS if metal or m != "metal"]
        pack.bake(ob, materials, out, key, pixels, maps)
        pack.place(ob, at_rest)
        pack.finished(ob, key, out, maps)
    cards = pack.hairy(ob, k, links)
    if cards:
        k.fringe = pack.shown_hair(cards, out, key), cards
    pack.write(ob, k, key, assets, folder, how.get("SURFACE", "default"), material, links, how.get("WEARS"), cards)
    moves = k.rig.problems(pack.points(ob), links) if links else ([], [])
    if k.wearer:
        sheet.dressed(k)
    if links:
        motion.film(ob, k, links, views, full)
    sheet.render(ob, k, views, 24 if full else 8, flats, how.get("CLOSE"))
    return dict(shape=round(shape, 1), seconds=round(time.time() - t), buried=buried, solids=said, moves=moves, clips=[(c.name, c.seconds) for c in k.rig.clips.values()], marks=stamps, used=float(pack.spread(ob)), pixels=pixels if full else 0)


if __name__ == "__main__":
    job = json.loads(sys.argv[sys.argv.index("--") + 1])
    job.update(assets=Path(job["assets"]), views=Path(job["views"]))
    print("FORGE_JSON " + json.dumps(build(**job)), flush=True)
