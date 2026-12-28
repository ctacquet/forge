"""The pictures of each clip, every point where its bones put it. Runs in Blender."""
import math

import bpy
import numpy as np
from mathutils import Vector

import held
import pack
import sheet
from kit import link

SHOTS = 15                      # pictures per second of film, and never more than MOST per clip
MOST = 40
WAY = (1, -1.25, .6)


def film(ob, kit, links, views, full):
    """clip_<name>_<number>.png for each clip; the clips it drew. The camera takes in the whole movement and does not follow it."""
    rest, rig = pack.points(ob), kit.rig
    # the same gait to the sides and backwards: six pictures of it are enough, and none of a shape being worked on
    aside = {c.name for c in rig.clips.values() if c.name.endswith(("_back", "_left", "_right")) and c.name.rpartition("_")[0] in rig.clips}
    # only beside their gait: the door of a recipe may well be called open_front_left
    between = {c.name for c in rig.clips.values() if c.name.endswith(("_front_left", "_front_right", "_back_left", "_back_right")) and c.name.rsplit("_", 2)[0] in rig.clips}
    seen = [c for c in rig.clips.values() if c.name not in between and (full or c.name not in aside)]
    for c in seen:
        n = max(6, min(MOST, round(c.seconds * SHOTS))) if full and c.name not in aside else 6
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
    return seen


WIDE, HIGH = 480, 270           # the picture of a player: what a hand holds is judged there


def in_hands(ob, kit, links, views, full):
    """What a hand holds, as its player sees it: clip_<name>_<number>.png; and hand_0 to 5.png: still, aimed or striking, from both sides, and in the hand of a body."""
    hand, view, rest = kit.hand, kit.hand.view, pack.points(ob)
    links = hand.links(*links)
    cam, eye, shine, _, _, ground = sheet.studio(ob, kit, 12 if full else 4)
    sc = bpy.context.scene
    ground.location.z = -1.65                            # the eye of a player is that high
    cam.clip_start = .005
    skin, cloth = sheet.flat_material("skin", (.46, .30, .23)), sheet.flat_material("sleeve", (.13, .15, .17))
    drawn = {}

    def body(bones, starts):
        for title, some, m in (("arms", starts[0], skin), ("sleeves", starts[1], cloth)):
            points, faces = hand.flesh(bones, some, rim=title == "sleeves")
            was = drawn.get(title)
            if was and len(was.data.polygons) == len(faces):          # only moved: what the renderer keeps of the maps stays good
                pack.place(was, points)
                continue
            if was:
                bpy.data.objects.remove(was)
                del drawn[title]
            if len(faces):
                me = bpy.data.meshes.new(title)
                me.from_pydata(points.tolist(), [], faces.tolist())
                me.polygons.foreach_set("use_smooth", [True] * len(faces))
                me.materials.append(m)
                drawn[title] = link(me, title)

    def moment(clip, t):
        pack.place(ob, view.posed(rest, links, clip, t))
        places, turns = hand.bones(clip.pose(t))
        body(dict(zip(view.names, zip(places, turns))), (("hand_", "finger_", "arm_lower"), ("arm_upper", "arm_elbow")))

    def shoot(name, at, way, field, wide=WIDE if full else 320, high=HIGH if full else 180):
        cam.angle, eye.location = math.radians(field), at
        eye.rotation_euler = Vector(way).to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_x, sc.render.resolution_y, sc.render.filepath = wide, high, str(views / name)
        bpy.ops.render.render(write_still=True)
    shine((.75, -.45, -.75))
    for c in view.clips.values():
        n = max(6, min(MOST, round(c.seconds * SHOTS))) if full else 6 if c.name in ("reload", "use") else 4
        if c.name in ("idle", "aim", "holster"):         # hardly anything moves in them
            n = min(n, 8 if full else 2)
        for i in range(n):
            moment(c, i / n if c.loop else i / (n - 1))
            shoot(f"clip_{c.name}_{i:03}.png", (0, 0, 0), (1, 0, 0), held.FIELD)
    big = dict(wide=WIDE * 2, high=HIGH * 2) if full else dict(wide=640, high=360)
    moment(view.clips["idle"], 0)
    shoot("hand_0.png", (0, 0, 0), (1, 0, 0), held.FIELD, **big)
    near = Vector(hand.base[0] + hand.base[1] @ np.array((.02, 0, -.03 if hand.said["right"] == "gun" else 0)))
    for i, way in ((2, (.15, 1, -.12)), (3, (.15, -1, -.12))):
        shine((way[0] + .5, way[1], -.8))
        shoot(f"hand_{i}.png", near - Vector(way).normalized() * .42, way, 48, **big)
    shine((.75, -.45, -.75))
    done = next((n for n in ("aim", "swing", "use", "sprint") if n in view.clips))
    moment(view.clips[done], {"swing": hand.lasts.get("hit", 0) / view.clips["swing"].seconds if done == "swing" else 0, "use": .52}.get(done, 0))
    shoot("hand_1.png", (0, 0, 0), (1, 0, 0), held.FIELD, **big)
    stands = hand.stance()
    if stands:
        at, turn = stands["hold_R"]
        pack.place(ob, at + (rest - hand.grip) @ turn.T)
        body(stands, (("hand", "finger", "head", "neck", "ankle", "ball"), ("arm_", "clavicle", "spine", "pelvis", "leg_")))
        ground.location.z = 0
        for i, way, far, middle in ((4, (-1, .55, -.1), 1.7, (.18, 0, 1.25)), (5, (-.1, 1, -.08), 1.7, (.18, 0, 1.25))):
            shine((way[0], way[1] + .6, -.8))
            shoot(f"hand_{i}.png", Vector(middle) - Vector(way).normalized() * far, way, 50, **big)
    for o in (eye, ground, *drawn.values(), *(x for x in sc.objects if x.type == "LIGHT")):
        bpy.data.objects.remove(o)
    pack.place(ob, rest)
    return list(view.clips.values())
