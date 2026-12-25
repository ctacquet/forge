"""Forge sbox: from a short recipe to a prop s&box can load, and a check of the models a project has (README.md).

  python <forge-sbox> look jerrycan          shape, checks and a picture, in seconds (nothing written in Assets)
  python <forge-sbox> make jerrycan          everything, in the project's Assets, and the picture
  python <forge-sbox> check [name ...]       what is wrong with models (all those of the project's props folder without a name; a .vmdl or .obj path works too)
  python <forge-sbox> list                   the recipes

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
from common import Project  # noqa: E402


def report(name, info, errors, warnings):
    size = " x ".join(f"{x:.2f}" for x in info.get("size", []))
    print(f"{'FAIL' if errors else 'ok  '} {name}: {info.get('tris')} tris, {size} m, {info.get('collision', 'no')} collision tris")
    for level, lines in (("error", errors), ("warning", warnings)):
        for line in lines:
            print(f"     {level}: {line}")
    return bool(errors)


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


def build(project, name, full, assets):
    from PIL import Image

    import audit
    source, module = project.recipe(name)
    key = project.prefix + source.stem
    folder = f"{project.folder}/{key}"
    with tempfile.TemporaryDirectory() as views:
        job = dict(source=str(source), key=key, folder=folder, material=str(project.material), full=full, assets=str(assets), views=views)
        run = subprocess.run([*blender(), str(HERE / "build.py"), "--", json.dumps(job)],
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        done = [line for line in run.stdout.splitlines() if line.startswith("FORGE_JSON ")]
        if run.returncode or not done:
            print(f"FAIL {key}: Blender stopped\n{run.stdout[-1500:]}{run.stderr[-3000:]}")
            return True
        did = json.loads(done[0].split(" ", 1)[1])
        if "failed" in did:
            print(f"FAIL {key}: {did['failed']}")
            return True
        shots = []
        for i in range(3):
            with Image.open(Path(views) / f"{i}.png") as im:
                shots.append(im.convert("RGB"))
    project.work.mkdir(parents=True, exist_ok=True)
    (project.work / ".gitignore").write_text("*\n", encoding="utf-8")
    whole = Image.new("RGB", (sum(s.width for s in shots), shots[0].height))
    for i, s in enumerate(shots):
        whole.paste(s, (i * s.width, 0))
    picture = project.work / f"{key}.png"
    whole.save(picture)
    out = assets / folder
    bad = report(key, *audit.audit(out / f"{key}.obj", out / f"{key}_col.obj", getattr(module, "TRIS", None), getattr(module, "SIZE", None),
                                   not getattr(module, "HANGS", False)))
    maps = f", maps {did['pixels']} px" if full else ""
    print(f"     shape {did['shape']} s, all {did['seconds']} s, {did['buried']} buried faces dropped{maps}\n     picture: {picture}")
    return bad


def check(project, names):
    import audit
    files = [Path(n) for n in names if Path(n).suffix in (".vmdl", ".obj")]
    if len(files) < len(names) or not names:
        if not project.root:
            sys.exit("no s&box project here: use --project, or give the path of a .vmdl or .obj")
        props = project.assets / project.folder
        files += [props / n / f"{n}.vmdl" for n in names if Path(n).suffix not in (".vmdl", ".obj")]
        if not names:
            files = sorted(props.glob(f"{project.prefix}*/{project.prefix}*.vmdl"))
    bad = seen = 0
    for p in files:
        if not p.exists():
            print(f"FAIL {p.stem}: no file {p}")
            bad += 1
            continue
        drawn, solid = (p, p.with_name(p.stem + "_col.obj")) if p.suffix == ".obj" else audit.files_of(p)
        if not drawn:
            print(f"skip {p.stem}: no .obj")
            continue
        base = next((q for q in p.resolve().parents if q.name == "Assets"), project.assets or p.parent)
        drawn, solid = (p.resolve(), solid.resolve()) if p.suffix == ".obj" else (base / drawn, solid and base / solid)
        if not drawn.exists():
            print(f"skip {p.stem}: {drawn} is missing")
            continue
        seen += 1
        bad += report(p.stem, *audit.audit(drawn, solid))
    print(f"{seen} models checked, {bad} with an error")
    return bool(bad)


def main(args):
    ap = argparse.ArgumentParser(prog="forge-sbox", usage=__doc__)
    ap.add_argument("order", choices=("look", "make", "check", "list"))
    ap.add_argument("names", nargs="*")
    for option in ("--project", "--config", "--out"):
        ap.add_argument(option)
    a = ap.parse_intermixed_args(args)
    project = Project(a.project, a.config) if a.project else Project.find(Path.cwd(), a.config)
    if a.order == "list":
        for name, path in project.recipes().items():
            print(f"{name:20} {(ast.get_docstring(ast.parse(path.read_text(encoding='utf-8'))) or '-').splitlines()[0]}")
        return False
    if a.order == "check":
        return check(project, a.names)
    if not a.names:
        sys.exit("which recipe? " + ", ".join(project.recipes()))
    if a.order == "look":
        assets = project.work / "look"
    elif a.out:
        assets = Path(a.out).resolve()
    elif project.root:
        assets = project.assets
    else:
        sys.exit("no s&box project here: use --project or --out")
    bad = False
    for n in a.names:
        bad |= build(project, n, a.order == "make", assets)
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
