"""`render`: pictures and films of finished models, to show them: a site, a store page, an icon, a trailer. The checks have their own pictures (sheet.py).

This side reads the models and calls Blender (shot.py), which draws with Cycles, on the graphics card when there is one.
"""
import hashlib
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np

import asset
from asset import AssetError
from common import QUALITY

HERE = Path(__file__).resolve().parent
VIEWS = {"front": (0, 8), "left": (90, 8), "back": (180, 8), "right": (-90, 8), "top": (0, 89), "hero": (-38, 14)}
FILES = (".glb", ".gltf", ".fbx", ".obj")               # drawn as they are, with their own materials
SECONDS, HOLD = 6, .6                                   # of a full turn; at the end of a movement that stops
MOST = 1200                                             # frames in a film


def pair(text, mark, what):
    try:
        a, b = (float(x) for x in text.lower().split(mark))
        return a, b
    except ValueError:
        raise AssetError(f"{what}, not {text}") from None


def found(project, name):
    """The file of a model said by its name, its recipe's (chest, box:red) or its path."""
    if Path(name).suffix.lower() in (".vmdl", *FILES):
        if Path(name).is_file():
            return Path(name).resolve()
        raise AssetError(f"no file {name}")
    if not project.assets:
        raise AssetError("no s&box project here: use --project, or give the path of a file")
    key = name.replace(":", "_")
    for k in (project.prefix + key, key):
        if (project.assets / project.folder / k / f"{k}.vmdl").is_file():
            return project.assets / project.folder / k / f"{k}.vmdl"
    others = sorted(project.assets.rglob(f"{key}.vmdl"))
    if len(others) > 1:
        raise AssetError(f"several models are called {name}, give the path of one: " + ", ".join(str(p) for p in others[:5]))
    if not others:
        raise AssetError(f"no model {name} in {project.assets}" + (f": `make {name}` first" if key.split("_")[0] in project.recipes() or key in project.recipes() else ""))
    return others[0]


def root_of(path, project):
    """The Assets folder a model belongs to: its materials are named from there."""
    return next((p for p in path.parents if p.name.lower() == "assets"), project.assets or path.parent)


def movement(model, name, clips, fps, seconds):
    """The poses of clips played one after the other: (times in seconds, {bone: {"position", "orientation"}}, whether it loops, the whole length)."""
    parts = []
    for c in clips:
        if c not in model["clips"]:
            raise AssetError(f"{name} has no movement {c}: {', '.join(model['clips']) or 'none'}, or turn")
        file, loops = model["clips"][c]
        if not Path(file).is_file():
            raise AssetError(f"{name}: {file} is missing")
        one = asset.clip(file)
        ends = [v for t in one["bones"].values() for v in t.values()]
        same = len(one["times"]) > 1 and all(np.abs(v[0] - v[-1]).max() < 1e-3 or np.abs(v[0] + v[-1]).max() < 1e-3 for v in ends)
        parts.append((one, bool(loops) if loops is not None else same))
    if len(parts) == 1 and parts[0][1] and parts[0][0]["times"][-1] > 0:             # whole rounds, about as long as asked
        one = parts[0][0]
        rounds = max(1, round((seconds or 4) / one["times"][-1]))
        times = np.concatenate([one["times"][:-1] + r * one["times"][-1] for r in range(rounds)] + [[rounds * one["times"][-1]]])
        bones = {b: {w: np.concatenate([v[:-1]] * rounds + [v[-1:]]) for w, v in t.items()} for b, t in one["bones"].items()}
        last = float(times[-1])
        whole = max(1, round(last * fps)) / fps          # ends on a frame: no jump where it starts again
        times = np.r_[times[-2] - last, times, times[1] + last] * whole / last      # one more on either side, for the blur of the first frame and of the last
        return times, {b: {w: np.concatenate([v[-2:-1], v, v[1:2]]) for w, v in t.items()} for b, t in bones.items()}, True, whole
    start, times, bones = 0.0, [], {}
    names = {b: set(t) for one, _ in parts for b, t in one["bones"].items()}
    for one, _ in parts:
        times.append(one["times"] + start)
        start = times[-1][-1] + 1 / fps
        for b, what in names.items():
            for w in what:
                bones.setdefault(b, {}).setdefault(w, []).append(one["bones"].get(b, {}).get(w, np.full((len(one["times"]), 1), np.nan)))
    for b, t in bones.items():
        for w, many in t.items():
            wide = max(m.shape[1] for m in many)
            whole = np.concatenate([np.broadcast_to(m, (len(m), wide)) for m in many]).copy()
            known = np.flatnonzero(~np.isnan(whole[:, 0]))      # a clip that does not move this bone leaves it where it is
            whole = whole[known[np.clip(np.searchsorted(known, np.arange(len(whole)), "right") - 1, 0, None)]]
            if w == "orientation":
                whole *= np.cumprod(np.r_[1, np.where((whole[1:] * whole[:-1]).sum(1) < 0, -1, 1)])[:, None]
            t[w] = whole
    times = np.concatenate(times)
    return times, bones, False, float(times[-1]) + HOLD


def gathered(project, names, skin, film, fps, seconds, folder):
    """Reads every model into `folder`: (what Blender needs to know of each, seconds of the film, whether it loops, warnings)."""
    said, notes, lasts, loops = [], [], [], []
    clips = [] if film in (None, "turn") else film.split(",")
    for i, name in enumerate(names):
        path = found(project, name)
        if path.suffix.lower() in FILES:
            if clips or skin:
                raise AssetError(f"{path.name}: a movement or a skin is read from a .vmdl; this file can only `turn`")
            said.append(dict(name=path.stem, file=str(path)))
            continue
        m = asset.model(path, root_of(path, project), skin)
        if m["lost"]:
            notes.append(f"{path.stem}: not found, so drawn without: {', '.join(m['lost'][:4])}" + (f" and {len(m['lost']) - 4} more" if len(m["lost"]) > 4 else ""))
        arrays, pieces = {}, []
        for j, p in enumerate(m["pieces"]):
            for k in ("v", "faces", "uv", "normals", "wears", "who", "much"):
                if p.get(k) is not None:
                    arrays[f"{j}_{k}"] = p[k]
            pieces.append(dict(paints=p["paints"], bones=p.get("bones", [])))
        one = dict(name=path.stem, pieces=pieces, arrays=str(folder / f"{i}.npz"), moves=False, lamps=[] if skin else asset.lamps(path))
        if clips:
            times, bones, loop, last = movement(m, path.stem, clips, fps, seconds)
            arrays["times"] = times
            for b, t in bones.items():
                arrays.update({f"move/{w}/{b}": v for w, v in t.items()})
            one["moves"] = True
            lasts.append(last)
            loops.append(loop)
        np.savez(one["arrays"], **arrays)
        said.append(one)
    if film == "turn":
        return said, seconds or SECONDS, True, notes
    return said, max(lasts, default=0), all(loops), notes


def passage(text, frames):
    """(first, last) of the frames asked for, counted from 1, both drawn: "60:90", "60:" goes on to the end."""
    a, _, b = text.partition(":")
    try:
        first, last = int(a or 1), int(b or frames)
    except ValueError:
        first = 0
    if ":" not in text or not 1 <= first <= last <= frames:
        raise AssetError(f"--frames is the first and the last one to draw, such as 60:90, or 60: to go on to the end; this film has {frames}")
    return first, last


def signature(job, paths):
    """Changes with anything that changes a frame: the frames of a film that was stopped are used again only when nothing did."""
    h = hashlib.sha256(json.dumps({k: v for k, v in job.items() if k != "out"}, sort_keys=True, default=str).encode())      # with the number of frames: a turn is shared out between them
    for p in sorted(paths):
        h.update(Path(p).read_bytes() if p.endswith(".npz") else f"{p}{Path(p).stat().st_mtime_ns}".encode())
    for p in ("shot.py", "render.py"):
        h.update((HERE / p).read_bytes())
    return h.hexdigest()


def pictures(said):
    return {f for m in said for p in m.get("pieces", ()) for paint in p["paints"] if paint for f in paint["maps"].values() if isinstance(f, str)}


def make(project, names, blender, film=None, place="studio", size="1920x1080", quality="good", view="hero", fps=30, seconds=None, skin=None, out=None, cpu=False, zoom=1.0, pose="0,0,0", only=None):
    """Draws the models, side by side, in one picture or one film. Returns the file and what to say about it."""
    wide, high = (int(x) for x in pair(size, "x", "--size is WIDTHxHEIGHT in pixels, such as 1920x1080"))
    if not 16 <= min(wide, high) <= max(wide, high) <= 8192:
        raise AssetError("--size: from 16 to 8192 pixels")
    turn, rise = VIEWS[view] if view in VIEWS else pair(view, ",", f"--view is {', '.join(VIEWS)}, or two angles in degrees, round and up, such as --view=-38,14")
    if not -89 <= rise <= 89:
        raise AssetError("--view: the second angle goes from -89 to 89")
    if not 1 <= fps <= 120 or seconds is not None and not seconds > 0 or not zoom > 0:
        raise AssetError("--fps goes from 1 to 120; --seconds and --zoom are above 0")
    try:
        turned = [float(x) for x in pose.split(",")]
        if len(turned) != 3:
            raise ValueError
    except ValueError:
        raise AssetError(f"--pose is three angles in degrees about x, y and z, such as --pose=0,90,0, not {pose}") from None
    if only and not film:
        raise AssetError("--frames goes with --film: it draws a part of it")
    how = QUALITY[quality]
    wide, high = (max(16, round(x * how["scale"])) for x in (wide, high))
    if film:
        wide, high = wide + wide % 2, high + high % 2    # H.264 wants even sizes
    folder = Path(out).resolve() if out else project.work / "renders"
    folder.mkdir(parents=True, exist_ok=True)
    if not out:
        (project.work / ".gitignore").write_text("*\n", encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        said, last, loops, notes = gathered(project, names, skin, film, fps, seconds, Path(tmp))
        frames = max(1, round(last * fps)) if film else 1
        if frames > MOST:
            raise AssetError(f"{frames} frames: a film has {MOST} at most; lower --seconds or --fps")
        first, until = passage(only, frames) if only else (1, frames)
        part = (first, until) != (1, frames)
        stem = "-".join(["_".join(m["name"] for m in said)[:80], *([skin] if skin else []), place, *([film.replace(",", "-")] if film else []), *([view.replace(",", "_")] if view != "hero" else []),
                         *(["draft"] if quality == "draft" else [])])
        file = folder / (stem + (f"-{first}_{until}" if part else "") + (".png" if not film else ".webm" if place == "clear" else ".mp4"))
        job = dict(models=said, wide=wide, high=high, place=place, turn=turn, rise=rise, zoom=zoom, pose=turned, film=film, frames=frames, fps=fps, cpu=cpu, loops=loops, **{k: how[k] for k in ("samples", "noise", "bounces")})
        kept = folder / f"{stem}_frames"
        if film:
            mark = signature(job | dict(models=[{k: v for k, v in m.items() if k != "arrays"} for m in said]), {m["arrays"] for m in said if "arrays" in m} | {m["file"] for m in said if "file" in m} | pictures(said))
            if kept.exists() and (not (kept / "job").is_file() or (kept / "job").read_text() != mark):
                shutil.rmtree(kept)
            kept.mkdir(exist_ok=True)
            (kept / "job").write_text(mark)
        job.update(out=str(file), folder=str(kept), first=first, until=until)
        (Path(tmp) / "job.json").write_text(json.dumps(job), encoding="utf-8")
        start = time.time()
        device = run([*blender, str(HERE / "shot.py"), "--", str(Path(tmp) / "job.json")], until - first + 1)
        if film and not part:                            # those of a passage wait for the whole film
            shutil.rmtree(kept)
    lines = [f"ok   {file}", f"     {wide}x{high}" + (f", frames {first} to {until} of {frames}, {(until - first + 1) / fps:.1f} s" if part else f", {frames} frames, {frames / fps:.1f} s{', loops' if loops else ''}" if film else "") + f", {device}, {time.time() - start:.0f} s"]
    return file, lines + [f"     warning: {n}" for n in notes]


def run(command, frames):
    """Runs Blender, says how far a film is, returns what drew it."""
    device, tail, told, start, first = "", [], 0.0, time.time(), 0
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace") as p:
        for line in p.stdout:
            if line.startswith("SHOT "):
                kind, _, rest = line[5:].strip().partition(" ")
                if kind == "device":
                    device, start = rest, time.time()
                elif kind == "failed":
                    p.wait()
                    raise AssetError(rest)
                elif kind == "frame":
                    done, new = (int(x) for x in rest.split())
                    first += new
                    if first and (time.time() - told > 30 or done == frames):
                        told = time.time()
                        print(f"     frame {done} of {frames}, about {(time.time() - start) / first * (frames - done) / 60:.0f} min left", flush=True)
                continue
            tail = [*tail[-40:], line]
    if p.returncode or not device:
        raise AssetError("Blender stopped\n" + "".join(tail))
    return device
