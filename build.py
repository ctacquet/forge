"""The part of Forge sbox that needs Blender: builds one recipe, writes its files and its views, says what it did as JSON."""
import json
import re
import sys
import time
import traceback
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clash  # noqa: E402
import drawing  # noqa: E402
import kit as K  # noqa: E402
import looks  # noqa: E402
import marks  # noqa: E402
import motion  # noqa: E402
import pack  # noqa: E402
import sheet  # noqa: E402
import words  # noqa: E402
from common import load  # noqa: E402
from rig import RigError  # noqa: E402
from sketch import SketchError  # noqa: E402


def solids(kit):
    """The triangles of each piece as the recipe made it, before hidden faces go: audit.py measures how they hold."""
    said = [(p["name"], p["on"], p["look"], p["colour"]) for p in kit.parts]
    return said, {str(i): K.triangles(p["solid"]) for i, p in enumerate(kit.parts)}


def slip(e, source):
    """What Python says of a mistake in the recipe, with its line, and how the function is written: enough to correct it without reading the code."""
    steps = [s for s in traceback.extract_tb(e.__traceback__) if Path(s.filename) == Path(source)]
    if not steps and not isinstance(e, SyntaxError):
        return None
    where = f"line {steps[-1].lineno}" if steps else f"line {e.lineno}"
    name = getattr(e, "name", None) if isinstance(e, AttributeError) else next(iter(re.findall(r"(\w+)\(\)", str(e))), None) if isinstance(e, TypeError) else None
    known = name and (words.signature(name) or words.signature(words.near(name, words.functions()) or ""))
    said = f"{where}: {type(e).__name__}: {e.msg if isinstance(e, SyntaxError) else e}"
    return said + (f" [{steps[-1].line}]" if steps else "") + (f"\n     it is written {known}" if known else "")


def painted(ob, kit, pixels):
    """For each marking: its name, the share that lands on the model, the share hidden behind something, the pixels of its height."""
    if not kit.marks:
        return []
    me = ob.data
    density = pixels * (pack.spread(ob) / sum(p.area for p in me.polygons)) ** .5
    names = [p["name"] for p in kit.parts]
    return [(m["name"], *marks.landing(ob, m, names), m["tall"] * density) for m in kit.marks]


def build(source, key, folder, material, full, assets, views, values, how, seed, metal, flats, game=None, draw=None, falls=None):
    """values: what a variant gives to `make`; how: the settings of the recipe (SIZE, DENSITY...); flats: the views to compare;
    draw: where to write the drawing; falls: where to keep what `drop` works out."""
    t = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    k = K.Kit(1 + seed, Path(source).parent / "ref", game)
    k.falls = falls
    try:
        load(source).make(k, **values)
        said, triangles = solids(k)
        np.savez(views / "solids.npz", **triangles)
        shape = time.time() - t
        if draw:
            Path(draw).write_text(drawing.svg([p["solid"].me for p in k.parts], key), encoding="utf-8")
        pack.skins(k)
        buried = pack.hidden(k.parts, k.rig)
        width = how.get("WEAR_WIDTH", min(.03, max(.004, max(how.get("SIZE") or (1,)) * .02)))
        k.metal = metal
        ob, materials = pack.assemble(k, key, width, full, metal, seed)
    except (K.RecipeError, SketchError, RigError) as e:
        return dict(failed=str(e))
    except AssertionError as e:                          # a check of the recipe itself: its message, or its own line
        step = traceback.extract_tb(e.__traceback__)[-1]
        return dict(failed=f"line {step.lineno}: {str(e) or step.line}")      # an exception is always true, even without a message
    except Exception as e:
        said = slip(e, source)
        if not said:
            raise
        return dict(failed=said)
    out = assets / folder
    out.mkdir(parents=True, exist_ok=True)
    pixels = pack.texture_size(ob, how.get("DENSITY", 700))
    pack.unwrap(ob, pixels, k)
    stamps = painted(ob, k, pixels)
    names = {p["name"]: i for i, p in enumerate(k.parts)}
    links = k.rig.weights(pack.points(ob), pack.points(ob, "owner"), [p["bone"] for p in k.parts],
                          {i: names[p["follow"]] for i, p in enumerate(k.parts) if p["follow"]}, [p["soft"] for p in k.parts]) if k.rig or k.hand else None
    if full:
        at_rest = pack.spread_out(ob, k)
        maps = [m for m in pack.MAPS if (metal or m != "metal") and (m != "glow" or pack.brightest(k)) and (m != "mask" or any(p["holes"] for p in k.parts))]
        pack.bake(ob, materials, out, key, pixels, maps)
        pack.place(ob, at_rest)
        pack.finished(ob, k, key, out, maps)
    cards = pack.hairy(ob, k, links)
    if cards:
        k.fringe = pack.shown_hair(cards, out, key), cards
    if k.leaves:
        if links:
            return dict(failed="a plant moves with the wind, not with bones: make what has bones another model")
        k.fringe = pack.shown_leaves(k, out, key), k.leaves
    pack.write(ob, k, key, assets, folder, how.get("SURFACE", "default"), material, links, how.get("WEARS"), cards)
    moves = k.rig.problems(pack.points(ob), links) if links else ([], [])
    if k.rig and not k.hand and not k.wearer:
        moves[1].extend(clash.found(k)[:6])
    if k.wearer:
        sheet.dressed(k)
    if k.hand:
        moves = k.hand.problems()
        seen = motion.in_hands(ob, k, links, views, full)
    else:
        seen = motion.film(ob, k, links, views, full) if links else []
    sheet.render(ob, k, views, 24 if full else 8, flats, how.get("CLOSE"), sheet.CELL if full else sheet.DRAFT, full)
    return dict(shape=round(shape, 1), seconds=round(time.time() - t), buried=buried, solids=said, paints=[p["photo"] and p["photo"]["mean"] or p["colour"] or looks.LOOKS.get(p["look"], ("96968f",))[0] for p in k.parts], moves=moves, joints=k.joints, clips=[(c.name, c.seconds) for c in seen], loops=[c.name for c in (k.hand.view if k.hand else k.rig).clips.values() if c.loop], held=bool(k.hand), grown=bool(k.leaves and k.leaves.get("grown")), marks=stamps, used=float(pack.spread(ob)), pixels=pixels if full else 0)


if __name__ == "__main__":
    job = json.loads(sys.argv[sys.argv.index("--") + 1])
    job.update(assets=Path(job["assets"]), views=Path(job["views"]))
    print("FORGE_JSON " + json.dumps(build(**job)), flush=True)
