"""The text files of AnimGraph 2 (AG2) and the prefab that plays them: .skel (the bones), .anim (a clip), .ag (which clip plays when). No Blender needed.

Same shape as the files s&box ships (addons/sandbox/Assets/weapons, December 2026).
"""
import json
import uuid

KV3 = "<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:generic:version{7412167c-06e9-4698-aff2-e63eb59037e7} -->\n"
NONE = {"Identifier": None, "Output": None}
INCH = 39.37
SPACE = uuid.UUID("8a8f8c9e-5f0b-4a53-9d57-2f6c1b0e7a11")


def skeleton(source):
    return KV3 + f'{{\n\t_class = "CSkeletonDocument"\n\tm_sourceFilename = "{source}"\n\tm_flGlobalScale = 1.0\n}}\n'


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

    def boolean(self, name, kind="Bool"):
        self.parameters.append({
            "Identifier": self.id(), "Type": kind, "Name": name, "Group": "", "RuntimeDefaultFloat": 0, "RuntimeDefaultBool": False, "RuntimeDefaultID": "",
            "RuntimeDefaultVector": "0,0,0", "DefaultFloat": 0, "Min": 0, "Max": 1, "DefaultBool": False, "DefaultID": "", "EnumTypeName": "",
            "ExpectedValues": [], "ResolvedOptions": [], "DefaultVector": "0,0,0", "PreviewStartTargetIsSet": False, "PreviewStartTargetIsBone": False,
            "PreviewStartBone": ""})
        return self.parameters[-1]

    def plays(self, clip, loop=False):
        return self.node("AnimationClipNode", Loop=loop, SampleRootMotion=False, GraphEvents=[], PlayInReverse=NONE, ResetTime=NONE,
                         DefaultVariationData={"AnimationName": clip, "SpeedMultiplier": 1, "StartSyncEventOffset": 0}, Overrides=[])

    def holds(self, clip, at):
        """One picture of a clip: 0 its start, 1 its end."""
        return self.node("AnimationPoseNode", Time=NONE, RemapRangeStart=0, RemapRangeEnd=1, FixedTime=at, UseFramesAsInput=False,
                         DefaultVariationData={"AnimationName": clip, "TimeOverride": -1}, Overrides=[])

    def result(self, *nodes):
        """A graph whose pose is that of its last node."""
        return {"Version": 1, "nodes": [*nodes, self.node("PoseResultNode", 340, 0, Pose=self.out(nodes[-1]))]}

    def state(self, name, pose, x, y):
        """pose: a node, or several, and then the last one gives the pose."""
        layer = self.node("StateLayerDataNode", 400, 0, LayerWeight=NONE, RootMotionWeight=NONE, BoneMask=NONE)
        return {"Name": name, "IsExitState": False, "Type": "BlendTree", "Events": [], "TimedEvents": [], "UseActualElapsedTimeInStateForTimedEvents": False,
                "TransitionOrder": [], "Position": f"{x},{y}", "Graph": self.result(*(pose if isinstance(pose, list) else [pose])), "LayerGraph": {"Version": 1, "nodes": [layer], "Kind": "LayerData"}}

    def leads(self, kind, name, x=340, y=0, condition=NONE, seconds=.2, **more):
        return self.node(kind, x, y, **more, Condition=condition, DurationOverride=NONE, TimeOffsetOverride=NONE, StartBoneMask=NONE, TargetSyncID=NONE,
                         TransitionName=name, Duration=seconds, TimeMatch="None", TimeOffset=0, BlendWeightEasing="Linear", RootMotionBlend="Blend",
                         ClampDurationToSource=False, CanBeForced=kind == "TransitionNode", BoneMaskBlendInTimePercentage=.33)

    def when(self, was, then, parameter, value=True, seconds=.15):
        """Goes from a state to another when a yes-or-no parameter has that value."""
        asked = self.node("BoolParameterNode", ParameterIdentifier=parameter["Identifier"], ParameterName=parameter["Name"])
        nodes, condition = [asked], self.out(asked, "Value")
        if not value:
            nodes.append(self.node("NotNode", 170, 0, Value=condition))
            condition = self.out(nodes[-1])
        return {"From": was, "To": then, "Graph": {"Version": 1, "nodes": [*nodes, self.leads("TransitionNode", f"{was} to {then}", condition=condition, seconds=seconds)]}}

    def ends(self, was, then, seconds=.2):
        """Goes from a state to another when its clip is over."""
        asked = self.node("StateCompletedConditionNode", AtClipEnd=False)
        return {"From": was, "To": then, "Graph": {"Version": 1, "nodes": [asked, self.leads("TransitionNode", f"{was} to {then}", condition=self.out(asked), seconds=seconds)]}}

    def blends(self, parameter, points):
        """Between clips that loop, by a number: points are (clip, its value)."""
        asked = self.node("FloatParameterNode", -340, 0, ParameterIdentifier=parameter["Identifier"], ParameterName=parameter["Name"])
        return [asked, self.node("Blend1DNode", Parameter=self.out(asked, "Value"), Loop=True,
                                 Points=[{"Name": name, "Value": value, "Graph": self.result(self.plays(clip, True))} for name, clip, value in points])]

    def machine(self, states, ways):
        """Starts in the first state."""
        names = [s["Name"] for s in states]
        everywhere = [self.leads("GlobalTransitionNode", "Transition", 400, 250 * i, StateName=n) for i, n in enumerate(names)]
        entry = self.node("EntryStateOverrideConditionsNode", 400, 0, States=names, Conditions=[NONE] * len(names))
        return self.node("StateMachineNode", States=states, Conduits=ways, GlobalGraph={"Version": 1, "nodes": everywhere, "Kind": "GlobalTransitions"},
                         EntryGraph={"Version": 1, "nodes": [entry], "Kind": "EntryOverrides"}, DefaultState=names[0], DefaultStateIndex=0, Title="States")

    def text(self, last):
        return json.dumps({**self.result(last), "Model": self.model, "Skeleton": self.skel, "parameters": self.parameters, "virtualParameters": []}, indent=2) + "\n"


def written(said, model, skel, clips):
    """The .ag of what a recipe asks. said: ("play", clip) or ("toggle", parameter, clip when it turns true, clip when it turns false),
    or ("beast", [(clip, speed in metres per second)], clip of `b_attack` or None, clip of `b_dead` or None);
    clips: name -> (its .anim, does it loop)."""
    g = Graph(model, skel)
    if said[0] == "play":
        return g.text(g.plays(*clips[said[1]]))
    if said[0] == "beast":
        _, ways, attack, death = said
        speed = g.boolean("move_groundspeed", "Float")
        gaits = [(name, clips[name][0], round(pace * INCH, 1)) for name, pace in ways]
        states, leads = [g.state("Move", g.blends(speed, gaits), 0, 0)], []
        if death:
            dead = g.boolean("b_dead")
            states.append(g.state("Death", g.plays(clips[death][0]), 340, 240))
            leads += [g.when("Move", "Death", dead), g.when("Death", "Move", dead, False, .4)]
        if attack:
            asked = g.boolean("b_attack")
            states.append(g.state("Attack", g.plays(clips[attack][0]), 340, 0))
            leads += [g.when("Move", "Attack", asked, seconds=.1), g.ends("Attack", "Move")] + ([g.when("Attack", "Death", dead)] if death else [])
        return g.text(g.machine(states, leads))
    _, name, on, off = said
    asked = g.boolean(name)
    states = [g.state("Rest", g.holds(clips[off][0], 1), 0, 0), g.state("On", g.plays(clips[on][0]), 340, 0), g.state("Off", g.plays(clips[off][0]), 340, 240)]
    return g.text(g.machine(states, [g.when("Rest", "On", asked), g.when("On", "Off", asked, False), g.when("Off", "On", asked)]))


def prefab(name, model, ag):
    """An object ready to drop in a scene: drawn, moved by its graph, and solid where it has got to (its collision follows the bones)."""
    def id(what):
        return str(uuid.uuid5(SPACE, f"{model} prefab {what}"))
    drawn = {"__type": "Sandbox.SkinnedModelRenderer", "__guid": id("renderer"), "__enabled": True, "Model": model, "UseAnimGraph": True, "CreateBoneObjects": False,
             "Animation": {"Graph": ag}}
    solid = {"__type": "Sandbox.ModelPhysics", "__guid": id("physics"), "__enabled": True, "Model": model, "MotionEnabled": False, "IgnoreRoot": True,
             "Renderer": {"_type": "component", "component_id": id("renderer"), "go": id("object"), "component_type": "SkinnedModelRenderer"}}
    root = {"__guid": id("object"), "__version": 2, "Flags": 0, "Name": name, "Position": "0,0,0", "Rotation": "0,0,0,1", "Scale": "1,1,1", "Tags": "", "Enabled": True,
            "NetworkMode": 2, "Components": [drawn, solid], "Children": []}
    return json.dumps({"RootObject": root, "ResourceVersion": 2, "ShowInMenu": False, "MenuPath": None, "MenuIcon": None, "DontBreakAsTemplate": False,
                       "__references": [], "__version": 2}, indent=2) + "\n"
