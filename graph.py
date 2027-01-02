"""The text files of AnimGraph 2 (AG2) and the prefab that plays them: .skel (the bones), .anim (a clip), .ag (which clip plays when). No Blender needed.

Same shape as the files s&box ships (addons/sandbox/Assets/weapons, December 2026).
"""
import json
import math
import re
import uuid

import fall

KV3 = "<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:generic:version{7412167c-06e9-4698-aff2-e63eb59037e7} -->\n"
NONE = {"Identifier": None, "Output": None}
INCH = 39.37
SPACE = uuid.UUID("8a8f8c9e-5f0b-4a53-9d57-2f6c1b0e7a11")


def skeleton(source, masks=None, names=()):
    """masks: {name: the bones it holds}, for what plays over a part of the body only; names: all the bones."""
    said = "".join(f'\t\t{{\n\t\t\tm_ID = "{m}"\n\t\t\tm_primaryWeightList = \n\t\t\t{{\n\t\t\t\tm_boneIDs = [ {", ".join(chr(34) + n + chr(34) for n in names)} ]\n'
                   f'\t\t\t\tm_weights = [ {", ".join("1" if n in own else "0" for n in names)} ]\n\t\t\t\tm_defaultFloatChannelWeight = 1\n\t\t\t}}\n\t\t}},\n' for m, own in (masks or {}).items())
    return KV3 + f'{{\n\t_class = "CSkeletonDocument"\n\tm_sourceFilename = "{source}"\n\tm_flGlobalScale = 1.0\n' + (f"\tm_boneMaskSetDefinitions = \n\t[\n{said}\t]\n" if said else "") + "}\n"


def animation(source, skel):
    return KV3 + (f'{{\n\t_class = "CClipDocument"\n\tm_sourceFilename = "{source}"\n\tm_animationSkeletonName = "{skel}"\n\tm_nTake = 0\n'
                  '\tm_nStartFrame = -1\n\tm_nEndFrame = -1\n\tm_flImportScale = 1\n\tm_additiveType = "None"\n}\n')


class Graph:
    """The same recipe gives the same identifiers: a file only changes when what it says does."""

    def __init__(self, model, skel):
        self.model, self.skel, self.count, self.parameters = model, skel, 0, []

    def id(self):
        self.count += 1
        return str(uuid.uuid5(SPACE, f"{self.model} {self.count}"))

    def node(self, kind, x=0, y=0, **said):
        return {"_class": kind, **said, "Identifier": self.id(), "Position": f"{x},{y}", "HandleOffsets": {}}

    @staticmethod
    def out(node, name="Result"):
        return {"Identifier": node["Identifier"], "Output": name}

    def boolean(self, name, kind="Bool", number=0, yes=False, word="", least=0, most=1):
        self.parameters.append({
            "Identifier": self.id(), "Type": kind, "Name": name, "Group": "", "RuntimeDefaultFloat": number, "RuntimeDefaultBool": yes, "RuntimeDefaultID": word,
            "RuntimeDefaultVector": "0,0,0", "DefaultFloat": number, "Min": least, "Max": most, "DefaultBool": yes, "DefaultID": word, "EnumTypeName": "",
            "ExpectedValues": [], "ResolvedOptions": [], "DefaultVector": "0,0,0", "PreviewStartTargetIsSet": False, "PreviewStartTargetIsBone": False,
            "PreviewStartBone": ""})
        return self.parameters[-1]

    def plays(self, clip, loop=False, fast=1):
        return self.node("AnimationClipNode", Loop=loop, SampleRootMotion=False, GraphEvents=[], PlayInReverse=NONE, ResetTime=NONE,
                         DefaultVariationData={"AnimationName": clip, "SpeedMultiplier": fast, "StartSyncEventOffset": 0}, Overrides=[])

    def holds(self, clip, at):
        """One picture of a clip: 0 its start, 1 its end."""
        return self.node("AnimationPoseNode", Time=NONE, RemapRangeStart=0, RemapRangeEnd=1, FixedTime=at, UseFramesAsInput=False,
                         DefaultVariationData={"AnimationName": clip, "TimeOverride": -1}, Overrides=[])

    def result(self, *nodes):
        """A graph whose pose is that of its last node."""
        return {"Version": 1, "nodes": [*nodes, self.node("PoseResultNode", 340, 0, Pose=self.out(nodes[-1]))]}

    def state(self, name, pose, x, y, mask=None):
        """pose: a node, or several, and then the last one gives the pose; None: nothing, in a layer. mask: the bones it moves, in a layer."""
        only = [self.node("BoneMaskNode", BoneName=mask, DefaultWeight=1, DefaultVariationData={"MaskOverride": ""}, Overrides=[])] if mask else []
        layer = self.node("StateLayerDataNode", 400, 0, LayerWeight=NONE, RootMotionWeight=NONE, BoneMask=self.out(only[0], "Mask") if only else NONE)
        if pose is None:
            return {"Name": name, "IsExitState": False, "Type": "Off", "Events": [], "TimedEvents": [], "UseActualElapsedTimeInStateForTimedEvents": False, "TransitionOrder": [],
                    "Position": f"{x},{y}", "Graph": {"Version": 1, "nodes": [self.node("PoseResultNode", Pose=NONE)]}, "LayerGraph": {"Version": 1, "nodes": [layer], "Kind": "LayerData"}}
        return {"Name": name, "IsExitState": False, "Type": "BlendTree", "Events": [], "TimedEvents": [], "UseActualElapsedTimeInStateForTimedEvents": False,
                "TransitionOrder": [], "Position": f"{x},{y}", "Graph": self.result(*(pose if isinstance(pose, list) else [pose])), "LayerGraph": {"Version": 1, "nodes": [layer, *only], "Kind": "LayerData"}}

    def leads(self, kind, name, x=340, y=0, condition=NONE, seconds=.2, **more):
        return self.node(kind, x, y, **more, Condition=condition, DurationOverride=NONE, TimeOffsetOverride=NONE, StartBoneMask=NONE, TargetSyncID=NONE,
                         TransitionName=name, Duration=seconds, TimeMatch="None", TimeOffset=0, BlendWeightEasing="Linear", RootMotionBlend="Blend",
                         ClampDurationToSource=False, CanBeForced=kind == "TransitionNode", BoneMaskBlendInTimePercentage=.33)

    def when(self, was, then, parameter, value=True, seconds=.15, pace=None):
        """Goes from a state to another when a yes-or-no parameter has that value. pace: (a number, "LessThan" or "GreaterThan", what), asked too; parameter None: it alone."""
        nodes, asked = [], []
        if parameter:
            nodes.append(self.node("BoolParameterNode", ParameterIdentifier=parameter["Identifier"], ParameterName=parameter["Name"]))
            asked.append(self.out(nodes[-1], "Value"))
            if not value:
                nodes.append(self.node("NotNode", 170, 0, Value=asked[0]))
                asked = [self.out(nodes[-1])]
        if pace:
            number, than, what = pace
            nodes += [self.number(number, 140), self.node("FloatComparisonNode", 0, 140, Value=NONE, Comparand=NONE, Comparison=than, ComparisonValue=what, Epsilon=0)]
            nodes[-1]["Value"] = self.out(nodes[-2], "Value")
            asked.append(self.out(nodes[-1]))
        if len(asked) > 1:
            nodes.append(self.node("AndNode", 170, 70, Conditions=[{"Input": a} for a in asked]))
            asked = [self.out(nodes[-1])]
        condition = asked[0]
        return {"From": was, "To": then, "Graph": {"Version": 1, "nodes": [*nodes, self.leads("TransitionNode", f"{was} to {then}", condition=condition, seconds=seconds)]}}

    def mixes(self, parameter, rest, other, loop=False):
        """One clip at 0 of a number, the other at 1, and between them on the way."""
        asked = self.node("FloatParameterNode", -340, 0, ParameterIdentifier=parameter["Identifier"], ParameterName=parameter["Name"])
        return [asked, self.node("Blend1DNode", Parameter=self.out(asked, "Value"), Loop=loop,
                                 Points=[{"Name": name, "Value": value, "Graph": self.result(self.plays(clip, loop))} for name, clip, value in (("Rest", rest, 0), ("Other", other, 1))])]

    def ends(self, was, then, seconds=.2, last=False):
        """Goes from a state to another when its clip is over, or `seconds` before. last: only at its very end, which leaves another way out the time to be asked."""
        asked = self.node("StateCompletedConditionNode", AtClipEnd=last)
        return {"From": was, "To": then, "Graph": {"Version": 1, "nodes": [asked, self.leads("TransitionNode", f"{was} to {then}", condition=self.out(asked), seconds=seconds)]}}

    def blends(self, parameter, points):
        """Between clips that loop, by a number: points are (name, clip, its value, how fast it plays)."""
        asked = self.node("FloatParameterNode", -340, 0, ParameterIdentifier=parameter["Identifier"], ParameterName=parameter["Name"])
        return [asked, self.node("Blend1DNode", Parameter=self.out(asked, "Value"), Loop=True,
                                 Points=[{"Name": name, "Value": value, "Graph": self.result(self.plays(clip, True, fast))} for name, clip, value, fast in points])]

    def number(self, parameter, y=0):
        return self.node("FloatParameterNode", -340, y, ParameterIdentifier=parameter["Identifier"], ParameterName=parameter["Name"])

    def roams(self, ahead, right, points):
        """As `blends`, by two numbers: points are (name, clip, (speed ahead, speed to the right), how fast it plays)."""
        x, y = self.number(ahead), self.number(right, 80)
        return [x, y, self.node("Blend2DNode", X=self.out(x, "Value"), Y=self.out(y, "Value"), Loop=True,
                                Points=[{"Name": name, "Position": f"{a:.1f},{b:.1f}", "Graph": self.result(self.plays(clip, True, fast)), "Input": NONE} for name, clip, (a, b), fast in points])]

    def looks(self, pose, bones, yaw, pitch, weight):
        """The head turned where the player looks; bones: the head first, all the way, then what helps it, a part of the way."""
        said = [self.number(p, 300 + 80 * i) for i, p in enumerate((yaw, pitch, weight))]
        return [*said, self.node("LookAtNode", 170, 0, Input=self.out(pose), Yaw=self.out(said[0], "Value"), Pitch=self.out(said[1], "Value"), Weight=self.out(said[2], "Value"),
                                 ReferenceBone=bones[0], ReferenceAngles="0,0,0", Bones=[{"Bone": b, "Weight": w} for b, w in zip(bones, (1, .35) if len(bones) > 1 else (1,))], YawLimit=80, PitchLimit=45)]

    def machine(self, states, ways):
        """Starts in the first state."""
        names = [s["Name"] for s in states]
        everywhere = [self.leads("GlobalTransitionNode", "Transition", 400, 250 * i, StateName=n) for i, n in enumerate(names)]
        entry = self.node("EntryStateOverrideConditionsNode", 400, 0, States=names, Conditions=[NONE] * len(names))
        return self.node("StateMachineNode", States=states, Conduits=ways, GlobalGraph={"Version": 1, "nodes": everywhere, "Kind": "GlobalTransitions"},
                         EntryGraph={"Version": 1, "nodes": [entry], "Kind": "EntryOverrides"}, DefaultState=names[0], DefaultStateIndex=0, Title="States")

    def text(self, *last):
        return json.dumps({**self.result(*last), "Model": self.model, "Skeleton": self.skel, "parameters": self.parameters, "virtualParameters": []}, indent=2) + "\n"


HUMAN = "models/citizen_human/animgraphs/human.ag"
# what the graph of the human listens to (December 2026): a graph round it must have the same names, or the player stops walking
CONTROLS = {
    "Float": """move_x move_y move_z aim_body_pitch aim_body_yaw aim_head_yaw aim_head_pitch wish_x wish_y wish_z wish_groundspeed duck holdtype_pose holdtype_attack
        holdtype_pose_hand holdtype_handedness aim_body_weight=1 aim_head_weight=1 speed_reload=1 move_rotationspeed variation_seed static_pose sit_offset_height
        pelvis_offset_height scale_heel scale_height=1 speed_scale=1 skid_x skid_y ik.foot_left.additive_height_offset ik.foot_right.additive_height_offset voice thrill""",
    "Bool": """b_grounded=1 b_attack b_reload b_deploy b_reload_cancel b_weapon_lower b_long_idle b_reloading b_reloading_insert b_swim b_climb b_noclip b_jump
        b_avatar_skip_intro b_firstperson b_charge ik.hand_left.enabled ik.hand_right.enabled ik.foot_left.enabled ik.foot_right.enabled""",
    "ID": "holdtype=none special_movement_states=none special_idle_states=normal sit=not_sitting move_style=default face_override=NO_OVERRIDE",
    "Target": "ik.hand_left ik.hand_right ik.foot_left ik.foot_right"}


def human_controls(g):
    """Gives a graph the controls of the human's; the path of that graph."""
    have = {p["Name"] for p in g.parameters}
    for kind, names in CONTROLS.items():
        for name, _, value in (n.partition("=") for n in names.split()):
            if name in have:
                raise ValueError(f"{name} is a control of the human: call the gesture something else")
            g.boolean(name, kind, **({"number": float(value or 0), "least": -100000, "most": 100000} if kind == "Float" else {"yes": bool(value)} if kind == "Bool" else {"word": value}))
    return HUMAN


def paces(ways, step=1.45):
    """(clip, its own speed, how fast it plays) from the slowest. Between two clips the feet would slide: each is also given slower and faster, and one takes
    over from the other in a single short step."""
    out = [(n, s, 1.0) for n, s in ways if not s]
    moving = sorted(((s, n) for n, s in ways if s))
    for i, (s, n) in enumerate(moving):
        low = .3 if i == 0 else (moving[i - 1][0] / s) ** .47
        high = 1.5 if i == len(moving) - 1 else (moving[i + 1][0] / s) ** .52
        down, up = (max(1, math.ceil(math.log(v) / math.log(step) - .01)) for v in (1 / low, high))
        out += [(n, s, low ** (1 - k / down)) for k in range(down)] + [(n, s, 1.0)] + [(n, s, high ** (k / up)) for k in range(1, up + 1)]
    return out


SLOW = 30                # inches per second: under this, a creature that comes down stands where it lands


def roaming(g, said, clips):
    """The graph of creature.py. said: goes, [(clip, (metres per second ahead, to the left))], the first one standing; air, land: a clip or None; acts:
    [(parameter, clip, the bones it takes or None for the whole body)]; deaths: [(parameter, clip)]; look: the bones that turn to where it looks."""
    still, *ways = said["goes"]
    lines = {}                                               # by direction: clips of the same one take over from each other as it speeds up
    for name, v in ways:
        lines.setdefault(round(math.degrees(math.atan2(v[1], v[0]))), []).append((name, math.hypot(*v)))
    points = [(still[0], clips[still[0]][0], (0, 0), 1.0)]
    for way, some in lines.items():
        a = math.radians(way)
        points += [(name, clips[name][0], (pace * fast * INCH * math.cos(a), -pace * fast * INCH * math.sin(a)), round(fast, 3)) for name, pace, fast in paces(some)]
    if len(lines) > 2:
        move = g.roams(g.boolean("move_x", "Float", least=-1000, most=1000), g.boolean("move_y", "Float", least=-1000, most=1000), points)
    else:
        move = g.blends(g.boolean("move_groundspeed", "Float", most=1000), [(n, c, round(v[0], 1), f) for n, c, v, f in points if v[0] >= 0])
    if said["look"]:
        yaw, pitch = (g.boolean(p, "Float", least=-180, most=180) for p in ("aim_head_yaw", "aim_head_pitch"))
        move += g.looks(move[-1], said["look"], yaw, pitch, g.boolean("aim_head_weight", "Float"))
    states, leads = [g.state("Move", move, 0, 0)], []
    ends = [(f"Dead{i}" if i else "Dead", clip, g.boolean(asked)) for i, (asked, clip) in enumerate(said["deaths"])]
    wholes = [(f"Act {clip}", clip, g.boolean(asked)) for asked, clip, bones in said["acts"] if not bones]
    overs = [(clip, g.boolean(asked)) for asked, clip, bones in said["acts"] if bones]
    others = ["Move"]
    if said["air"]:
        ground = g.boolean("b_grounded", yes=True)
        states.append(g.state("Air", g.plays(clips[said["air"]][0], True), 340, -140))
        leads.append(g.when("Move", "Air", ground, False, .12))
        others.append("Air")
        if said.get("land"):                                 # bends where it comes down; not when it goes on running: its feet would slide
            pace = next((p for p in g.parameters if p["Name"] == "move_groundspeed"), None) or g.boolean("move_groundspeed", "Float", most=1000)
            states.append(g.state("Land", g.plays(clips[said["land"]][0]), 170, -280))
            leads += [g.when("Air", "Land", ground, True, .06, (pace, "LessThan", SLOW)), g.when("Air", "Move", ground, True, .15, (pace, "GreaterThan", SLOW)),
                      g.when("Land", "Move", None, seconds=.15, pace=(pace, "GreaterThan", SLOW)), g.when("Land", "Air", ground, False, .1), g.ends("Land", "Move", .15)]
            others.append("Land")
        else:
            leads.append(g.when("Air", "Move", ground, True, .15))
    for i, (title, clip, asked) in enumerate(wholes):
        states.append(g.state(title, g.plays(clips[clip][0]), 340, 140 * i))
        leads += [g.when("Move", title, asked, seconds=.1), g.ends(title, "Move")]
        others.append(title)
    for i, (title, clip, asked) in enumerate(ends):
        states.append(g.state(title, g.plays(clips[clip][0]), 680, 140 * i))
        leads = [g.when(o, title, asked, seconds=.1) for o in others] + leads + [g.when(title, "Move", asked, False, .4)]
    base = g.machine(states, leads)
    if not overs:
        return g.text(base)
    # what plays over the walk; it stops at once for a fall
    states, leads = [g.state("None", None, 0, 0)], []
    for i, (clip, asked) in enumerate(overs):
        states.append(g.state(clip, g.plays(clips[clip][0]), 340, 140 * i, f"only_{clip}"))
        leads += [g.when(clip, "None", dead, seconds=.05) for _, _, dead in ends] + [g.when("None", clip, asked, seconds=.1), g.ends(clip, "None")]
    machine = g.machine(states, leads)
    layer = g.node("StateMachineLayerNode", 0, 200, StateMachine=g.out(machine), BlendMode="Overlay", IsSynchronized=False, IgnoreEvents=False)
    return g.text(base, machine, layer, g.node("LayerBlendNode", 170, 0, Base=g.out(base), Layers=[g.out(layer, "Layer")], OnlySampleBaseRootMotion=True))


def written(said, model, skel, clips):
    """The .ag of what a recipe asks. said: ("play", clip) or ("toggle", parameter, clip when it turns true, clip when it turns false, seconds of the blend (.15)),
    or ("gestures", [(parameter, clip)]) over the graph of the human,
    or ("beast", [(clip, speed in metres per second)], clip of `b_attack` or None, of `b_dead` or None, of `b_dead_run` or None);
    or ("held", {movement of the recipe's own: its parameter}): what a hand holds, in the first person;
    clips: name -> (its .anim, does it loop)."""
    g = Graph(model, skel)
    if said[0] == "play":
        return g.text(g.plays(*clips[said[1]]))
    if said[0] == "beast":
        _, ways, attack, *deaths = said
        speed = g.boolean("move_groundspeed", "Float")
        gaits = [(name, clips[name][0], round(pace * fast * INCH, 1), round(fast, 3)) for name, pace, fast in paces(ways)]
        states, leads = [g.state("Move", g.blends(speed, gaits), 0, 0)], []
        ends = [(clip, title, g.boolean(asked)) for clip, title, asked in zip(deaths, ("Death", "DeathRun"), ("b_dead", "b_dead_run")) if clip]
        for i, (clip, title, dead) in enumerate(ends):
            states.append(g.state(title, g.plays(clips[clip][0]), 340, 240 + 140 * i))
            leads += [g.when("Move", title, dead, seconds=fall.JOIN if title == "DeathRun" else .1), g.when(title, "Move", dead, False, .4)]
        if attack:
            asked = g.boolean("b_attack")
            states.append(g.state("Attack", g.plays(clips[attack][0]), 340, 0))
            leads += [g.when("Move", "Attack", asked, seconds=.1), g.ends("Attack", "Move")] + [g.when("Attack", title, dead) for _, title, dead in ends]
        return g.text(g.machine(states, leads))
    if said[0] == "creature":
        return roaming(g, said[1], clips)
    if said[0] == "gestures":
        asked = [g.boolean(p) for p, _ in said[1]]
        human = human_controls(g)
        own = g.node("InternalReferencedGraphNode", -400, 0, Fallback=NONE, DefaultVariationData={"GraphPath": human, "GraphVariation": ""}, Overrides=[])
        states, leads = [g.state("None", None, 0, 0)], []
        for i, ((_, clip), p) in enumerate(zip(said[1], asked)):
            states.append(g.state(clip, g.plays(*clips[clip]), 340, 140 * i, "upper_body"))
            leads += [g.when("None", clip, p, seconds=.2), g.when(clip, "None", p, False, .25) if clips[clip][1] else g.ends(clip, "None", .25)]        # a Trigger is false again at once
        machine = g.machine(states, leads)
        layer = g.node("StateMachineLayerNode", 0, 200, StateMachine=g.out(machine), BlendMode="Overlay", IsSynchronized=False, IgnoreEvents=False)
        return g.text(own, machine, layer, g.node("LayerBlendNode", 170, 0, Base=g.out(own), Layers=[g.out(layer, "Layer")], OnlySampleBaseRootMotion=True))
    if said[0] == "held":
        return in_hands(g, said[1], clips)
    _, name, on, off, fade = (*said, .15)[:5]
    asked = g.boolean(name)
    states = [g.state("Rest", g.holds(clips[off][0], 1), 0, 0), g.state("On", g.plays(clips[on][0]), 340, 0), g.state("Off", g.plays(clips[off][0]), 340, 240)]
    return g.text(g.machine(states, [g.when("Rest", "On", asked, seconds=fade), g.when("On", "Off", asked, False, fade), g.when("Off", "On", asked, seconds=fade)]))


def in_hands(g, actions, clips):
    """The graph of a view model: the parameters are those that s&box's own weapons listen to, and BaseWeaponModel sets off."""
    asked, path = {}, lambda clip: clips[clip][0]

    def on(name, **more):
        if name not in asked:
            asked[name] = g.boolean(name, **more)
        return asked[name]
    aim = on("ironsights", kind="Float") if "aim" in clips else None

    def pose(clip, loop=False):
        return g.mixes(aim, path(clip), path(f"aim_{clip}" if clip != "idle" else "aim"), loop) if aim and (clip == "idle" or f"aim_{clip}" in clips) else g.plays(path(clip), loop)
    states, leads = [g.state("Deploy", g.plays(path("deploy")), 0, 200), g.state("Hold", pose("idle", True), 0, 0)], [g.ends("Deploy", "Hold", .1)]
    states.append(g.state("Sprint", g.plays(path("sprint"), True), -340, 0))
    leads += [g.when("Hold", "Sprint", on("b_sprint"), seconds=.25), g.when("Sprint", "Hold", on("b_sprint"), False, .2)]
    calm, busy = ["Hold", "Sprint"], []
    blows = [("fire", "fire")] if "fire" in clips else [("swing", "swing_back")] if "swing" in clips else [("use", None)] if "use" in clips else []
    for first, second in blows:                          # two states that hand over to each other: a second shot starts at once
        states.append(g.state("Attack", pose(first), 340, 0))
        leads.append(g.ends("Attack", "Hold", .15, True))
        busy.append("Attack")
        if second:
            states.append(g.state("Again", pose(second), 340, 200))
            leads += [g.ends("Again", "Hold", .15, True), g.when("Attack", "Again", on("b_attack"), seconds=.03), g.when("Again", "Attack", on("b_attack"), seconds=.03)]
            busy.append("Again")
        leads += [g.when(s, "Attack", on("b_attack"), seconds=.03 if first == "fire" else .08) for s in (*calm, "Deploy")]
    if "dry" in clips:
        states.append(g.state("Dry", g.plays(path("dry")), 340, 400))
        leads += [g.when("Hold", "Dry", on("b_attack_dry"), seconds=.04), g.ends("Dry", "Hold", .1)]
        busy.append("Dry")
    if "reload" in clips:
        states.append(g.state("Reload", g.plays(path("reload")), -340, 200))
        leads += [g.when(s, "Reload", on("b_reload"), seconds=.12) for s in (*calm, *busy)] + [g.ends("Reload", "Hold", .15), g.when("Reload", "Attack", on("b_attack"), seconds=.1)]
        busy.append("Reload")
    for i, (clip, parameter) in enumerate(actions.items()):
        states.append(g.state(clip.capitalize(), g.plays(*clips[clip]), -340, 400 + 140 * i))
        # a trigger does not wait for the end of the movement: a shot or a reload breaks it off, and so does putting the object away
        leads += [g.when(clip.capitalize(), to, on(wish), seconds=.1) for to, wish in (("Attack", "b_attack"), ("Reload", "b_reload")) if to in busy]
        leads += [g.when("Hold", clip.capitalize(), on(parameter)), g.when(clip.capitalize(), "Hold", on(parameter), False) if clips[clip][1] else g.ends(clip.capitalize(), "Hold")]
        busy.append(clip.capitalize())
    states.append(g.state("Holster", g.plays(path("holster")), 0, 400))
    leads += [g.when(s, "Holster", on("b_holster"), seconds=.1) for s in (*calm, *busy)] + [g.when("Holster", "Deploy", on("b_holster"), False, .1)]
    return g.text(g.machine(states, leads))


def clothing(name, model, said):
    """The .clothing a player can put on. said: the recipe's WEARS."""
    return json.dumps({"Title": said.get("title", name.replace("_", " ").capitalize()), "Type": "Clothing", "Category": said.get("category", "Tops"), "HumanAltModel": model,
                       "HumanAltFemaleModel": None, "HeelHeight": 0, "SlotsUnder": said.get("under", 0), "SlotsOver": said.get("over", 0), "HideBody": said.get("hides", 0),
                       "DeformationMode": "Normal", "AllowTintSelect": False, "__references": [], "__version": 0}, indent=2) + "\n"


def worn(name, model, human, ag):
    """The human of s&box with a garment on, moved by its graph."""
    def id(what):
        return str(uuid.uuid5(SPACE, f"{model} worn {what}"))
    def thing(what, title, *parts, children=()):
        return {"__guid": id(what), "__version": 2, "Flags": 0, "Name": title, "Position": "0,0,0", "Rotation": "0,0,0,1", "Scale": "1,1,1", "Tags": "", "Enabled": True,
                "NetworkMode": 2, "Components": list(parts), "Children": list(children)}
    # the body groups: one head and one body, those s&box starts with; without them it draws them all
    drawn = {"__type": "Sandbox.SkinnedModelRenderer", "__guid": id("renderer"), "__enabled": True, "Model": human, "BodyGroups": 2396161, "UseAnimGraph": True, "CreateBoneObjects": False,
             "Animation": {"Graph": ag}}
    over = {"__type": "Sandbox.SkinnedModelRenderer", "__guid": id("cloth"), "__enabled": True, "Model": model, "UseAnimGraph": False, "CreateBoneObjects": False,
            "BoneMergeTarget": {"_type": "component", "component_id": id("renderer"), "go": id("object"), "component_type": "SkinnedModelRenderer"}}
    return json.dumps({"RootObject": thing("object", name, drawn, children=[thing("garment", name, over)]), "ResourceVersion": 2, "ShowInMenu": False, "MenuPath": None,
                       "MenuIcon": None, "DontBreakAsTemplate": False, "__references": [], "__version": 2}, indent=2) + "\n"


def player(root, name, model, ag, size, speeds):
    """The prefab of a player whose body is this model: the PlayerController of s&box moves it and says to its graph how it goes. root: templates/player.json;
    size: (its width, its height) in metres; speeds: of its walk and its run, in metres per second."""
    def id(what):
        return str(uuid.uuid5(SPACE, f"{model} player {what}"))
    text = json.dumps(root)
    for old in dict.fromkeys(re.findall(r'"__guid": "([^"]+)"', text)):
        text = text.replace(old, id(old))
    root = json.loads(text)
    wide, high = size[0] * INCH, size[1] * INCH
    parts = {c["__type"].split(".")[-1]: c for o in (root, *root["Children"]) for c in o["Components"]}
    root["Components"] = [c for c in root["Components"] if c["__type"] != "Sandbox.Dresser"]
    root["Name"] = name
    parts["PlayerController"].update(BodyHeight=round(high, 1), BodyRadius=round(wide / 2, 1), DuckedHeight=round(high * .6, 1), EyeDistanceFromTop=round(high * .1, 1), WalkSpeed=round(speeds[0] * INCH),
                                     RunSpeed=round(speeds[1] * INCH), DuckedSpeed=round(speeds[0] * INCH * .5), CameraOffset=f"{high * 2.2 + wide:.0f},0,{high * .15:.0f}")
    parts["PlayerController"]["JumpSpeed"] = round(parts["PlayerController"]["JumpSpeed"] * min(1.2, high / 72) ** .5)      # a small one jumps less high
    # at 1, the controller holds back whoever goes slower than about 47 inches per second, while telling the graph the speed that was asked: feet slide
    next(c for c in root["Components"] if "BrakePower" in c)["BrakePower"] = .25
    parts["PlayerController"]["__version"] = 1               # without it s&box takes it for an older file and puts the brake back at 1
    parts["Rigidbody"]["MassCenterOverride"] = f"0,0,{high / 2:.0f}"
    body = parts["SkinnedModelRenderer"]
    for k in ("AnimationGraph", "BodyGroups"):
        body.pop(k, None)
    body.update(Model=model, Animation={"Graph": ag})
    r = wide / 2 * .707
    parts["CapsuleCollider"].update(Radius=round(r, 1), Start=f"0,0,{max(high - r, r):.1f}", End=f"0,0,{max(high / 2, r):.1f}")
    parts["BoxCollider"].update(Center=f"0,0,{high / 4:.1f}", Scale=f"{wide / 2:.1f},{wide / 2:.1f},{high / 2:.1f}")
    return root


def packed(root):
    """An object as the text of a prefab."""
    return json.dumps({"RootObject": root, "ResourceVersion": 2, "ShowInMenu": False, "MenuPath": None, "MenuIcon": None, "DontBreakAsTemplate": False, "__references": [], "__version": 2}, indent=2) + "\n"


def lamps(model, lights):
    """The lights of a model (Kit.light), as objects inside its own."""
    made = []
    for i, l in enumerate(lights):
        tone = [int(l["colour"][k:k + 2], 16) / 255 * l["strength"] * 1.4 for k in (0, 2, 4)]
        made.append({"__guid": str(uuid.uuid5(SPACE, f"{model} light {i}")), "__version": 2, "Flags": 0, "Name": "Light" if len(lights) == 1 else f"Light {i + 1}",
                     "Position": ",".join(f"{v * 39.37:.6g}" for v in l["at"]), "Rotation": "0,0,0,1", "Scale": "1,1,1", "Tags": "", "Enabled": True, "NetworkMode": 2,
                     "Components": [{"__type": "Sandbox.PointLight", "__guid": str(uuid.uuid5(SPACE, f"{model} lamp {i}")), "__enabled": True,
                                     "LightColor": ",".join(f"{v:.6g}" for v in (*tone, 1)), "Radius": round(l["radius"] * 39.37), "Shadows": True, "Attenuation": 1,
                                     "FogMode": "Enabled", "FogStrength": 1}], "Children": []})
    return made


def lit(name, model, lights):
    """A model that does not move, with its lights: drawn, solid, ready to drop in a scene."""
    def id(what):
        return str(uuid.uuid5(SPACE, f"{model} prefab {what}"))
    root = {"__guid": id("object"), "__version": 2, "Flags": 0, "Name": name, "Position": "0,0,0", "Rotation": "0,0,0,1", "Scale": "1,1,1", "Tags": "", "Enabled": True,
            "NetworkMode": 2, "Components": [{"__type": "Sandbox.ModelRenderer", "__guid": id("renderer"), "__enabled": True, "Model": model, "RenderType": "Off"},        # no shadow: so near its lamp, its bars would be as wide as the room
                                             {"__type": "Sandbox.ModelCollider", "__guid": id("solid"), "__enabled": True, "Model": model, "Static": True}],
            "Children": lamps(model, lights)}
    return packed(root)


def prefab(name, model, ag, lights=()):
    """An object ready to drop in a scene: drawn, moved by its graph, and solid where it has got to (its collision follows the bones)."""
    def id(what):
        return str(uuid.uuid5(SPACE, f"{model} prefab {what}"))
    drawn = {"__type": "Sandbox.SkinnedModelRenderer", "__guid": id("renderer"), "__enabled": True, "Model": model, "UseAnimGraph": True, "CreateBoneObjects": False,
             "Animation": {"Graph": ag}}
    solid = {"__type": "Sandbox.ModelPhysics", "__guid": id("physics"), "__enabled": True, "Model": model, "MotionEnabled": False, "IgnoreRoot": True,
             "Renderer": {"_type": "component", "component_id": id("renderer"), "go": id("object"), "component_type": "SkinnedModelRenderer"}}
    root = {"__guid": id("object"), "__version": 2, "Flags": 0, "Name": name, "Position": "0,0,0", "Rotation": "0,0,0,1", "Scale": "1,1,1", "Tags": "", "Enabled": True,
            "NetworkMode": 2, "Components": [drawn, solid], "Children": lamps(model, lights)}
    return json.dumps({"RootObject": root, "ResourceVersion": 2, "ShowInMenu": False, "MenuPath": None, "MenuIcon": None, "DontBreakAsTemplate": False,
                       "__references": [], "__version": 2}, indent=2) + "\n"


# ---- what a hand holds
OUT = (-.27060, -.27060, -.65328, .65328)               # cases fly to the right and up: s&box throws them along x
ARMS_SHOWN = 21                                          # the body groups of the arms that s&box's own weapons ask for


class Things:
    """The objects of a prefab, each with an identifier that stays the same from one time to the next."""

    def __init__(self, seed):
        self.seed = seed

    def id(self, what):
        return str(uuid.uuid5(SPACE, f"{self.seed} {what}"))

    def thing(self, what, title, *parts, children=(), at=(0, 0, 0), turn=(0, 0, 0, 1), tags="", network=2):
        say = lambda v: ",".join(f"{float(x):.5g}" for x in v)
        return {"__guid": self.id(what), "__version": 2, "Flags": 0, "Name": title, "Position": say(at), "Rotation": say(turn), "Scale": "1,1,1", "Tags": tags, "Enabled": True,
                "NetworkMode": network, "Components": list(parts), "Children": list(children)}

    def part(self, kind, what, **said):
        return {"__type": kind, "__guid": self.id(what), "__enabled": True, **said}

    def to(self, what, on, kind):
        return {"_type": "component", "component_id": self.id(what), "go": self.id(on), "component_type": kind}

    def place(self, what):
        return {"_type": "gameobject", "go": self.id(what)}

    @staticmethod
    def file(root):
        return json.dumps({"RootObject": root, "ResourceVersion": 2, "ShowInMenu": False, "MenuPath": None, "MenuIcon": None, "DontBreakAsTemplate": False, "__references": [], "__version": 2}, indent=2) + "\n"


def effects(p, muzzle, eject):
    """What a gun gives off; None for what does not shoot: BaseWeaponModel has flashes of its own otherwise."""
    said = {"MuzzleGameObject": p.place("muzzle") if muzzle is not None else None, "ShellEjectGameObject": p.place("eject") if eject is not None else None}
    if muzzle is None:
        said |= {"MuzzleEffect": None, "TracerEffect": None}
    if eject is None:
        said["EjectBrass"] = None
    return said


def ends_of(p, muzzle, eject, off=(0, 0, 0)):
    """The places of the flash and of the cases, in metres on the object, as children."""
    made = [(n, [(v - o) * INCH for v, o in zip(at, off)]) for n, at in (("muzzle", muzzle), ("eject", eject)) if at is not None]
    return [p.thing(n, n, at=at, turn=OUT if n == "eject" else (0, 0, 0, 1)) for n, at in made]


def view_prefab(name, model, ag, arms, muzzle, eject):
    """The first person: the object with its own arm bones, moved by its graph, and s&box's arms following them."""
    p = Things(f"{model} view")
    look = {"GameLayer": False, "OverlayLayer": True, "BloomLayer": False, "AfterUILayer": False}
    drawn = p.part("Sandbox.SkinnedModelRenderer", "renderer", Model=model, UseAnimGraph=True, CreateBoneObjects=True, RenderType="Off", RenderOptions=look, Animation={"Graph": ag})
    hands = p.part("Sandbox.SkinnedModelRenderer", "arms", Model=arms, BodyGroups=ARMS_SHOWN, UseAnimGraph=False, CreateBoneObjects=False, RenderType="Off", RenderOptions=look,
                   BoneMergeTarget=p.to("renderer", "object", "SkinnedModelRenderer"))
    bones = [{**p.thing("weapon_root", "weapon_root", children=ends_of(p, muzzle, eject)), "Flags": 4}] if muzzle is not None or eject is not None else []      # 4: moved by a bone
    root = p.thing("root", name, p.part("Sandbox.BaseWeaponModel", "model", Renderer=p.to("renderer", "object", "SkinnedModelRenderer"), **effects(p, muzzle, eject)),
                   children=[p.thing("object", "Viewmodel", drawn, children=bones), p.thing("hands", "Hands", hands)], network=0)
    return p.file(root)


def world_prefab(name, model, grip, muzzle, eject):
    """The third person: the object where the hand of the body holds it."""
    p = Things(f"{model} world")
    drawn = p.part("Sandbox.ModelRenderer", "renderer", Model=model)
    return p.file(p.thing("root", name, p.part("Sandbox.BaseWeaponModel", "model", Renderer=None, **effects(p, muzzle, eject)),
                          children=[p.thing("object", "Model", drawn, at=[-v * INCH for v in grip], children=ends_of(p, muzzle, eject))], network=0))


def weapon_prefab(name, model, folder, held):
    """What a player picks up and holds. held: dict(action, hold, attack, hit, reload)."""
    p = Things(f"{model} weapon")
    gun = held["action"] == "Shoot"
    prefab = lambda end: {"_type": "gameobject", "prefab": f"{folder}/{name}_{end}.prefab"}
    said = dict(Kind=held["action"], Dropped=p.place("dropped"), DisplayName=name.replace("_", " ").capitalize(), ViewModelPrefab=prefab("vm"), WorldModelPrefab=prefab("wm"), HoldBone="hold_r", HoldType=held["hold"],
                Handedness="Both" if held["both"] else "Right", DeployTime=.4, PrimaryDelay=held["delay"], PrimaryAutomatic=not gun or held["automatic"], UsesAmmo=gun, HitTime=held["hit"], Aims=held["aims"])
    if gun:
        said |= dict(ClipMaxSize=held["clip"], UsesClips=True, ReloadTime=held["reload"], CanCancelReload=False)
    weapon = p.part("ForgeHeld", "weapon", **said)
    solid = p.part("Sandbox.ModelCollider", "collider", Model=model, Static=False)
    body = p.part("Sandbox.Rigidbody", "body", MotionEnabled=True, Gravity=True)
    return p.file(p.thing("root", name, weapon, solid, body, children=[p.thing("dropped", "Dropped", p.part("Sandbox.ModelRenderer", "shown", Model=model))], network=1))
