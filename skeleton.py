"""The joints of a finished model, found by SkinTokens (optional: MIT, free, runs on the person's own graphics card) and written as the lines of a recipe.
Its bones only: Forge sbox puts its own on the model, with its own weights and movements. `plain.py` is the part that needs Blender."""
import json
import os
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

SOURCE, COMMIT = "https://github.com/VAST-AI-Research/SkinTokens", "273b691d35989d71cd17ff2895fdc735097b92d1"
ROOM = 25                       # gigabytes to have free: it takes about 10 once installed
# what makes it run without compiling flash-attn, and keeps its little server, which believes all it is sent, on this computer: (file, was, becomes)
CHANGES = [("src/model/tokenrig.py", 'attn_implementation="flash_attention_2"', 'attn_implementation="sdpa"'),
           ("src/server/spec.py", '_attn_implementation="flash_attention_2"', '_attn_implementation="sdpa"'),
           ("src/server/spec.py", 'BPY_SERVER = f"http://localhost:', 'BPY_SERVER = f"http://127.0.0.1:'),
           ("src/server/bpy_server.py", "host='0.0.0.0'", "host='127.0.0.1'"),
           ("demo.py", "num_workers=1", "num_workers=0"),
           ("demo.py", "def wait_for_bpy_server(timeout=30)", "def wait_for_bpy_server(timeout=180)")]      # half a minute is short for a busy disk
ATTENTION = '''"""Stands in for flash-attn: same call, done by PyTorch."""
from torch.nn.functional import scaled_dot_product_attention


def flash_attn_func(q, k, v, **kw):
    q, k, v = (x.transpose(1, 2) for x in (q, k, v))
    if q.shape[1] != k.shape[1]:
        n = q.shape[1] // k.shape[1]
        k, v = k.repeat_interleave(n, 1), v.repeat_interleave(n, 1)
    return scaled_dot_product_attention(q, k, v).transpose(1, 2), None
'''


class SkeletonError(Exception):
    pass


# ---- SkinTokens on this computer
def python(home):
    return Path(home) / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def around(home):
    """Everything it downloads stays in its folder, and it sends no statistics."""
    home = Path(home)
    return dict(os.environ, UV_CACHE_DIR=str(home / ".uv-cache"), UV_PYTHON_INSTALL_DIR=str(home / ".python"), UV_PYTHON_INSTALL_REGISTRY="0", UV_PYTHON_INSTALL_BIN="0",
                UV_NO_CONFIG="1", HF_HOME=str(home / ".hf"), HF_HUB_DISABLE_TELEMETRY="1", GRADIO_ANALYTICS_ENABLED="False", TORCH_HOME=str(home / ".torch"),
                VIRTUAL_ENV=str(home / "venv"), PYTHONUTF8="1", NO_PROXY="127.0.0.1,localhost")


def ready(home):
    """What is missing in that folder, or None."""
    for p in (python(home), Path(home) / "repo" / "demo.py", Path(home) / "repo" / "flash_attn_interface.py"):
        if not p.exists():
            return f"{p} is missing"
    if not any((Path(home) / "repo" / "experiments").glob("*/*.ckpt")):
        return "its trained models are missing"
    text = {f: (Path(home) / "repo" / f).read_text(encoding="utf-8") for f, *_ in CHANGES}
    return next((f"{f} has not been changed for Forge sbox ({new})" for f, _, new in CHANGES if new not in text[f]), None)


def change(repo):
    for file, was, new in CHANGES:
        path = Path(repo) / file
        text = path.read_text(encoding="utf-8")
        if new in text:
            continue
        if was not in text:
            raise SkeletonError(f"{file} is not the one expected: no {was}")
        path.write_text(text.replace(was, new), encoding="utf-8", newline="\n")
    (Path(repo) / "flash_attn_interface.py").write_text(ATTENTION, encoding="utf-8", newline="\n")


def install(home):
    """All in that folder, nothing in the system. Can be started again after a failure: what is done is kept."""
    home = Path(home).resolve()
    for tool, how in (("git", "https://git-scm.com"), ("uv", "https://docs.astral.sh/uv/"), ("nvidia-smi", "it needs an NVIDIA graphics card")):
        if not shutil.which(tool):
            raise SkeletonError(f"no {tool}: {how}")
    there = next(p for p in (home, *home.parents) if p.exists())
    free = shutil.disk_usage(there).free / 1e9
    if free < ROOM:
        raise SkeletonError(f"{free:.0f} GB free on this disk, {ROOM} are needed")
    home.mkdir(parents=True, exist_ok=True)
    repo, env = home / "repo", around(home)

    def step(said, *command, at=home):
        print(f"     {said}", flush=True)
        if subprocess.run([str(c) for c in command], cwd=at, env=env).returncode:
            raise SkeletonError(f"stopped at: {said}")
    head = repo / ".git" / "HEAD"
    if not head.exists() or head.read_text(encoding="utf-8", errors="replace").strip() != COMMIT:      # the checkout writes it last: .git alone may be a download cut short
        step("a folder for its code", "git", "init", "--quiet", repo)
        step("its code", "git", "fetch", "--quiet", SOURCE, COMMIT, at=repo)
        (repo / ".git" / "index.lock").unlink(missing_ok=True)                  # left by a cut, it would stop the checkout every time
        step("the version Forge sbox knows", "git", "-c", "advice.detachedHead=false", "checkout", "--quiet", "--force", COMMIT, at=repo)
    change(repo)
    if not python(home).exists():
        step("Python 3.11", "uv", "venv", "--managed-python", "--python", "3.11", home / "venv")
    step("PyTorch (3 GB)", "uv", "pip", "install", "torch==2.7.0", "torchvision==0.22.0", "--index-url", "https://download.pytorch.org/whl/cu128")
    (home / "limits.txt").write_text("transformers>=4.57,<5\n", encoding="utf-8")
    step("its other packages", "uv", "pip", "install", "-r", repo / "requirements.txt", "psutil", "scipy", "-c", home / "limits.txt")
    step("Blender as a package", "uv", "pip", "install", "--no-deps", "bpy==4.5.18", "--index-url", "https://download.blender.org/pypi/")
    step("its trained models", python(home), "download.py", "--model", at=repo)
    wrong = ready(home)
    if wrong:
        raise SkeletonError(wrong)
    return home


def stop(run):
    """Ends it and all it started: the little server of SkinTokens would outlive it, and keep its output open."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(run.pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.killpg(run.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    run.kill()
    run.wait()


def find(home, model, into, draws):
    """Runs SkinTokens on a plain glb, several times in one go: it draws at random, and one skeleton in a few is poor. The files it wrote in `into`."""
    models = Path(into) / "asked"
    models.mkdir(parents=True)
    for k in range(draws):
        shutil.copy(model, models / f"{k + 1}.glb")
    out = Path(into) / "found"
    # not subprocess.run: past the time limit it ends demo.py alone, then on Windows waits without limit for the output its server still holds
    run = subprocess.Popen([str(python(home)), "demo.py", "--input", str(models), "--output", str(out), "--use_transfer"], cwd=Path(home) / "repo", env=around(home),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", start_new_session=True)
    try:
        said = "".join(run.communicate(timeout=600 + 600 * draws))
    except subprocess.TimeoutExpired:
        stop(run)
        said = "it had not finished: is the graphics card busy with a game or the editor?"
    except BaseException:                                                       # Ctrl+C: nothing is left running either
        stop(run)
        raise
    files = sorted(out.rglob("*.glb"))
    if not files:
        raise SkeletonError(f"SkinTokens stopped\n{said[-2500:]}")
    return files


# ---- what it found
class Found:
    """up (the bone each grows on, -1 for the first) and at, for each bone; the points of the skin and the bone that leads each. Metres, x ahead, z up."""

    def __init__(self, up, at, points, lead):
        self.up, self.at, self.points, self.lead = list(up), np.array(at, float), np.array(points, float), np.array(lead)
        self.kids = [[j for j, p in enumerate(self.up) if p == i] for i in range(len(self.up))]

    def under(self, i):
        """It and all that grows on it."""
        return [i] + [k for j in self.kids[i] for k in self.under(j)]

    def skin(self, bones):
        return self.points[np.isin(self.lead, bones)]


def read(path):
    """The skeleton and the skin of a glb that is not compressed, as SkinTokens writes it."""
    raw = Path(path).read_bytes()
    size = struct.unpack("<I", raw[12:16])[0]
    said, data = json.loads(raw[20:20 + size]), raw[28 + size:]

    def table(i):
        a = said["accessors"][i]
        v = said["bufferViews"][a["bufferView"]]
        kind = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
        start, each = v.get("byteOffset", 0) + a.get("byteOffset", 0), wide * np.dtype(kind).itemsize
        rows = np.lib.stride_tricks.as_strided(np.frombuffer(data, "u1", offset=start), (a["count"], each), (v.get("byteStride") or each, 1))
        return np.frombuffer(rows.tobytes(), kind).reshape(a["count"], wide)
    if not said.get("skins"):
        raise SkeletonError("no skeleton in what SkinTokens wrote")
    skin = said["skins"][0]
    joints = skin["joints"]
    parent = {c: i for i, n in enumerate(said["nodes"]) for c in n.get("children", ())}
    up = [joints.index(parent[j]) if parent.get(j) in joints else -1 for j in joints]
    at = np.linalg.inv(table(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float))[:, :3, 3]
    points, lead = [], []
    for part in (p for m in said["meshes"] for p in m["primitives"] if "JOINTS_0" in p["attributes"]):
        a = part["attributes"]
        points.append(table(a["POSITION"]))
        lead.append(np.take_along_axis(table(a["JOINTS_0"]), table(a["WEIGHTS_0"]).argmax(1)[:, None], 1)[:, 0])
    turn = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])      # its y is up
    return Found(up, at @ turn.T, np.concatenate(points) @ turn.T, np.concatenate(lead))


class Limb:
    """A chain of bones that leaves the trunk, from its first joint to its last; past it, what grows on it (fingers)."""

    def __init__(self, found, bones):
        self.found, self.bones, self.at = found, bones, found.at[bones]
        self.all = found.under(bones[0])
        self.skin = found.skin(found.under(bones[-1]))
        self.tip = self.at[-1]
        self.y = float(self.at[:, 1].mean())

    def leg(self, front=False):
        """[top, middle, ankle, sole]: hip, knee and hock, or, for a front leg, shoulder, elbow and wrist. The bones of the foot are left to its sole."""
        at = self.at[:-1] if len(self.at) > 3 and self.at[-1, 2] < .2 * self.at[0, 2] else self.at
        at = at[1:4] if front and len(at) > 3 else at[:3]                       # before the shoulder comes its blade
        foot = self.found.skin(self.found.under(self.bones[-2]))
        near = np.min([np.linalg.norm(foot[:, :2] - p[:2], axis=1) for p in self.at[-2:]], axis=0) < .12 * self.found.points[:, 2].max()
        near &= foot[:, 1] * self.y > 0                                         # not what it took of another foot
        foot = foot[near] if near.any() else foot
        low = foot[foot[:, 2] < foot[:, 2].min() + .03 * at[:, 2].max()]
        return [*at, np.array([*(low[:, :2].min(0) + low[:, :2].max(0)) / 2, 0])]


def limbs(found):
    """(the trunk, from the root to the head; the limbs)."""
    n = len(found.up)
    whole = {i: found.under(i) for i in range(n)}
    root = found.up.index(-1)
    high = found.points[:, 2].max()
    wide = .02 * high

    def both(i):
        y = found.at[whole[i]][:, 1]
        return y.max() > wide and y.min() < -wide
    # the trunk goes on along the middle, by the bone that carries something on both sides: legs, arms, ears
    trunk = [root]
    while True:
        middle = [j for j in found.kids[trunk[-1]] if abs(found.at[j, 1]) < wide and both(j)]
        if not middle:
            break
        trunk.append(max(middle, key=lambda j: len(whole[j])))
    # then up to a head that carries nothing
    for j in found.kids[trunk[-1]]:
        last = whole[j][-1]
        if len(trunk) > 1 and abs(found.at[j, 1]) < wide and found.at[last, 2] > found.at[trunk[-1], 2] + .05 * high:
            trunk += whole[j]
            break
    out = []
    for i in trunk:
        grow = [j for j in found.kids[i] if j not in trunk]
        for j in grow:
            chain = [j]
            if abs(found.at[j, 1]) < wide:
                while len(found.kids[chain[-1]]) == 1 and abs(found.at[found.kids[chain[-1]][0], 1]) < wide:
                    chain.append(found.kids[chain[-1]][0])
                if any(abs(found.at[k, 1]) > wide for k in whole[j]):           # a pelvis: what it carries counts, not the bone itself
                    grow += found.kids[chain[-1]]
                    continue
            else:
                while found.kids[chain[-1]]:
                    over = [k for k in found.kids[chain[-1]] if abs(found.at[k, 1]) > wide and found.at[k, 1] * found.at[j, 1] < 0]
                    grow += over                                                # the leg of the other side, hung on this one
                    own = [k for k in found.kids[chain[-1]] if k not in over]
                    down = [k for k in own if found.skin(whole[k])[:, 2].min(initial=high) < .06 * high]
                    if len(own) != 1 and not down:                              # the fingers of a hand
                        break
                    chain.append(own[0] if len(own) == 1 else min(down, key=lambda k: found.at[whole[k]][:, 2].min()))
            out.append((i, Limb(found, chain)))
    return trunk, out


def spine(found, front, rump):
    """From the tail to the head, along the middle: (the bones behind the front legs, those ahead of them, the tail). front: the bone these legs grow on; rump: x that the tail is behind.
    The skeleton may start anywhere, and hang the hind legs on a bone of its own."""
    tall = found.points[:, 2].max()
    middle = {i for i in range(len(found.up)) if abs(found.at[i, 1]) < .02 * tall}
    way, line = {front: []}, [front]                                            # each one's way back to the front legs
    for i in line:
        for j in [*found.kids[i], found.up[i]]:
            if j in middle and j not in way:
                way[j] = [*way[i], j]
                line.append(j)
    ends = [i for i in line if i != front]
    share = np.bincount(found.lead, minlength=len(found.up)) / len(found.lead)
    x = found.at[:, 0]
    before = [i for i in ends if x[way[i][0]] > x[front] and x[i] > x[front]]
    if not before:
        return [], [], []
    ears = [i for i in before if any(k not in middle for k in found.kids[i])]
    heads = ears or [i for i in before if share[i] > .02] or before
    ahead = way[max(heads, key=lambda i: (len(way[i]), x[i]))]
    behind = [i for i in ends if x[i] < x[front]]
    last = way[min(behind, key=lambda i: x[i])] if behind else []

    def thin(i):
        """A tail, not a rump: what it leads is narrow."""
        skin = found.skin([i])
        return not len(skin) or np.quantile(np.abs(skin[:, 1]), .8) < .065 * tall
    n = next((k for k, i in enumerate(last) if x[i] < rump and thin(i)), len(last))
    return [front, *last[:n]][::-1], ahead, last[n:]


def pairs(some, tall):
    """[(left, right)] of the limbs that mirror each other, and those that are alone."""
    left, alone, out = [l for l in some if l[1].y > .02 * tall], [l for l in some if abs(l[1].y) <= .02 * tall], []
    right = [l for l in some if l[1].y < -.02 * tall]
    for l in left:
        near = min(right, key=lambda r: np.linalg.norm(r[1].at[0] * (1, -1, 1) - l[1].at[0]), default=None)
        if near and np.linalg.norm(near[1].at[0] * (1, -1, 1) - l[1].at[0]) < .15 * tall:
            right.remove(near)
            out.append((l, near))
        else:
            alone.append(l)
    return out, alone + right


def said(p):
    return "(" + ", ".join(f"{x:.3f}".rstrip("0").rstrip(".").replace("-0", "0") if abs(x) < .0005 else f"{x:.3f}".rstrip("0").rstrip(".") for x in p) + ")"


def row(points):
    return "(" + ", ".join(said(p) for p in points) + ")"


def flat(p):
    return np.array([p[0], 0, p[2]])


def evened(a, b):
    """The left one, the mean of both."""
    return [(np.array(p) + np.array(q) * (1, -1, 1)) / 2 for p, q in zip(a, b)]


def suggest(found):
    """(the lines to put in a recipe, {name: joints} for the picture, what to look at)."""
    tall = float(found.points[:, 2].max())
    long = float(np.ptp(found.points[:, 0]))
    trunk, some = limbs(found)
    ground = [l for l in some if len(l[1].bones) > 1 and l[1].skin.size and l[1].skin[:, 2].min() < .06 * tall and abs(l[1].y) > .02 * tall]
    legs, lone = pairs(ground, tall)
    rest = [l for l in some if l not in ground]
    legs.sort(key=lambda p: -p[0][1].at[-1][0])
    notes = [f"a leg without its mirror, near {said(l.at[0])}: left out" for _, l in lone]
    if not legs:
        raise SkeletonError("no pair of legs in what SkinTokens found: is the front of the model at +x (turn), and does it stand on its feet?")
    if len(legs) == 2 and legs[0][0][1].at[-1][0] - legs[1][0][1].at[-1][0] > .2 * long:
        on = found.up[legs[0][0][1].bones[0]]
        behind, ahead, tail = spine(found, on, np.mean([l.at[0][0] for _, l in legs[1]]) - .03 * long)
        if ahead:
            return four(found, behind, ahead, tail, legs, tall, long, notes)
    return other(found, trunk, legs, rest, trunk[-1], tall, notes)


def four(found, behind, ahead, tail, legs, tall, long, notes):
    """The joints of f.quadruped."""
    front, hind = (tuple(l.leg(k == 0) for _, l in pair) for k, pair in enumerate(legs))
    if any(len(p) < 4 for p in (*front, *hind)):
        raise SkeletonError("a leg with fewer than three joints in what SkinTokens found")
    neck, head = flat(found.at[ahead[0]]), flat(found.at[ahead[-1]])
    if len(ahead) < 2:
        neck = (flat(found.at[behind[-1]]) + head) / 2
        notes.append("the neck is a guess: no joint of its own was found")
    over = float(np.mean([p[1][0] for p in front]))                             # the elbow is under the end of the spine
    chest = np.array([min(over, neck[0] - .05 * long), 0, 0])
    hips = np.array([np.mean([p[0][0] for p in hind]), 0, 0])
    x, z = zip(*sorted((found.at[i][0], found.at[i][2]) for i in behind + ahead))
    chest[2], hips[2] = np.interp(chest[0], x, z), np.interp(hips[0], x, z)
    face = found.points[found.points[:, 0] > chest[0]]
    tip = face[face[:, 0] > face[:, 0].max() - .02 * long]
    nose = np.array([tip[:, 0].mean(), 0, tip[:, 2].mean()])
    if tail:
        base = flat(found.at[tail[0]])
        ends = found.skin(tail)
        ends = ends[np.abs(ends[:, 1]) < .05 * tall]                            # not what it took of a leg
        tail = (base, flat(ends[np.linalg.norm(ends - base, axis=1).argmax()] if len(ends) else found.at[tail[-1]]))
    else:
        back = float(found.points[:, 0].min())
        tail = (np.array([back, 0, hips[2]]), np.array([back - .01, 0, hips[2] - .1 * tall]))
        notes.append("no tail found: these two points are only behind the hips")
    lines, joints = ["b = f.quadruped("], dict(hips=[hips], chest=[chest], neck=[neck], head=[head], nose=[nose], tail=list(tail))
    lines[0] += ", ".join(f"{n}={said(joints[n][0])}" for n in ("hips", "chest", "neck", "head", "nose")) + f", tail={row(tail)},"
    for name, (left, right) in (("hind", hind), ("front", front)):
        joints[f"{name} left"], joints[f"{name} right"] = left, right
        apart = max(np.linalg.norm((p - q * (1, -1, 1))[[0, 2]]) for p, q in zip(left, right))
        same = apart < .03 * long
        lines.append(f"                {name}=" + (row(evened(left, right)) if same else f"({row(left)}, {row(right)})") + (")" if name == "front" else ","))
        if not same:
            notes.append(f"the {name} legs do not stand level ({apart * 100:.0f} cm): both are given, (left, right)")
    lines.append('f.part(SCAN, "scan", bone=[*b.bones, "tail"], soft=b.soft)')
    return lines, joints, notes


def other(found, trunk, legs, rest, head, tall, notes):
    """The joints of f.creature."""
    body = flat(found.at[trunk[0]])
    lines, joints = [f"c = f.creature({said(body)}, machine=False)      # machine=True for stiff parts that turn on each other"], dict(body=[body])
    up, on = "body", {trunk[0]: "body"}
    grown = [i for i, l in rest]
    if len(trunk) > 1:
        wanted = [("chest", next((i for i in trunk[1:] if i in grown), trunk[len(trunk) // 2])), ("neck", trunk[-2]), ("head", trunk[-1])]
        kept = []
        for n, i in wanted[::-1]:
            if i != trunk[0] and i not in [k for _, k in kept]:
                kept.append((n, i))
        for n, i in kept[::-1]:
            at = flat(found.at[i])
            top = found.skin([i])
            tip = None if n != "head" or not len(top) else np.array([at[0], 0, top[:, 2].max()])
            lines.append(f'c.bone("{n}", {said(at)}, "{up}"' + (f", tip={said(tip)})" if tip is not None else ")"))
            joints[n], up = [at] + ([tip] if tip is not None else []), n
            on[i] = n
    under = "body"
    for i in trunk:
        under = on.get(i, under)
        on[i] = under
    names = ["leg"] if len(legs) == 1 else ["front", "hind"] if len(legs) == 2 else ["front", "middle", "hind"] if len(legs) == 3 else [f"leg{k + 1}" for k in range(len(legs))]
    for name, ((i, l), (_, r)) in zip(names, legs):
        a, b = l.leg(), r.leg()
        if len(a) != len(b):
            notes.append(f"{name}: not the same joints on both sides, the left ones are given")
            b = [np.array(p) * (1, -1, 1) for p in a]
        points, foot = evened(a, b), ""
        soles = found.skin(l.bones[-2:])
        soles = soles[soles[:, 2] < soles[:, 2].min() + .03 * tall]
        toe, heel = soles[:, 0].max() - points[-1][0], points[-1][0] - soles[:, 0].min()
        foot = f", toe={toe:.2f}, heel={heel:.2f}" if toe + heel > .08 * tall else ", foot=False"
        lines.append(f'c.leg("{name}", [{", ".join(said(p) for p in points)}], "{"body" if on[i] == "head" else on[i]}"{foot})')
        joints[f"{name} left"], joints[f"{name} right"] = a, b
    both, alone = pairs([l for l in rest if len(l[1].bones) > 2], tall)
    for k, item in enumerate([*both, *[(l, None) for l in alone if len(l[1].bones) > 2]]):
        (i, l), mirror = item
        points = arm(l)
        if mirror:
            points = evened(points, arm(mirror[1])) if len(arm(mirror[1])) == len(points) else points
        name = "arm" if k == 0 else f"arm{k + 1}"
        lines.append(f'c.arm("{name}", [{", ".join(said(p) for p in points)}], "{on[i]}"' + ("" if mirror else ", pair=False") + ")")
        joints[f"{name} left"] = points
        if mirror:
            joints[f"{name} right"] = [p * (1, -1, 1) for p in points]
        else:
            notes.append(f"{name} is alone in the middle: a neck, a tail or a trunk rather than an arm? then c.tail or c.bone")
    lines.append('f.part(SCAN, "scan", bone=[n for n in f.rig.names if n != "root"], soft=.05)')
    return lines, joints, notes


def arm(limb):
    """Shoulder, elbow, wrist, and the end of what grows on it."""
    at = [np.array(p) for p in limb.at[-3:]]
    skin = limb.skin if len(limb.skin) else limb.at
    return [*at, skin[np.linalg.norm(skin - at[-2], axis=1).argmax()]]


def picture(found, joints, file, size=620):
    """Side, front and top of the model with the joints that are given, to see that they are inside it."""
    from PIL import Image, ImageDraw
    lo, hi = found.points.min(0), found.points.max(0)
    k = (size - 60) / (hi - lo).max()
    whole = Image.new("RGB", (size * 3, size), "white")
    d = ImageDraw.Draw(whole)
    colours = ["#d62728", "#1f77b4", "#2ca02c", "#9467bd", "#ff7f0e", "#17becf", "#8c564b", "#e377c2"]
    for n, (title, a, b, way) in enumerate((("side (from its right)", 0, 2, 1), ("front", 1, 2, 1), ("top", 0, 1, 1))):
        def put(p):
            p = np.atleast_2d(p)
            return np.c_[size * n + size / 2 + way * (p[:, a] - (lo[a] + hi[a]) / 2) * k, size / 2 + 10 - (p[:, b] - (lo[b] + hi[b]) / 2) * k]
        for x, y in put(found.points[::max(1, len(found.points) // 12000)]):
            whole.putpixel((int(x), int(y)), (185, 185, 185))
        for c, (name, points) in enumerate(joints.items()):
            spots = [tuple(q) for q in put(np.array(points))]
            tone = colours[c % len(colours)]
            if len(spots) > 1:
                d.line(spots, fill=tone, width=3)
            for x, y in spots:
                d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=tone, outline="black")
            d.text((spots[0][0] + 7, spots[0][1] - 12), name, fill="black")
        d.text((size * n + 10, 8), title, fill="black")
    whole.save(file)


def agreed(tries):
    """Which of several proposals to keep: a four-legged animal first, then the most legs, then the most usual joints, and among those that have them the one nearest
    to all the others. tries: [(lines, joints, notes)]."""
    def kind(t):
        return tuple((n, len(p)) for n, p in sorted(t[1].items()))
    kinds = [kind(t) for t in tries]

    def worth(i):
        legs = sum(n.endswith(("left", "right")) and not n.startswith("arm") for n in tries[i][1])
        return "f.quadruped" in tries[i][0][0], legs, kinds.count(kinds[i])
    best = max(range(len(tries)), key=worth)
    same = [i for i, k in enumerate(kinds) if k == kinds[best]]
    at = np.array([np.concatenate([np.array(tries[i][1][n]) for n, _ in kinds[best]]) for i in same])
    return same[int(np.linalg.norm(at - np.median(at, axis=0), axis=2).sum(1).argmin())], len(same)


def propose(home, blender, source, size, turn, picture_at, draws=4):
    """What `bones` prints for a model."""
    with tempfile.TemporaryDirectory() as folder:
        plain = Path(folder) / "model.glb"
        job = json.dumps(dict(source=str(source), size=size, turn=turn, out=str(plain)))
        run = subprocess.run([*blender, str(Path(__file__).with_name("plain.py")), "--", job], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if not plain.exists():
            raise SkeletonError(f"Blender could not read it\n{(run.stdout + run.stderr)[-1500:]}")
        skeletons = [read(p) for p in find(home, plain, folder, draws)]
    tries, wrong = [], None
    for f in skeletons:
        try:
            tries.append((f, suggest(f)))
        except SkeletonError as e:
            wrong = e
    if not tries:
        raise wrong
    kept, alike = agreed([t for _, t in tries])
    found, (lines, joints, notes) = tries[kept]
    if alike * 2 <= len(skeletons):
        notes = [f"only {alike} of the {len(skeletons)} skeletons drawn give these joints: look twice", *notes]
    lines = [line.replace("SCAN", f'f.scan("{Path(source).name}", {size:g}' + (f", turn={turn:g})" if turn else ")")) for line in lines]
    picture(found, joints, picture_at)
    return len(found.up), lines, notes
