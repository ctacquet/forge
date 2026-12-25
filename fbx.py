"""What Forge needs of a binary FBX file: its bones at rest, its skinned meshes and their weights, exactly as the file says them. No Blender needed.

Blender turns the bones its own way when it imports; clothes that must fit somebody else's skeleton cannot afford that.
"""
import math
import struct
import zlib
from pathlib import Path

import numpy as np

ARRAYS = {"f": "<f4", "d": "<f8", "l": "<i8", "i": "<i4", "b": "<i1", "c": "<i1"}
PLAIN = {"Y": "<h", "C": "<?", "I": "<i", "F": "<f", "D": "<d", "L": "<q"}


class FbxError(Exception):
    pass


class Node:
    def __init__(self, name, values, children):
        self.name, self.values, self.children = name, values, children

    def all(self, name):
        return [c for c in self.children if c.name == name]

    def one(self, name):
        return next((c for c in self.children if c.name == name), None)

    def value(self, name):
        found = self.one(name)
        return found.values[0] if found and found.values else None


def parse(path):
    """(the top nodes under one, the version)."""
    b = Path(path).read_bytes()
    if b[:20] != b"Kaydara FBX Binary  ":
        raise FbxError(f"{path}: not a binary FBX")
    version = struct.unpack_from("<I", b, 23)[0]
    head = "<QQQB" if version >= 7500 else "<IIIB"
    size = struct.calcsize(head)

    def value(at):
        kind = chr(b[at])
        at += 1
        if kind in PLAIN:
            return struct.unpack_from(PLAIN[kind], b, at)[0], at + struct.calcsize(PLAIN[kind])
        if kind in "SR":
            n = struct.unpack_from("<I", b, at)[0]
            raw = b[at + 4:at + 4 + n]
            return raw.decode("utf-8", "replace") if kind == "S" else raw, at + 4 + n
        if kind in ARRAYS:
            count, packed, n = struct.unpack_from("<III", b, at)
            raw = b[at + 12:at + 12 + n]
            return np.frombuffer(zlib.decompress(raw) if packed else raw, ARRAYS[kind], count), at + 12 + n
        raise FbxError(f"{path}: unknown value {kind!r}")

    def nodes(at, end):
        out = []
        while at < end - size + 1:
            stop, count, _, n = struct.unpack_from(head, b, at)
            if not stop:
                break
            name = b[at + size:at + size + n].decode()
            at += size + n
            values = []
            for _ in range(count):
                v, at = value(at)
                values.append(v)
            out.append(Node(name, values, nodes(at, stop) if at < stop else []))
            at = stop
        return out
    return Node("", [], nodes(27, len(b))), version


def turned(degrees, order=0):
    """3 x 3 of Euler angles, in the order of FBX: 0 is x first, then y, then z."""
    r = np.eye(3)
    for axis in ("xyz", "xzy", "yzx", "yxz", "zxy", "zyx")[order]:
        i = "xyz".index(axis)
        c, s = math.cos(math.radians(degrees[i])), math.sin(math.radians(degrees[i]))
        m = np.eye(3)
        j, k = (i + 1) % 3, (i + 2) % 3
        m[j, j], m[j, k], m[k, j], m[k, k] = c, -s, s, c
        r = m @ r
    return r


def local(model):
    """4 x 4 of a model in its parent (pivots left out: skeletons do not use them)."""
    said = {p.values[0]: p.values[4:] for p in (model.one("Properties70") or Node("", [], [])).children}
    get = lambda n, d: np.array(said.get(n, d)[:3], float)
    order = int(said.get("RotationOrder", [0])[0])
    m = np.eye(4)
    m[:3, :3] = turned(get("PreRotation", (0, 0, 0))) @ turned(get("Lcl Rotation", (0, 0, 0)), order) @ turned(get("PostRotation", (0, 0, 0))).T * get("Lcl Scaling", (1, 1, 1))
    m[:3, 3] = get("Lcl Translation", (0, 0, 0))
    return m


def square(raw):
    return np.array(raw, float).reshape(4, 4).T              # FBX writes them by columns


def read(path):
    """dict(names, up, at, rest, meshes): the bones, parents first, their places in metres and their 3 x 3 turns at rest, and
    {mesh: dict(points, faces, index, weight)}, all of it x forward, y left, z up."""
    top, _ = parse(path)
    settings = {p.values[0]: p.values[4] for p in (top.one("GlobalSettings").one("Properties70")).children if len(p.values) > 4}
    unit = float(settings.get("UnitScaleFactor", 1)) / 100
    if settings.get("UpAxis", 1) == 2:                       # z up, looking along -y
        way = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]])
    else:                                                    # y up, looking along z
        way = np.array([[0, 0, 1], [1, 0, 0], [0, 1.0, 0]])
    things = {n.values[0]: n for n in top.one("Objects").children if n.values}
    above, below = {}, {}
    for c in top.one("Connections").children:
        if c.values[0] == "OO":
            above.setdefault(c.values[1], []).append(c.values[2])
            below.setdefault(c.values[2], []).append(c.values[1])
    models = {i: n for i, n in things.items() if n.name == "Model"}
    owner = {i: next((p for p in above.get(i, ()) if p in models), None) for i in models}
    named = lambda n: n.values[1].split("\0")[0].split("::")[-1]
    held = {}                                                # what the skins say of the bones at rest is the truth
    for i, n in things.items():
        if n.name == "Pose" and n.values[2] == "BindPose":
            held.update({p.value("Node"): square(p.value("Matrix")) for p in n.all("PoseNode")})
    skins = {}
    for i, n in things.items():
        if n.name == "Deformer" and n.values[2] == "Cluster" and n.one("TransformLink"):
            bone = next((m for m in below.get(i, ()) if m in models), None)
            if bone:
                held[bone] = square(n.value("TransformLink"))
                skins.setdefault(above[i][0], []).append((bone, n))
    whole = {}

    def place(i):
        if i not in whole:
            up = owner[i]
            whole[i] = held[i] if i in held else (place(up) if up else np.eye(4)) @ local(models[i])
        return whole[i]
    order = []

    def down(i):
        if models[i].values[2] in ("LimbNode", "Root", "Limb"):
            order.append(i)
        for c in below.get(i, ()):
            if c in models:
                down(c)
    for i in models:
        if owner[i] is None:
            down(i)
    if not order:
        raise FbxError(f"{path}: no bone in it")
    number = {b: k for k, b in enumerate(order)}

    def bone_above(i):
        i = owner[i]
        while i is not None and i not in number:
            i = owner[i]
        return -1 if i is None else number[i]
    rest = []
    for i in order:
        u, _, v = np.linalg.svd(place(i)[:3, :3])
        rest.append(way @ u @ v)
    out = dict(names=[named(models[i]) for i in order], up=[bone_above(i) for i in order], at=np.array([way @ place(i)[:3, 3] for i in order]) * unit, rest=np.array(rest), meshes={})
    for i, n in things.items():
        if n.name != "Geometry" or n.one("Vertices") is None:
            continue
        mine = next((m for m in above.get(i, ()) if m in models), None)
        skin = next((d for d in below.get(i, ()) if d in skins), None)
        if mine is None or skin is None:
            continue
        p = np.array(n.value("Vertices"), float).reshape(-1, 3)
        m = place(mine)
        p = (p @ m[:3, :3].T + m[:3, 3]) @ way.T * unit
        faces, face = [], []
        for v in n.value("PolygonVertexIndex").tolist():
            face.append(v if v >= 0 else ~v)
            if v < 0:
                faces += [(face[0], face[k], face[k + 1]) for k in range(1, len(face) - 1)]
                face = []
        w = np.zeros((len(p), len(order)))
        for bone, c in skins[skin]:
            if c.one("Indexes"):
                w[c.value("Indexes"), number[bone]] += c.value("Weights")
        four = np.argsort(-w, axis=1, kind="stable")[:, :4]
        pull = np.take_along_axis(w, four, 1)
        pull /= np.maximum(pull.sum(1, keepdims=True), 1e-9)
        out["meshes"][named(models[mine])] = dict(points=p, faces=np.array(faces), index=four, weight=pull)
    return out
