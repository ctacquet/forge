"""The pictures of each clip, every point where its bones put it. Runs in Blender."""
import math

import bpy
import numpy as np
from mathutils import Vector

import pack
import sheet

SHOTS = 15                      # pictures per second of film, and never more than MOST per clip
MOST = 40
WAY = (1, -1.25, .6)


def film(ob, kit, links, views, full):
    """clip_<name>_<number>.png for each clip. The camera takes in the whole movement and does not follow it."""
    rest, rig = pack.points(ob), kit.rig
    for c in rig.clips.values():
        n = max(6, min(MOST, round(c.seconds * SHOTS))) if full else 6
        times = [i / n if c.loop else i / (n - 1) for i in range(n)]        # a loop: its end is its start, once is enough
        made = [rig.posed(rest, links, c, t) for t in times]
        body = kit.wearer and [rig.posed(kit.wearer.points, (kit.wearer.index, kit.wearer.weight), c, t) for t in times]
        lo, hi = np.min([m.min(0) for m in body or made], 0), np.max([m.max(0) for m in body or made], 0)
        pack.place(ob, made[0])
        cam, eye, _, _, _, ground = sheet.studio(ob, kit, 12 if full else 6, (lo, hi))
        sc = bpy.context.scene
        sc.render.resolution_x = sc.render.resolution_y = 320
        sc.render.use_persistent_data = False
        way = Vector(WAY).normalized()
        eye.location = Vector((lo + hi) / 2) + way * float(np.linalg.norm(hi - lo)) / math.tan(cam.angle / 2) * .5
        eye.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()
        for i, m in enumerate(made):
            pack.place(ob, m)
            if kit.fringe:
                shown, cards = kit.fringe
                pack.place(shown, rig.posed(cards["points"], cards["links"], c, times[i]))
            if body:
                pack.place(kit.wearer.shown, body[i])
            sc.render.filepath = str(views / f"clip_{c.name}_{i:03}.png")
            bpy.ops.render.render(write_still=True)
        for o in (eye, ground, *(x for x in sc.objects if x.type == "LIGHT")):
            bpy.data.objects.remove(o)
    pack.place(ob, rest)
    if kit.fringe:
        pack.place(kit.fringe[0], kit.fringe[1]["points"])
    if kit.wearer:
        pack.place(kit.wearer.shown, kit.wearer.points)
