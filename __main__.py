"""Forge sbox: from a short recipe to a prop s&box can load, and a check of the models a project has (README.md).

  python <forge> look jerrycan          shape, checks and a picture, in seconds (nothing written in Assets)
  python <forge> make jerrycan          everything, in the project's Assets, and the picture
  python <forge> back jerrycan [3]      puts back the recipe of its best try against the pictures of the real thing, or of try 3
  python <forge> check [name ...]       what is wrong with models (all those of the project's props folder without a name; a .vmdl or .obj path works too)
  python <forge> lod [name ...]         sets again from where the lighter versions of models already made are drawn, and how far they may stray, without making them again
  python <forge> scene clearing         a place to walk in, from scenes/*.py: ground, grass, light, weather, and the models made before
  python <forge> fetch "old axe"         photographed models, surfaces and skies, free of any right (CC0), that carry those words; fetch NAME [NAME ...] brings them to ref/ (--heavy: past 300 MB)
  python <forge> render NAME [NAME ...]  a picture to show, of finished models: a recipe already made, any model of the project, or a .vmdl, .glb, .fbx, .obj file (`help render`)
  python <forge> render NAME --film turn    a film: a full turn, or the movements of the model by name (open, or open,close)
  python <forge> list                   the recipes and their variants
  python <forge> help WORD              one topic of the guide (moving, falling, sculpting, hanging, scan, characters, clothes, building, plants, scenes, animals, pictures, render, settings) or one function (bevel, sweep, mark...)
  python <forge> rule "..."             records a correction for every project (--here: for this one only); without text, prints them all
  python <forge> tripo [yes|no|forget]  whether you use Tripo (optional, paid) for the shapes Forge sbox cannot build; without a word, says what is saved
  python <forge> tripo [h3.5|h3.1]      which Tripo model to use: h3.5 (the finest) unless you choose the other
  python <forge> bones boar.glb 1.54 90 the joints of a finished model that will move, as lines for its recipe: file (of ref/), longest side in metres, turn. Needs SkinTokens
  python <forge> skintokens [install FOLDER|yes FOLDER|no|forget]   SkinTokens (optional, free, NVIDIA card, 10 GB) finds those joints; without a word, says what is saved

A variant is <recipe>:<variant>, and <recipe>:all makes the recipe and each of them. With pictures of the real thing in ref/ beside the recipe,
`look` and `make` also measure the difference and write a brief for a reviewer; each try is kept with its recipe, and
`back` returns to the best one. --fresh counts the tries from one again, and repeats the warnings already given.
--draw also writes .forge/<name>.svg: front, right side and top, hidden edges dashed, with the sizes.
--page also writes .forge/<name>.html: the model to turn round in a browser, in one file that works offline and can be sent.

The project is the .sbproj around the current folder, or --project FOLDER. --config FILE reads another forge.json.
--out FOLDER writes `make` there instead of Assets. Pictures: .forge/<name>.png in the project. Exit code 1 when a model has an error.
"""
import argparse
import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
from common import Project  # noqa: E402


PASSED = ("SIZE", "DENSITY", "SURFACE", "WEAR_WIDTH", "CLOSE", "WEARS")      # settings Blender needs


TRIPO = {
    None: "Tripo: not asked yet. It is optional: everything else works without it. Ask the person once whether they have a Tripo subscription and want to use it, "
          "then save the answer: `tripo yes` or `tripo no`.",
    "no": "Tripo: no. Do not propose it again. `tripo yes` changes that.",
    "yes": "Tripo: yes, model {name} (`model_version` {version}); `tripo h3.5` or `tripo h3.1` changes it. For a shape Forge sbox cannot build, or when the person asks for it: `help scan`. Each model costs them credits: say how many first.",
}


SKINTOKENS = {
    None: "SkinTokens: not asked yet. It is optional: joints can always be measured by hand. It is free, needs an NVIDIA card (tried with 16 GB of memory, uses about 5), {room} GB free to install, "
          "10 kept. The first time a finished model has to move, ask the person once, then `skintokens install FOLDER` or `skintokens no`.",
    "no": "SkinTokens: no. Do not propose it again: measure the joints on the model. `skintokens install FOLDER` changes that.",
    "yes": "SkinTokens: yes, in {folder}. For a finished model that has to move: `bones FILE SIZE TURN`.",
}


def report(name, info, errors, warnings):
    size = " x ".join(f"{x:.2f}" for x in info.get("size", []))
    print(f"{'FAIL' if errors else 'ok  '} {name}: {info.get('tris')} tris, {size} m, {info.get('collision', 'no')} collision tris")
    for level, lines in (("error", errors), ("warning", warnings)):
        for line in lines:
            print(f"     {level}: {line}")
    return bool(errors)


def news(file, solids, warnings, fresh=False):
    """(the warnings to print, the lines that say what changed) since the last time: whoever reads pays for each line, and has already read the others.
    solids: [(name, what it wears, its triangles)]. Errors are always repeated."""
    import hashlib
    marks = {}
    for name, wears, triangles in solids:
        marks.setdefault(name, hashlib.sha256()).update(json.dumps(wears).encode() + triangles.round(6).tobytes())
    now = dict(warnings=warnings, parts={name: m.hexdigest()[:16] for name, m in marks.items()})
    try:
        was = json.loads(file.read_text(encoding="utf-8"))
        known, before = set(was["warnings"]), dict(was["parts"])
    except (OSError, ValueError, KeyError, TypeError):
        known, before = set(), None
    file.write_text(json.dumps(now), encoding="utf-8")
    if before is None or fresh:
        return warnings, []
    parts, lines = now["parts"], []
    said = [f"{what} {', '.join(names)}" for what, names in (("changed", [n for n in parts if n in before and parts[n] != before[n]]), ("new", [n for n in parts if n not in before]),
                                                             ("gone", [n for n in before if n not in parts])) if names]
    lines.append("since the last time: " + ("; ".join(said) or "the same shapes"))
    same = [w for w in warnings if w in known]
    if same:
        lines.append(f"{len(same)} warning{'s' * (len(same) > 1)} as last time, not repeated (--fresh repeats)")
    solved = len(known - set(warnings))
    if solved:
        lines.append(f"{solved} warning{'s' * (solved > 1)} solved")
    return [w for w in warnings if w not in known], lines


def blender():
    """How to run a script in Blender: $BLENDER, the newest one installed, or the bpy package of a machine that only has that."""
    found = sorted(Path(os.environ.get("ProgramFiles", "/")).glob("Blender Foundation/Blender */blender.exe"),
                   key=lambda p: [int(n) for n in re.findall(r"\d+", p.parent.name)])
    program = os.environ.get("BLENDER") or (str(found[-1]) if found else shutil.which("blender"))
    if program and Path(program).exists():
        return [program, "-b", "--factory-startup", "--python-exit-code", "1", "--python"]
    if importlib.util.find_spec("bpy"):
        return [sys.executable]
    sys.exit("no Blender: set BLENDER to blender.exe, or pip install bpy")


def build(project, name, full, assets, fresh=False, draw=False, page=False):
    from PIL import Image

    import numpy as np

    import audit
    import compare
    import joints
    name, _, which = name.partition(":")
    source, module = project.recipe(name)
    values, how = common.variant(module, name, which or None)
    key = project.prefix + source.stem + (f"_{which}" if which else "")
    # a variant is compared with its own pictures, else not at all: another colour is not a defect
    stem = f"{source.stem}_{which}" if which else source.stem
    flats = [v for v, _ in compare.references(project.sources, stem) if v in compare.VIEWS]
    seed = how.get("SEED", 0)
    folder = f"{project.folder}/{key}"
    project.work.mkdir(parents=True, exist_ok=True)
    (project.work / ".gitignore").write_text("*\n", encoding="utf-8")
    with tempfile.TemporaryDirectory() as views, tempfile.TemporaryDirectory() as making:
        job = dict(source=str(source), key=key, folder=folder, material=str(project.material), full=full, assets=making, views=views,
                   values=values, how={k: v for k, v in how.items() if k in PASSED}, seed=seed, metal=project.metal, game=project.game, flats=flats,
                   draw=str(project.work / f"{key}.svg") if draw else None, falls=str(project.work / "falls"))
        run = subprocess.run([*blender(), str(HERE / "build.py"), "--", json.dumps(job)],
                             capture_output=True, text=True, encoding="utf-8", errors="replace",
                             env=dict(os.environ, OPENBLAS_NUM_THREADS="1"))      # a fall solves thousands of small systems: sharing each between cores only slows it down
        done = [line for line in run.stdout.splitlines() if line.startswith("FORGE_JSON ")]
        if run.returncode or not done:
            print(f"FAIL {key}: Blender stopped\n{run.stdout[-1500:]}{run.stderr[-3000:]}")
            return True
        did = json.loads(done[0].split(" ", 1)[1])
        if "failed" in did:
            print(f"FAIL {key}: {did['failed']}")
            return True
        common.settle(Path(making), Path(assets))
        with np.load(Path(views) / "solids.npz") as z:
            triangles = [z[str(i)] for i in range(len(did["solids"]))]
        solids = [(n, on, t) for (n, on, *_), t in zip(did["solids"], triangles)]
        shots = []
        for i in range(6):
            with Image.open(Path(views) / f"{i}.png") as im:
                shots.append(im.convert("RGB"))
        w, h = shots[0].size
        whole = Image.new("RGB", (w * 3, h * 2))
        for i, s in enumerate(shots):
            whole.paste(s, (i % 3 * w, i // 3 * h))
        picture = project.work / f"{key}.png"
        whole.save(picture)
        out = assets / folder
        info, errors, warnings = audit.audit(out / f"{key}.obj", out / f"{key}_col.obj", how.get("TRIS"), how.get("SIZE"), not how.get("HANGS", False) and not did["grown"])
        loose, near = audit.attachments(solids)
        forgotten, unlike = audit.planned(how.get("PARTS"), did["solids"], [t for *_, t in solids], colours=not values)
        apart, uneven = joints.review(project.work / "joints", key, source.stem, did["joints"], triangles, project.recipes())
        lost, faint = audit.markings(did["marks"])
        if did["used"] < .25:
            faint.append(f"the model covers only {did['used']:.0%} of its texture, the rest is lost and details are blurred")
        told, since = news(project.work / f"{key}.last.json", [(n, w, t) for (n, *w), t in zip(did["solids"], triangles)], warnings + near + uneven + unlike + faint + did["moves"][1], fresh)
        bad = report(key, info, errors + loose + apart + forgotten + lost + did["moves"][0], told)
        for line in since:
            print(f"     {line}")
        films = moving(project, key, did["clips"], Path(views))
        if did["held"]:
            films = in_hands(project, key, Path(views), full, assets) + films
        renders = {**{v: Path(views) / f"flat_{v}.png" for v in flats}, **{f"even_{v}": Path(views) / f"even_{v}.png" for v in flats}}
        for line in compare.review(project, source.stem + (f":{which}" if which else ""), key, stem, source, out / f"{key}.obj", renders, picture, full, fresh, bad):
            print(f"     {line}")
    maps = f", maps {did['pixels']} px" if full else ""
    if page:
        import page as pages
        about = ast.get_docstring(ast.parse(source.read_text(encoding="utf-8"))) or ""
        file = project.work / f"{key}.html"
        weight = pages.write(file, key, about.partition("\n")[0], out, full, triangles, did["paints"], did["loops"])
    print(f"     shape {did['shape']} s, all {did['seconds']} s, {did['buried']} buried faces dropped{maps}\n     picture: {picture}")
    for line in films:
        print(f"     {line}")
    if page:
        print(f"     page: {file} ({weight / 1e6:.1f} MB)")
    if draw:
        print(f"     drawing: {project.work / key}.svg")
    return bad


def moving(project, key, clips, views):
    """One picture with a line per clip, and a film of each: what to say about them."""
    from PIL import Image
    said, lines = [], []
    for name, seconds in clips:
        shots = [Image.open(p).convert("RGB") for p in sorted(views.glob(f"clip_{name}_[0-9]*.png"))]
        film = project.work / f"{key}_{name}.gif"
        shots[0].save(film, save_all=True, append_images=shots[1:], duration=round(seconds * 1000 / len(shots)), loop=0)
        lines.append([shots[round(i * (len(shots) - 1) / 5)] for i in range(6)])
    if lines:
        w, h = lines[0][0].size
        whole = Image.new("RGB", (w * 6, h * len(lines)))
        for y, row in enumerate(lines):
            for x, s in enumerate(row):
                whole.paste(s, (x * w, y * h))
        whole.save(project.work / f"{key}_clips.png")
        said.append(f"clips: {project.work / f'{key}_clips.png'} (each one's film: {key}_CLIP.gif beside it): " + ", ".join(f"{name} {seconds:g} s" for name, seconds in clips))
    return said


def in_hands(project, key, views, full, assets):
    """The picture of an object in the hands, and the code that its prefab needs, written once."""
    from PIL import Image
    shots = [Image.open(p).convert("RGB") for p in sorted(views.glob("hand_[0-9].png"))]
    w, h = shots[0].size
    whole = Image.new("RGB", (w * 2, h * (len(shots) // 2)))
    for i, s in enumerate(shots):
        whole.paste(s, (i % 2 * w, i // 2 * h))
    whole.save(project.work / f"{key}_held.png")
    said = [f"in the hands: {project.work / f'{key}_held.png'}"]
    if full:
        code = assets.parent / "Code" / "ForgeHeld.cs"
        there = any(code.parent.rglob(code.name))            # moved to a subfolder, it still counts: a second copy would not compile
        if assets == project.assets and not there:
            code.parent.mkdir(exist_ok=True)
            shutil.copy(HERE / "templates" / "ForgeHeld.cs", code)
            said.append(f"code: {code} (yours from now on)")
        elif not there:
            said.append(f"its prefab needs {HERE / 'templates' / 'ForgeHeld.cs'} in the Code folder of the project")
        said.append(f"to hold it in the game: {key}.prefab in the StartingItems of the player's BaseInventoryComponent")
    return said


def together(project, recipe, keys):
    """One picture with the first view of several variants."""
    from PIL import Image
    shots = []
    for key in keys:
        if (project.work / f"{key}.png").exists():
            with Image.open(project.work / f"{key}.png") as im:
                shots.append(im.crop((0, 0, im.width // 3, im.height // 2)))
    if shots:
        across = min(4, len(shots))
        w, h = shots[0].size
        whole = Image.new("RGB", (across * w, -(-len(shots) // across) * h))
        for i, s in enumerate(shots):
            whole.paste(s, (i % across * w, i // across * h))
        whole.save(project.work / f"{project.prefix}{recipe}_variants.png")
        print(f"variants of {recipe}: {project.work / f'{project.prefix}{recipe}_variants.png'}")


def check(project, names, mend=False):
    """mend: only writes the .vmdl whose far versions start too near."""
    import audit
    import lod
    files = [Path(n) for n in names if Path(n).suffix in (".vmdl", ".obj")]
    if len(files) < len(names) or not names:
        if not project.root:
            sys.exit("no s&box project here: use --project, or give the path of a .vmdl or .obj")
        props = project.assets / project.folder
        for n in names:
            if Path(n).suffix not in (".vmdl", ".obj"):
                n = n.replace(":", "_")                       # the name of a model, or of its recipe as `make` takes it
                n = next((k for k in (n, project.prefix + n) if (props / k / f"{k}.vmdl").exists()), n)
                files.append(props / n / f"{n}.vmdl")
        if not names:
            files = sorted(props.glob(f"{project.prefix}*/{project.prefix}*.vmdl"))
    bad = seen = mended = 0
    for p in files:
        if not p.exists():
            print(f"FAIL {p.stem}: no file {p}")
            bad += 1
            continue
        drawn, solid = (p, p.with_name(p.stem + "_col.obj")) if p.suffix == ".obj" else audit.files_of(p)
        if not drawn:
            print(f"skip {p.stem}: no .obj")
            continue
        # `make --out` writes under a folder of any name: the one its .obj is found from, not the project's older copy
        base = next((q for q in p.resolve().parents if q.name == "Assets" or (q / drawn).is_file()), project.assets or p.parent)
        drawn, solid = (p.resolve(), solid.resolve()) if p.suffix == ".obj" else (base / drawn, solid and base / solid)
        if not drawn.exists():
            print(f"skip {p.stem}: {drawn} is missing")
            continue
        seen += 1
        said = p.read_text(encoding="utf-8") if p.suffix == ".vmdl" else ""
        new = lod.fitted(said, audit.Mesh(drawn).size()) if said else ""
        if mend:
            if new != said:
                p.write_text(new, encoding="utf-8", newline="\n")
                print(f"set  {p.stem}")
                mended += 1
            continue
        info, errors, warnings = audit.audit(drawn, solid)
        if new != said:
            warnings.append(f"its far versions are not set for its size, they may show too near: `lod {p.stem}`")
        bad += report(p.stem, info, errors, warnings)
    print(f"{seen} models read, {mended} set: s&box compiles them again" if mend else f"{seen} models checked, {bad} with an error")
    return bool(bad)


def skintokens(words):
    """`skintokens`: what is saved, or saves it. True when it failed."""
    import skeleton
    order, folder = (words[0].lower() if words else None), " ".join(words[1:])
    if order not in (None, "install", "yes", "no", "forget") or (order in ("install", "yes")) != bool(folder):
        sys.exit("skintokens install FOLDER, yes FOLDER, no, forget")
    if folder:
        folder = Path(folder).expanduser().resolve()
        try:
            wrong = skeleton.install(folder) and None if order == "install" else skeleton.ready(folder)
        except skeleton.SkeletonError as e:
            wrong = e
        if wrong:
            print(f"FAIL skintokens: {wrong}\n     nothing saved; `skintokens install {folder}` goes on from what is already there")
            return True
        order = "yes"
    kept = common.skintokens(order, folder)
    print(SKINTOKENS["yes" if kept not in (None, "no") else kept].format(folder=kept, room=skeleton.ROOM))
    return False


def bones(project, words):
    """`bones FILE SIZE TURN`: the joints of a finished model, for its recipe. True when it failed."""
    import skeleton
    try:
        name, size, turn = words[0], float(words[1]), float(words[2]) if len(words) > 2 else 0.0
        if len(words) > 3 or not size > 0:
            raise ValueError
    except (IndexError, ValueError):
        sys.exit("bones FILE SIZE TURN: the file in ref/, its longest side in metres and its turn, as in f.scan")
    source = next((p.resolve() for p in (*(folder / "ref" / name for folder in project.sources[::-1]), Path(name)) if p.is_file()), None)
    if not source:
        sys.exit(f"no {name} in {project.sources[-1] / 'ref'}")
    home = common.skintokens()
    if home in (None, "no"):
        print(SKINTOKENS[home].format(room=skeleton.ROOM))
        return True
    project.work.mkdir(parents=True, exist_ok=True)
    (project.work / ".gitignore").write_text("*\n", encoding="utf-8")
    picture = project.work / f"{source.stem}_bones.png"
    try:
        wrong = skeleton.ready(home)
        if wrong:
            raise skeleton.SkeletonError(f"{wrong}: `skintokens install {home}` repairs it")
        print("SkinTokens draws four skeletons, the best is kept: 5 to 10 minutes", flush=True)
        many, lines, notes = skeleton.propose(home, blender(), source, size, turn, picture)
    except skeleton.SkeletonError as e:
        print(f"FAIL {source.stem}: {e}")
        return True
    print(f"ok   {source.stem}: {many} joints found. For the recipe, after its first lines:\n")
    print("\n".join("    " + line for line in lines) + "\n")
    for note in notes:
        print(f"     to check: {note}")
    print(f"     picture: {picture}\n     Open it: every joint must be inside its limb. Then correct the lines, and `look`.")
    return False


def back(project, words):
    """`back NAME [TRY]`: an earlier recipe instead of the present one. True when it failed."""
    import compare
    if len(words) > 2 or words[1:] and not words[1].isdigit():
        sys.exit("back NAME, or back NAME TRY with the number of a try")
    name, _, which = words[0].partition(":")
    source = project.recipes().get(name) or project.recipes().get(name.removeprefix(project.prefix))      # not project.recipe(): the present one may be broken
    if not source:
        sys.exit(f"no recipe {name}")
    said = compare.back(project, words[0], project.prefix + source.stem + (f"_{which}" if which else ""), source, int(words[1]) if words[1:] else None)
    print(said)
    return said.startswith("FAIL")


def main(args):
    ap = argparse.ArgumentParser(prog="forge", usage=__doc__)
    ap.add_argument("order", choices=("look", "make", "back", "render", "scene", "check", "lod", "list", "help", "rule", "tripo", "bones", "skintokens", "fetch"))
    ap.add_argument("names", nargs="*")
    for option in ("--project", "--config", "--out"):
        ap.add_argument(option)
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--draw", action="store_true")
    ap.add_argument("--page", action="store_true")
    ap.add_argument("--here", action="store_true")
    ap.add_argument("--heavy", action="store_true")
    for option, kind, usual in (("--film", str, None), ("--frames", str, None), ("--size", str, None), ("--view", str, "hero"), ("--skin", str, None), ("--fps", float, 30), ("--seconds", float, None), ("--zoom", float, 1.0), ("--pose", str, "0,0,0")):
        ap.add_argument(option, type=kind, default=usual)
    ap.add_argument("--set", choices=common.SETS, default="studio")
    ap.add_argument("--quality", choices=tuple(common.QUALITY), default="good")
    ap.add_argument("--cpu", action="store_true")
    a = ap.parse_intermixed_args(args)
    if a.order == "help":
        import words
        print("\n\n".join(words.explain(w) for w in a.names or [""]))
        return False
    project = Project(a.project, a.config) if a.project else Project.find(Path.cwd(), a.config)
    if a.order == "list":
        for name, path in project.recipes().items():
            said = "".join(f"  :{v}" for v in getattr(common.load(path), "VARIANTS", {}))
            print(f"{name:20} {(ast.get_docstring(ast.parse(path.read_text(encoding='utf-8'))) or '-').splitlines()[0]}{said}")
        return False
    if a.order == "rule":
        if a.names:
            print(f"written in {project.add_rule(' '.join(a.names), a.here)}")
        print("\n".join(project.rules()) or "no rule yet")
        return False
    if a.order == "tripo":
        words = [n.lower() for n in a.names]
        if len(words) > 1 or not set(words) <= {"yes", "no", "forget", *common.MODELS}:
            sys.exit(f"tripo yes, no, forget, {' or '.join(common.MODELS)}")
        said, name = common.tripo(*words), common.tripo_model()
        print(TRIPO[said].format(name=name.upper(), version=common.MODELS[name]))
        return False
    if a.order == "fetch":
        import fetch
        return fetch.run(project.ref, a.names, a.size or "2k", a.heavy) if a.names else sys.exit("fetch what? a few words, or the name of one")
    if a.order == "skintokens":
        return skintokens(a.names)
    if a.order == "bones":
        return bones(project, a.names)
    if a.order in ("check", "lod"):
        return check(project, a.names, a.order == "lod")
    if a.order == "render":
        import render
        if not a.names:
            sys.exit("render what? the name of a model, or a .vmdl, .glb, .fbx or .obj file")
        try:
            print("\n".join(render.make(project, a.names, blender(), a.film, a.set, a.size or "1920x1080", a.quality, a.view, a.fps, a.seconds, a.skin, a.out, a.cpu, a.zoom, a.pose, a.frames)[1]))
        except render.AssetError as e:
            print(f"FAIL render: {e}")
            return True
        return False
    if not a.names:
        sys.exit("which recipe? " + ", ".join(project.recipes()))
    if a.order == "back":
        return back(project, a.names)
    if a.order == "scene":
        import scene
        for n in a.names:
            assets = Path(a.out).resolve() if a.out else project.assets or sys.exit("no s&box project here: use --project or --out")
            project.assets = assets
            try:
                made, path = scene.make(project, n, assets)
            except scene.SceneError as e:
                print(f"FAIL {n}: {e}")
                return True
            print(f"ok   {n}: {len(made.objects)} objects, {len(made.files)} files in {made.base}\n     scene: {path}")
            if made.kept:
                print(f"     warning: {path.name} was not as Forge last wrote it, and is replaced: what it was is kept in {made.kept}")
            if made.missing:
                print(f"     warning: not made yet, so not drawn: {', '.join(dict.fromkeys(made.missing))} (make them first)")
        return False
    if a.order == "look":
        assets = project.work / "look"
    elif a.out:
        assets = Path(a.out).resolve()
    elif project.root:
        assets = project.assets
    else:
        sys.exit("no s&box project here: use --project or --out")
    rules = project.rules()
    seen = all((project.work / f"{project.prefix}{n.removesuffix(':all').replace(':', '_')}.png").exists() for n in a.names) and not a.fresh
    if rules and seen:                                      # an AI pays again for each line it has already read
        print(f"{len(rules)} rules learnt from corrections, to respect: `rule` prints them")
    elif rules:
        print("rules learnt from corrections, to respect:\n" + "\n".join(rules))
    bad, made, todo = False, {}, []
    for n in a.names:
        recipe, _, which = n.partition(":")
        todo += [recipe, *(f"{recipe}:{v}" for v in getattr(project.recipe(recipe)[1], "VARIANTS", {}))] if which == "all" else [n]
    for one in todo:                                        # all of them first: nothing is written when one has to be renamed
        project.alone(one)
    import joints                                           # the first pieces must not be compared with the old ends of the next ones
    joints.forget(project.work / "joints", {project.prefix + one.replace(":", "_") for one in todo}, {n.removesuffix(":all") for n in a.names if n.endswith(":all")})
    for one in todo:
        key = project.prefix + one.replace(":", "_")
        picture = project.work / f"{key}.png"
        was = picture.stat().st_mtime_ns if picture.exists() else None
        bad |= build(project, one, a.order == "make", assets, a.fresh, a.draw, a.page)
        drawn = picture.exists() and picture.stat().st_mtime_ns != was      # a build that failed leaves the picture of an earlier run
        made.setdefault(one.partition(":")[0], []).append(key if drawn else None)
    for recipe, keys in made.items():
        if len(keys) > 1:
            together(project, recipe, [key for key in keys if key])
    return bad


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):                 # piped on Windows they are cp1252: an arrow in a rule would stop everything
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.exit(main(sys.argv[1:]))
