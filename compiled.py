"""Reads the skeleton of a model of s&box that ships only compiled (.vmdl_c): the arms of the first person are one. Plain Python, no Blender.

A compiled file is a list of blocks; the one called DATA is a KeyValues3 tree in its second binary form, most often packed with LZ4."""
import struct
from pathlib import Path

import numpy as np


class CompiledError(Exception):
    pass


def blocks(raw):
    """{name: bytes} of a compiled file; the first one of each name."""
    start, count = struct.unpack_from("<II", raw, 8)
    out = {}
    for i in range(count):
        p = 8 + start + 12 * i
        at, size = struct.unpack_from("<II", raw, p + 4)
        out.setdefault(raw[p:p + 4].decode("ascii", "replace"), raw[p + 4 + at:p + 4 + at + size])
    return out


def unpacked(raw, size):
    """One block of LZ4."""
    out, i = bytearray(), 0

    def more(n):
        nonlocal i
        if n == 15:
            while True:
                n += raw[i]
                i += 1
                if raw[i - 1] != 255:
                    break
        return n
    while i < len(raw) and len(out) < size:
        token = raw[i]
        i += 1
        n = more(token >> 4)
        out += raw[i:i + n]
        i += n
        if i >= len(raw):
            break
        back = raw[i] | raw[i + 1] << 8
        i += 2
        n = more(token & 15) + 4
        if not 0 < back <= len(out):
            raise CompiledError("its packed part is damaged")
        if back >= n:
            out += out[-back:len(out) - back + n]
        else:                                            # it repeats what it is writing
            some = bytes(out[-back:])
            out += (some * (n // back + 1))[:n]
    return bytes(out)


HEAD = "<iHHiiiiHHiiii"


def tree(raw):
    """What a KeyValues3 block says, as dictionaries and lists."""
    if raw[:4] != b"\x023VK":
        raise CompiledError(f"its data is of a form this version does not know ({raw[:4].hex()})")
    packed, _, _, small, ints, wide, last, _, _, size, held, blobs, _ = struct.unpack_from(HEAD, raw, 20)
    body = raw[20 + struct.calcsize(HEAD):]
    if packed not in (0, 1):
        raise CompiledError(f"its data is packed in a way this version does not know ({packed})")
    body = unpacked(body[:held], size) if packed else body[:size]
    at = {"b": 0, "i": (small + 3) & ~3}
    end = at["i"] + ints * 4
    at["d"] = (end + 7) & ~7 if wide else end
    end = at["d"] + wide * 8

    def take(kind, form, step):
        value = struct.unpack_from("<" + form, body, at[kind])[0]
        at[kind] += step
        return value
    whole, words, start = lambda: take("i", "i", 4), [], end
    for _ in range(whole()):
        stop = body.index(b"\0", end)
        words.append(body[end:stop].decode("utf-8", "replace"))
        end = stop + 1
    kinds, k = body[end:start + last], 0

    def kind():
        nonlocal k
        one = kinds[k]
        k += 2 if one & 0x80 else 1                      # a flag of its own follows
        return one & 0x7f

    def value(t):
        if t in FIXED:
            return FIXED[t]
        if t == 2:
            return bool(take("b", "B", 1))
        if t in (3, 4, 5):
            return take("d", " qQd"[t - 2], 8)
        if t == 6:
            n = whole()
            return "" if n < 0 else words[n]
        if t == 8:
            return [value(kind()) for _ in range(whole())]
        if t == 9:
            made = {}
            for _ in range(whole()):
                name = words[whole()]
                made[name] = value(kind())
            return made
        if t in (10, 24):                                # all of one kind
            n = whole() if t == 10 else take("b", "B", 1)
            one = kind()
            return [value(one) for _ in range(n)]
        if t in (11, 12):
            return take("i", "iI"[t - 11], 4)
        if t == 19:
            return take("i", "f", 4)
        raise CompiledError(f"its data holds a kind of value this version does not know ({t})" if not blobs else "its data holds raw bytes, which this version does not read")
    return value(kind())


FIXED = {1: None, 13: True, 14: False, 15: 0, 16: 1, 17: 0.0, 18: 1.0}


def matrix(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def skeleton(path):
    """dict(names, up, at, rest) of a .vmdl_c: the parent of each bone (-1: none), and its place in inches and its turn in the model."""
    try:
        said = tree(blocks(Path(path).read_bytes())["DATA"])["m_modelSkeleton"]
        names, up = said["m_boneName"], [int(p) for p in said["m_nParent"]]
        at, rest = [], []
        for p, place, turn in zip(up, said["m_bonePosParent"], said["m_boneRotParent"]):
            place, turn = np.array(place, float), matrix(turn)
            at.append(at[p] + rest[p] @ place if p >= 0 else place)
            rest.append(rest[p] @ turn if p >= 0 else turn)
    except CompiledError as e:
        raise CompiledError(f"{path}: {e}. s&box may have changed since this version of Forge sbox") from None
    except (KeyError, IndexError, ValueError, TypeError, struct.error) as e:
        raise CompiledError(f"{path}: no skeleton could be read in it ({type(e).__name__}: {e}). s&box may have changed since this version of Forge sbox") from None
    return dict(names=list(names), up=up, at=np.array(at), rest=np.array(rest))
