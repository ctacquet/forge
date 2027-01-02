"""Binary DMX files ("binary" 9, "model" 22), the format s&box reads for a mesh with bones and for its animations. No Blender needed.

A model:     DmElement{skeleton, model} -> DmeModel{children, jointList, baseStates} -> DmeJoint{transform, children}, DmeDag{shape: DmeMesh}
An animation: DmElement{skeleton, animationList} -> DmeChannelsClip{channels} -> DmeChannel{toElement: DmeTransform, log}
Lengths are in inches, z up. Quaternions are x, y, z, w.
"""
import os
import struct

import numpy as np

ELEMENT, INT, FLOAT, BOOL, STRING, BINARY, TIME, COLOR, VEC2, VEC3, VEC4, QANGLE, QUAT = range(1, 14)
MANY = 32                       # a list of a type is that type + 32
PACK = {INT: "<i", FLOAT: "<f", BOOL: "<?", TIME: "<i", COLOR: "<4B", VEC2: "<2f", VEC3: "<3f", VEC4: "<4f", QUAT: "<4f"}
PLAIN = {FLOAT: "<f4", INT: "<i4", TIME: "<i4", VEC2: "<f4", VEC3: "<f4", VEC4: "<f4", QUAT: "<f4"}
ORIGIN, STRAIGHT = (0, 0, 0), (0, 0, 0, 1)


class Element:
    """name=(type, value) for each attribute, in the order given."""

    def __init__(self, kind, name="", **said):
        self.kind, self.name, self.said = kind, name, []
        self.put(**said)

    def put(self, **said):
        self.said += [(n, *v) for n, v in said.items()]
        return self


def quat(r):
    """x, y, z, w of a 3 x 3 rotation."""
    r = np.asarray(r, float)
    k = np.array([[r[0, 0] - r[1, 1] - r[2, 2], 0, 0, 0], [r[0, 1] + r[1, 0], r[1, 1] - r[0, 0] - r[2, 2], 0, 0],
                  [r[0, 2] + r[2, 0], r[1, 2] + r[2, 1], r[2, 2] - r[0, 0] - r[1, 1], 0],
                  [r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1], r[0, 0] + r[1, 1] + r[2, 2]]])
    q = np.linalg.eigh(k)[1][:, -1]                      # of the lower half: the matrix is symmetric
    return q if q[3] >= 0 else -q


def place(name, at, turn=STRAIGHT):
    return Element("DmeTransform", name, position=(VEC3, at), orientation=(QUAT, turn))


def axes():
    return Element("DmeAxisSystem", "axisSystem", upAxis=(INT, 3), forwardParity=(INT, 1), coordSys=(INT, 0))


def write(path, root):
    order, seen, left = [], {}, [root]
    while left:
        e = left.pop(0)
        if e is None or id(e) in seen:
            continue
        seen[id(e)] = len(order)
        order.append(e)
        for _, kind, v in e.said:
            left += [v] if kind == ELEMENT else list(v) if kind == ELEMENT + MANY else []
    words = {}
    for e in order:
        for w in (e.kind, e.name, *(n for n, *_ in e.said), *(v for _, kind, v in e.said if kind == STRING)):
            words.setdefault(w, len(words))

    def one(kind, v, listed=False):
        if kind == ELEMENT:
            return struct.pack("<i", -1 if v is None else seen[id(v)])
        if kind == STRING:
            return v.encode() + b"\0" if listed else struct.pack("<i", words[v])
        if kind == BINARY:
            return struct.pack("<i", len(v)) + v
        return struct.pack(PACK[kind], *(v if isinstance(v, (tuple, list, np.ndarray)) else (v,)))
    out = [b"<!-- dmx encoding binary 9 format model 22 -->\n\0", struct.pack("<ii", 0, len(words))]
    out += [w.encode() + b"\0" for w in words]
    out.append(struct.pack("<i", len(order)))
    out += [struct.pack("<ii", words[e.kind], words[e.name]) + os.urandom(16) for e in order]
    for e in order:
        out.append(struct.pack("<i", len(e.said)))
        for n, kind, v in e.said:
            out.append(struct.pack("<iB", words[n], kind))
            if kind <= MANY:
                out.append(one(kind, v))
                continue
            out.append(struct.pack("<i", len(v)))
            out.append(np.asarray(v, PLAIN[kind - MANY]).tobytes() if kind - MANY in PLAIN else b"".join(one(kind - MANY, x, True) for x in v))
    with open(path, "wb") as f:
        f.write(b"".join(out))


def family(bones, made):
    """Gives each made element its children. bones: [(name, index of the parent or -1, ...)]; returns those without a parent."""
    for i, e in enumerate(made):
        e.put(children=(ELEMENT + MANY, [made[j] for j, b in enumerate(bones) if b[1] == i]))
    return [e for e, b in zip(made, bones) if b[1] < 0]


def mesh(path, name, bones, points, normals, uv, corners, links, material, colours=None, paint=()):
    """bones: [(name, parent, its place and its turn in the parent, at rest)]. corners: for each corner of each triangle, its place in
    points, normals and uv, which are one line per corner kind. links: (bone numbers, weights), four of each per point, or None for
    what does not move (and no bones). corners may also be a list of (material, its corners).
    colours: (red, green, blue, alpha) of each corner kind, from 0 to 1.
    paint: [(name of a stream that a shader reads, its four values for each corner kind)]."""
    joints = [Element("DmeJoint", n, transform=(ELEMENT, place(n, at, turn))) for n, _, at, turn in bones]
    tops = family(bones, joints)
    n = len(points)
    data = Element("DmeVertexData", "bind")
    bent = ["blendweights$0", "blendindices$0"] if links else []
    data.put(**{"vertexFormat": (STRING + MANY, ["position$0", "normal$0", "texcoord$0", *bent]),
                "flipVCoordinates": (BOOL, True), "jointCount": (INT, links[0].shape[1] if links else 0),
                "position$0": (VEC3 + MANY, points), "position$0Indices": (INT + MANY, range(n)),
                "texcoord$0": (VEC2 + MANY, uv), "texcoord$0Indices": (INT + MANY, range(n)),
                "normal$0": (VEC3 + MANY, normals), "normal$0Indices": (INT + MANY, range(n))})
    if links:
        data.put(**{"blendweights$0": (FLOAT + MANY, links[1].ravel()), "blendindices$0": (INT + MANY, links[0].ravel() + 1)})      # 0 is the model itself
    if colours is not None:
        next(a for a in data.said if a[0] == "vertexFormat")[2].append("color$0")
        data.put(**{"color$0": (VEC4 + MANY, colours), "color$0Indices": (INT + MANY, range(n))})
    for what, values in paint:
        next(a for a in data.said if a[0] == "vertexFormat")[2].append(f"{what}$0")
        data.put(**{f"{what}$0": (VEC4 + MANY, values), f"{what}$0Indices": (INT + MANY, range(n))})
    sets = corners if isinstance(corners, list) else [(material, corners)]
    faces = [Element("DmeFaceSet", m, material=(ELEMENT, Element("DmeMaterial", m, mtlName=(STRING, m))), faces=(INT + MANY, np.c_[c, np.full(len(c), -1)].ravel()))
             for m, c in sets]
    shape = Element("DmeMesh", name, visible=(BOOL, True), bindState=(ELEMENT, data), currentState=(ELEMENT, data),
                    baseStates=(ELEMENT + MANY, [data]), faceSets=(ELEMENT + MANY, faces))
    dag = Element("DmeDag", name, shape=(ELEMENT, shape), transform=(ELEMENT, place(name, ORIGIN)))
    base = Element("DmeTransformList", "base", transforms=(ELEMENT + MANY, [place(n, at, turn) for n, _, at, turn in bones] + [place(name, ORIGIN)]))
    model = Element("DmeModel", name, children=(ELEMENT + MANY, tops + [dag]), baseStates=(ELEMENT + MANY, [base]), axisSystem=(ELEMENT, axes()),
                    transform=(ELEMENT, place(name, ORIGIN)))
    model.put(jointList=(ELEMENT + MANY, [model, *joints]))
    write(path, Element("DmElement", name, skeleton=(ELEMENT, model), model=(ELEMENT, model)))


def animation(path, name, bones, places, turns, rate):
    """places[frame][bone]: (x, y, z), turns[frame][bone]: a quaternion, both in the parent."""
    times = [round(f / rate * 10000) for f in range(len(places))]
    joints, channels = [], []
    for i, (n, *_) in enumerate(bones):
        t = place(n, places[0][i], turns[0][i])
        joints.append(Element("DmeJoint", n, transform=(ELEMENT, t)))
        for what, word, kind, values, zero in (("position", "Vector3", VEC3, places[:, i], ORIGIN), ("orientation", "Quaternion", QUAT, turns[:, i], STRAIGHT)):
            layer = Element(f"Dme{word}LogLayer", f"{word.lower()} log", times=(TIME + MANY, times), curvetypes=(INT + MANY, []),
                            values=(kind + MANY, values), compressed=(BINARY, b""))
            log = Element(f"Dme{word}Log", f"{word.lower()} log", layers=(ELEMENT + MANY, [layer]), curveinfo=(ELEMENT, None),
                          usedefaultvalue=(BOOL, False), defaultvalue=(kind, zero))
            channels.append(Element("DmeChannel", f"{n}_{what[0]}", fromElement=(ELEMENT, None), fromAttribute=(STRING, "value" + what.capitalize()),
                                    fromIndex=(INT, 0), toElement=(ELEMENT, t), toAttribute=(STRING, what), toIndex=(INT, 0), mode=(INT, 1), log=(ELEMENT, log)))
    tops = family(bones, joints)
    model = Element("DmeModel", name, transform=(ELEMENT, place("", ORIGIN)), shape=(ELEMENT, None), visible=(BOOL, True),
                    children=(ELEMENT + MANY, tops), baseStates=(ELEMENT + MANY, []), axisSystem=(ELEMENT, axes()))
    model.put(jointList=(ELEMENT + MANY, [model, *joints]))
    frame = Element("DmeTimeFrame", "", start=(TIME, 0), duration=(TIME, times[-1]), offset=(TIME, 0), scale=(FLOAT, 1.0))
    clip = Element("DmeChannelsClip", name, timeFrame=(ELEMENT, frame), color=(COLOR, (0, 0, 0, 0)), text=(STRING, ""), mute=(BOOL, False),
                   trackGroups=(ELEMENT + MANY, []), channels=(ELEMENT + MANY, channels), frameRate=(FLOAT, rate))
    clips = Element("DmeAnimationList", name, animations=(ELEMENT + MANY, [clip]))
    write(path, Element("DmElement", "root", skeleton=(ELEMENT, model), animationList=(ELEMENT, clips)))
