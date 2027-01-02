"""Materials of Forge sbox, in metres: tone, worn edges, dirt in the corners, rust, relief, roughness, metal and shaded recesses, baked into five maps per model.

Metal: steel and gunmetal, and paint worn down to the metal. Rust, dirt and mud are not metal. With `metal` off (a shader that ignores it, see
forge.json) no metal map is made and bare metal has to look like metal through its colour and its roughness.
"""
import bpy

import photo as photo_module
import views


def rgb(hexa):
    """In linear light. Three numbers pass as they are: what dyes a photograph may be above 1, where a colour cannot."""
    if not isinstance(hexa, str):
        return (*map(float, hexa), 1.0)

    def lin(c):
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    return tuple(lin(int(hexa[i:i + 2], 16) / 255) for i in (0, 2, 4)) + (1.0,)


# look: (its colour, what shows where it is worn, change of tone, roughness, relief, its depth in metres)
LOOKS = {
    "paint": ("5b6148", "8a8882", .30, .62, "fine", .0004), "steel": ("5f6163", "a5a6a5", .30, .45, "brushed", .0002),
    "gunmetal": ("35373a", "8f9192", .25, .42, "fine", .0001), "rust": ("6a3f28", "8d6a52", .80, .92, "rough", .0012),
    "wood": ("8a6a48", "b48d62", .45, .85, "wood", .0010), "plastic": ("2c2d2c", "5a5a57", .15, .60, "fine", .0002),
    "rubber": ("232322", "3d3c39", .15, .90, "fine", .0004), "cloth": ("8d7b58", "b0a07c", .35, .95, "weave", .0003),
    "leather": ("5a3a22", "94683f", .25, .60, "fine", .0004),     # wears the photograph of surfaces/
    "burlap": ("8d7b58", "b0a07c", .40, .95, "sack", .004),
    "concrete": ("8b8880", "a7a49b", .35, .93, "rough", .0015),
    "eye": ("120b08", "120b08", 0, .10, "fine", 0),       # wet: a dull pupil looks grey
    "picture": ("7a6650", "7a6650", 0, .82, "seen", .0025),      # its colour comes from pictures of the real thing: views.py
    "fur": ("4a3a2c", "7a6650", .45, .92, "hair", .0030), "hide": ("6b5a4c", "8f7a68", .30, .75, "rough", .0008), "horn": ("cfc3a4", "e8e0c8", .30, .45, "fine", .0002),
    "glass": ("dfe9e4", "dfe9e4", 0, .05, "fine", 0), "frosted": ("e4e9e6", "e4e9e6", 0, .60, "fine", 0),      # seen through: a material of its own, see GLASS
    "bark": ("5d4f40", "8f7a5e", .45, .93, "bark", .006),
    "light": ("ffdca8", "ffdca8", 0, .45, "fine", 0),            # shines: glow says how much
    "scan": ("8b8880", "8b8880", 0, .8, "fine", .0002),          # wears its own textures: scan.py
}
METALS = {"steel", "gunmetal"}
GLASS = {"glass", "frosted"}
RELIEFS = {"fine", "brushed", "rough", "wood", "weave", "sack", "hair", "seen", "bark"}


def bright(colour):
    """A metal reflects by its colour: what a photo shows as mid grey is a light grey there."""
    return tuple(c ** .55 for c in colour[:3]) + (1.0,)


def rest(nodes):
    """The place of a point on the model at rest: pack.py may move the pieces apart to paint them."""
    n = nodes.new("ShaderNodeAttribute")
    n.attribute_name = "rest"
    return n.outputs["Vector"]


def stamp(t, tone, marks, spots=None):
    """Paints markings over a colour: (the new colour, how much paint covers it, or None). spots( mark ): where its paint is gone, from 0 to 1."""
    N, L = t.nodes, t.links

    def node(kind, op=None, **inputs):
        n = N.new(kind)
        if op:
            n.operation = op
        for i, v in inputs.items():
            s = n.inputs[int(i[1:])]
            if hasattr(v, "node"):
                L.new(v, s)
            else:
                s.default_value = v
        return n
    place, normal = rest(N), N.new("ShaderNodeNewGeometry").outputs["True Normal"]
    cover = None
    for m in marks:
        near = node("ShaderNodeVectorMath", "SUBTRACT", _0=place, _1=m["at"]).outputs[0]

        def along(way, start=0.0):
            return node("ShaderNodeMath", "ADD", _0=node("ShaderNodeVectorMath", "DOT_PRODUCT", _0=near, _1=way).outputs["Value"], _1=start).outputs[0]
        uv = node("ShaderNodeCombineXYZ", _0=along(m["right"] / m["size"][0], .5), _1=along(m["up"] / m["size"][1], .5)).outputs[0]
        im = N.new("ShaderNodeTexImage")
        im.image, im.extension = m["image"], "CLIP"
        L.new(uv, im.inputs[0])
        deep = node("ShaderNodeMath", "LESS_THAN", _0=node("ShaderNodeMath", "ABSOLUTE", _0=along(m["out"])).outputs[0], _1=m["depth"]).outputs[0]
        faces = node("ShaderNodeMath", "GREATER_THAN", _0=node("ShaderNodeVectorMath", "DOT_PRODUCT", _0=normal, _1=m["out"]).outputs["Value"], _1=.5).outputs[0]
        here = node("ShaderNodeMath", "MULTIPLY", _0=im.outputs["Alpha"], _1=node("ShaderNodeMath", "MULTIPLY", _0=deep, _1=faces).outputs[0]).outputs[0]
        if spots:
            here = node("ShaderNodeMath", "MULTIPLY", _0=here, _1=node("ShaderNodeMath", "SUBTRACT", _0=1.0, _1=spots(m)).outputs[0]).outputs[0]
        mix = N.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        L.new(here, mix.inputs[0])
        for s, v in ((mix.inputs[6], tone), (mix.inputs[7], rgb(m["colour"]) if m["colour"] else im.outputs["Color"])):
            if hasattr(v, "node"):
                L.new(v, s)
            else:
                s.default_value = v
        tone = mix.outputs[2]
        cover = here if cover is None else node("ShaderNodeMath", "MAXIMUM", _0=cover, _1=here).outputs[0]
    return tone, cover


def cut(t, mask, shader):
    """There or not, as the game cuts it, and only the face turned to the eye."""
    N, L = t.nodes, t.links
    hard, front = N.new("ShaderNodeMath"), N.new("ShaderNodeMath")
    hard.operation, hard.inputs[1].default_value, front.operation = "GREATER_THAN", photo_module.EDGE, "SUBTRACT"
    front.use_clamp = True
    L.new(mask, hard.inputs[0])
    L.new(hard.outputs[0], front.inputs[0])
    L.new(N.new("ShaderNodeNewGeometry").outputs["Backfacing"], front.inputs[1])
    L.new(front.outputs[0], shader.inputs["Alpha"])


def seen_through(tone, rough, t):
    """Glass as the game draws it: what is behind, tinted, what is in front, mirrored, and dirt that stops the light. Returns a shader."""
    N, L = t.nodes, t.links

    def node(kind, *plugs):
        n = N.new(kind)
        for i, v in enumerate(plugs):
            if hasattr(v, "node"):
                L.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]
    pane = node("ShaderNodeMixShader", node("ShaderNodeFresnel", 1.45), node("ShaderNodeBsdfTransparent", tone), node("ShaderNodeBsdfAnisotropic", (1, 1, 1, 1), .05))
    film = node("ShaderNodeMapRange", rough, .1, .95, 0.0, 1.0)
    pane = node("ShaderNodeMixShader", film, pane, node("ShaderNodeBsdfDiffuse", tone))
    back = N.new("ShaderNodeNewGeometry").outputs["Backfacing"]         # the far side of a solid is never drawn
    return node("ShaderNodeMixShader", back, pane, node("ShaderNodeBsdfTransparent", (1, 1, 1, 1)))


def material(name, look, colour, wear, dirt, rust, width, seed, metal=True, reach=.1, marks=(), seen=None, glow=0.0, moss=0.0, dust=0.0, photo=None):
    """glow: 0 to 1, how much it shines beside the brightest part of the model; moss, dust: 0 to 1, what settled on what faces the sky.
    seen: the views that paint the look "picture" (views.py). width: how far wear reaches from an edge, in metres (it follows the size of the model); reach: how far a recess is shaded."""
    own, under, tone_change, rough, relief, depth = LOOKS[look]
    if photo and look == "bark":
        depth *= .4               # a photograph of bark has its shadows already: less relief than the painted one
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N, L = t.nodes, t.links

    def node(kind, **values):
        n = N.new(kind)
        for k, v in values.items():
            setattr(n, k, v)
        return n

    def put(socket, v):
        if isinstance(v, (int, float, tuple)):
            socket.default_value = v
        else:
            L.new(v, socket)

    def maths(op, a, b=0.0, c=None):
        n = node("ShaderNodeMath", operation=op, use_clamp=op != "SUBTRACT")
        for s, v in zip(n.inputs, (a, b) if c is None else (a, b, c)):
            put(s, v)
        return n.outputs[0]

    def ramp(v, lo, hi):
        n = node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        put(n.inputs[0], v)
        n.inputs[1].default_value, n.inputs[2].default_value = lo, hi
        return n.outputs[0]

    def mix(f, a, b, blend="MIX"):
        n = node("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for i, v in ((0, f), (6, a), (7, b)):
            put(n.inputs[i], v)
        return n.outputs[2]

    place = rest(N)

    def noise(size, stretch=(1, 1, 1), detail=5.0, shift=0.0):
        """Spots about `size` metres wide."""
        p = node("ShaderNodeMapping")
        L.new(place, p.inputs[0])
        p.inputs["Scale"].default_value = stretch
        p.inputs["Location"].default_value = (seed + shift, seed * .7, shift)
        n = node("ShaderNodeTexNoise")
        L.new(p.outputs[0], n.inputs["Vector"])
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = .5 / size, detail, .65
        return n.outputs[0]

    base, bare = rgb(colour or own), rgb(under)
    if metal and look in METALS:
        base = bright(base)
    if metal and look in METALS | {"paint"}:
        bare = bright(bare)
    dim = tuple(c * (1 - tone_change * .7) for c in base[:3]) + (1.0,)
    lit = tuple(min(1, c * (1 + tone_change * .6)) for c in base[:3]) + (1.0,)
    if look == "wood":           # the grain follows the long side of each board, given by the kit as an attribute
        grain = node("ShaderNodeAttribute", attribute_name="grain").outputs["Vector"]
        g = node("ShaderNodeTexNoise")
        L.new(grain, g.inputs["Vector"])
        g.inputs["Scale"].default_value, g.inputs["Detail"].default_value, g.inputs["Roughness"].default_value = 1.0, 7.0, .68
        streaks = g.outputs[0]
        tone = mix(ramp(streaks, .32, .68), tuple(c * .42 for c in base[:3]) + (1.0,), lit)
        board = node("ShaderNodeAttribute", attribute_name="piece").outputs["Fac"]
        tone = mix(maths("MULTIPLY", board, .45), tone, mix(1.0, tone, (.55, .52, .5, 1.0), "MULTIPLY"))
    elif look == "bark":         # long plates along the branch, dark cracks between them
        grain = node("ShaderNodeAttribute", attribute_name="grain").outputs["Vector"]
        g = node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        bent = node("ShaderNodeTexNoise")
        L.new(grain, bent.inputs["Vector"])
        bent.inputs["Scale"].default_value, bent.inputs["Detail"].default_value = 1.3, 5.0
        push = node("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
        L.new(bent.outputs["Color"], push.inputs[0])
        push.inputs[1].default_value = (.9, .9, .9)
        L.new(grain, push.inputs[2])
        L.new(push.outputs[0], g.inputs["Vector"])
        streaks = maths("ADD", maths("MULTIPLY", ramp(g.outputs["Distance"], .0, .22), .7), maths("MULTIPLY", noise(.006, detail=6), .4))
        tone = mix(streaks, tuple(c * .30 for c in base[:3]) + (1.0,), lit)
    elif relief == "hair":       # locks lying back and down, paler at their tips
        lean = node("ShaderNodeMapping")
        L.new(place, lean.inputs[0])
        lean.inputs["Rotation"].default_value = (0, -.6, 0)
        locks = []
        for size, shift in ((.016, 0), (.005, 9)):
            thin = node("ShaderNodeMapping")
            L.new(lean.outputs[0], thin.inputs[0])
            thin.inputs["Scale"].default_value, thin.inputs["Location"].default_value = (.13, 1, 1), (seed + shift, shift, seed)
            h = node("ShaderNodeTexNoise")
            L.new(thin.outputs[0], h.inputs["Vector"])
            h.inputs["Scale"].default_value, h.inputs["Detail"].default_value, h.inputs["Distortion"].default_value = .5 / size, 4.0, .5
            locks.append(ramp(h.outputs[0], .3, .7))
        hairs = maths("ADD", maths("MULTIPLY", locks[0], .6), maths("MULTIPLY", locks[1], .4))
        tone = mix(hairs, tuple(c * .45 for c in base[:3]) + (1.0,), lit)
        tone = mix(maths("MULTIPLY", ramp(noise(.18, detail=2, shift=41), .4, .65), .45), tone, mix(1.0, tone, (.6, .56, .52, 1.0), "MULTIPLY"))
    elif relief == "seen":       # light hairs stand out, dark gaps are deep: the picture is also its relief
        tone = views.tone(t, seen)
        lum = node("ShaderNodeRGBToBW")
        L.new(tone, lum.inputs[0])
        hairs = maths("POWER", lum.outputs[0], .5)
    else:
        tone = mix(ramp(noise(width * 12), .3, .7), dim, lit)
    solid = 1.0                  # how much of it is there: 0 in the holes of a picture
    if photo:                    # its own colours; the look keeps the rest
        tone, holes = photo_module.tone(t, photo, place)
        solid = holes if photo["holes"] else 1.0
        if photo.get("even") or look == "bark":                  # the same picture twice, moved, each in its places: no knot comes back at every copy
            tone = mix(ramp(noise(.22, detail=4, shift=71), .47, .53), tone, photo_module.tone(t, photo, place, .41)[0])
        if look == "bark":                                       # rain, shade and lichen: no trunk is of one colour
            tone = mix(maths("MULTIPLY", ramp(noise(.45, detail=6, shift=73), .40, .62), .75), tone, mix(1.0, tone, (.52, .55, .46, 1.0), "MULTIPLY"))
        if photo.get("along"):                                   # the sawn ends: rings round the heart, and a few cracks
            heart = node("ShaderNodeAttribute", attribute_name="heart").outputs["Vector"]
            yz = node("ShaderNodeSeparateXYZ")
            L.new(heart, yz.inputs[0])
            flat = node("ShaderNodeCombineXYZ")
            L.new(yz.outputs[0], flat.inputs[0])
            L.new(yz.outputs[1], flat.inputs[1])
            away = node("ShaderNodeVectorMath", operation="LENGTH")
            L.new(flat.outputs[0], away.inputs[0])
            free = lambda op, a, b: (lambda n: [put(s, v) for s, v in zip(n.inputs, (a, b))] and n.outputs[0])(node("ShaderNodeMath", operation=op))
            bent = free("ADD", away.outputs["Value"], free("MULTIPLY", noise(.05, detail=2, shift=79), .016))
            ring = free("FRACT", free("MULTIPLY", bent, 190), 0.0)                # one every 5 mm: pale, then darker and a sharp end
            ring = free("SUBTRACT", 1.0, free("MULTIPLY", free("POWER", ring, 2.5), .45))
            turn = free("ADD", free("ARCTAN2", yz.outputs[1], yz.outputs[0]), free("MULTIPLY", noise(.03, detail=3, shift=83), 1.2))
            crack = maths("SUBTRACT", 1.0, ramp(free("ABSOLUTE", free("SINE", free("MULTIPLY", turn, 2.5), 0.0), 0.0), .015, .07))
            ring = free("MULTIPLY", ring, free("SUBTRACT", 1.0, maths("MULTIPLY", crack, ramp(noise(.04, detail=2, shift=89), .45, .6))))
            ring = free("MULTIPLY", ring, free("ADD", .8, free("MULTIPLY", noise(.02, (1, 1, 1), 6), .4)))
            old = min(1, max(0, (dirt - .5) * 4))                                     # years of rain turn a sawn end grey and dark, never evenly
            grey = mix(maths("MULTIPLY", ramp(noise(.09, detail=5, shift=97), .25, .6), old), (1.0,) * 4, (.44, .42, .40, 1.0))
            tone = mix(yz.outputs[2], tone, mix(1.0, (photo_module.EVEN * 1.15,) * 3 + (1.0,), mix(1.0, ring, grey, "MULTIPLY"), "MULTIPLY"))
        lum = node("ShaderNodeRGBToBW")
        L.new(tone, lum.inputs[0])
        hairs = maths("POWER", lum.outputs[0], .5)
        if metal and look in METALS:
            pale = node("ShaderNodeGamma")
            pale.inputs[1].default_value = .55
            L.new(tone, pale.inputs[0])
            tone = pale.outputs[0]
        if photo["tint"]:
            tone = mix(1.0, tone, rgb(photo["tint"]), "MULTIPLY")
        if look in METALS | {"paint"}:
            base = rgb(photo["mean"])
    if relief != "seen" and look not in GLASS | {"light"}:
        tone = mix(maths("MULTIPLY", ramp(noise(width * .8, detail=8), .4, .7), .18), tone, mix(1.0, tone, (1.5, 1.5, 1.5, 1.0), "MULTIPLY"))

    def gone(m):
        """Where the paint of a marking is gone: along the grain on wood, in a few chips elsewhere; and it was never even."""
        if not m["wear"]:
            return 0.0
        w = m["wear"]
        thin = maths("MULTIPLY", ramp(noise(m["tall"] * 1.5, detail=3, shift=37), .35, .7), .5 * w)
        if look == "wood":
            flaked = maths("SUBTRACT", 1.0, ramp(streaks, .31 + w * .14, .39 + w * .14))
        else:
            flaked = ramp(noise(m["tall"] * .35, detail=7, shift=31), .67 - w * .14, .70 - w * .14)
        return maths("MAXIMUM", flaked, thin)
    painted = None
    if marks:
        tone, painted = stamp(t, tone, marks, gone)

    here = node("ShaderNodeNewGeometry").outputs["Normal"]

    def bend(radius):
        """How much the surface turns within a radius: 0 on a flat, more near an edge."""
        b = node("ShaderNodeBevel", samples=8)
        b.inputs[0].default_value = radius
        d = node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        L.new(b.outputs[0], d.inputs[0])
        L.new(here, d.inputs[1])
        return maths("SUBTRACT", 1.0, d.outputs["Value"])

    def open_(radius):
        a = node("ShaderNodeAmbientOcclusion", samples=12)
        a.inputs["Distance"].default_value = radius
        return a.outputs["AO"]
    blotch = noise(width * 3, detail=8, shift=3)
    # an inner corner turns as much as an outer one: only the open ones wear
    edge = maths("MULTIPLY", maths("MULTIPLY", ramp(bend(width * .6), .01, .10), ramp(blotch, .56 - wear * .3, .70 - wear * .25)), ramp(open_(width * 1.5), .55, .85))
    worn = maths("MULTIPLY", maths("MULTIPLY", edge, ramp(noise(width * 7, detail=3, shift=13), .40, .56)), min(1.0, wear * 1.6))      # in places, not all along
    if look == "paint" and wear:            # chips on the flats too, in patches
        chips = maths("MULTIPLY", ramp(noise(width * .55, detail=3, shift=17), .74 - wear * .10, .76 - wear * .10), ramp(noise(width * 9, detail=2, shift=19), .45, .60))
        worn = maths("MAXIMUM", worn, chips)
    height = maths("MULTIPLY", worn, -.5)
    if rust:
        near = maths("MULTIPLY", ramp(bend(width * 2.5), .0, .12), .16)
        spots = maths("ADD", noise(width * 4, detail=10, shift=7), near)
        limit = .84 - rust * .32
        halo, core = ramp(spots, limit - .05, limit + .03), ramp(spots, limit + .02, limit + .05)
        tone = mix(maths("MULTIPLY", halo, .75), tone, rgb("5c3a26"))
        tone = mix(core, tone, mix(ramp(noise(width * .7, shift=9), .4, .6), rgb("452a1d"), rgb("75452a")))
        height = maths("SUBTRACT", height, maths("MULTIPLY", core, .6))
    tone = mix(worn, tone, mix(ramp(blotch, .4, .7), mix(.5, base, bare), bare))
    if dirt:                                # runs of rain, along z on the sides
        runs = ramp(noise(width * .7, (1, 1, .06), 4, shift=23), .58, .72)
        sides = node("ShaderNodeSeparateXYZ")
        L.new(here, sides.inputs[0])
        upright = maths("SUBTRACT", 1.0, maths("ABSOLUTE", sides.outputs[2]))
        runs = maths("MULTIPLY", maths("MULTIPLY", runs, upright), maths("MULTIPLY", ramp(noise(width * 10, detail=2, shift=29), .42, .62), dirt * .8))
        tone = mix(runs, tone, mix(1.0, tone, (.50, .36, .26, 1.0) if rust else (.62, .54, .46, 1.0), "MULTIPLY"))
    grime = maths("MULTIPLY", maths("SUBTRACT", 1.0, ramp(open_(width * 4), .25, .95)), dirt)
    stain = maths("MULTIPLY", ramp(noise(width * 9, detail=8, shift=5), .5, .72), dirt * (.2 if look in METALS else .5))          # bare metal is wiped: clouds on it look like marble
    tone = mix(stain, tone, mix(1.0, tone, (.62, .52, .42, 1.0), "MULTIPLY"))
    tone = mix(grime, tone, mix(1.0, tone, (.30, .25, .20, 1.0), "MULTIPLY"))
    # rain mud at the foot
    foot = node("ShaderNodeSeparateXYZ")
    L.new(place, foot.inputs[0])
    mud = maths("MULTIPLY", maths("SUBTRACT", 1.0, ramp(maths("ADD", foot.outputs[2], maths("MULTIPLY", blotch, width * 4)), width * 2, width * 8)), dirt * .6)
    tone = mix(mud, tone, rgb("5b4d3a"))
    film = 0.0
    if look in GLASS and dirt:              # on glass, dirt is what stops the light: a film of dust, thicker in the corners and where the rain ran
        film = maths("MAXIMUM", maths("MAXIMUM", grime, mud), maths("MAXIMUM", maths("MULTIPLY", runs, .9), maths("ADD", stain, dirt * .10)))
        clean = mix(1.0, base, (.97, .97, .96, 1.0), "MULTIPLY")
        if marks:                           # the tone starts again from clean glass: so do its markings, under the film
            clean = stamp(t, clean, marks, gone)[0]
        tone = mix(film, clean, rgb("8d8571"))
    settled, bumps = [], None
    if moss or dust:
        sky = node("ShaderNodeSeparateXYZ")
        L.new(node("ShaderNodeNewGeometry").outputs["Normal"], sky.inputs[0])
        up = sky.outputs[2]
        shelter = maths("SUBTRACT", 1.0, ramp(open_(width * 3), .35, .95))
    if dust:                                # an even veil, thinner where it was touched, thick in the corners
        veil = maths("MULTIPLY", ramp(up, .45, .92), maths("ADD", .35 + .4 * dust, maths("MULTIPLY", ramp(noise(width * 6, detail=6, shift=43), .35, .65), .35)))
        veil = maths("MULTIPLY", maths("ADD", veil, maths("MULTIPLY", maths("MULTIPLY", shelter, ramp(up, .2, .7)), .5)), min(1.0, dust * 1.25))
        tone = mix(veil, tone, mix(ramp(noise(.004, detail=3, shift=47), .3, .7), rgb("8c8270"), rgb("a79d88")))
        settled.append(maths("MULTIPLY", veil, .9))
    if moss:                                # cushions: they start in the sheltered corners, then join up on top and run a little over the edge
        lumps = noise(width * 4, detail=9, shift=53)
        wants = maths("ADD", lumps, maths("MULTIPLY", shelter, .16))
        wants = maths("MULTIPLY", wants, ramp(up, .05, .75))
        edge_ = .70 - moss * .42
        green = ramp(wants, edge_, edge_ + .06)
        tufts = ramp(noise(.0045, detail=3, shift=59), .34, .66)
        tone = mix(green, tone, mix(tufts, rgb("222b12"), mix(ramp(noise(width * 9, detail=3, shift=61), .4, .6), rgb("53622b"), rgb("6d6d33"))))
        settled.append(green)
        bumps = maths("MULTIPLY", green, maths("ADD", .35, maths("MULTIPLY", tufts, .6)))

    if photo:
        grain_h = hairs
    elif relief in ("wood", "bark"):
        grain_h = streaks
    elif relief in ("hair", "seen"):
        grain_h = hairs
    elif relief == "brushed":
        grain_h = noise(.004, (.05, 1, 1), 3)
    elif relief in ("weave", "sack"):
        waves = []
        for axis in "XZ":
            w = node("ShaderNodeTexWave", bands_direction=axis)
            L.new(place, w.inputs["Vector"])
            w.inputs["Scale"].default_value, w.inputs["Distortion"].default_value = 130 if relief == "weave" else 25, .6
            waves.append(w.outputs["Fac"])
        grain_h = maths("MULTIPLY", maths("ADD", *waves), .5)
    else:
        grain_h = noise(.012 if relief == "rough" else .004, detail=8)
    n = node("ShaderNodeMath", operation="ADD")
    L.new(maths("MULTIPLY", grain_h, 1.0), n.inputs[0])
    lower = node("ShaderNodeMath", operation="MULTIPLY")
    put(lower.inputs[0], maths("ADD", worn, maths("MULTIPLY", core, .8) if rust else 0.0))
    lower.inputs[1].default_value = -.8
    L.new(lower.outputs[0], n.inputs[1])
    if bumps is not None:                                # moss covers the grain under it and stands above it
        over = node("ShaderNodeMix", data_type="FLOAT")
        L.new(green, over.inputs[0])
        L.new(n.outputs[0], over.inputs[2])
        lifted = node("ShaderNodeMath", operation="MULTIPLY")
        L.new(bumps, lifted.inputs[0])
        lifted.inputs[1].default_value = 2.5
        L.new(lifted.outputs[0], over.inputs[3])
        n = over
    bump = node("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 1.0, max(depth, width * .02 if rust or wear else 0, .0016 if moss else 0)
    L.new(n.outputs[0], bump.inputs["Height"])

    shiny = maths("ADD", rough, maths("MULTIPLY", ramp(blotch, .3, .7), .04)) if look in GLASS else maths("ADD", rough - .10, maths("MULTIPLY", ramp(blotch, .3, .7), .20))
    if painted:
        shiny = mix(painted, shiny, (.68,) * 3 + (1.0,))
    shiny = mix(worn, shiny, (.38,) * 3 + (1.0,)) if look in ("paint", "steel", "gunmetal") else shiny
    shiny = mix(maths("ADD", grime, mud) if look not in GLASS else film, shiny, (.95,) * 3 + (1.0,))
    for s in settled:
        shiny = mix(s, shiny, (.96,) * 3 + (1.0,))
    if rust:
        shiny = mix(halo, shiny, (.95,) * 3 + (1.0,))
    # what is metal: the bare sheet, less what covers it
    shown = 1.0 if look in METALS else maths("MULTIPLY", worn, 1.0) if look == "paint" else 0.0
    if metal and shown:
        cover = maths("ADD", grime, mud)
        if painted and look in METALS:                  # paint on bare steel hides it, unless worn
            cover = maths("MAXIMUM", cover, maths("MULTIPLY", painted, maths("SUBTRACT", 1.0, worn)))
        if rust:
            cover = maths("MAXIMUM", cover, maths("MAXIMUM", core, maths("MULTIPLY", halo, .8)))
        for s in settled:
            cover = maths("MAXIMUM", cover, s)
        shown = maths("MULTIPLY", shown, maths("SUBTRACT", 1.0, cover))
    # recesses: only what the light of the sky does not reach, so softer and wider than the dirt
    shade = maths("ADD", .3, maths("MULTIPLY", maths("POWER", open_(reach), 1.2), .7))          # light bounces into the narrowest gap: at 0, a side in the shade is a black hole in the game
    lit_by = glow                                        # what covers a lamp dims it
    for s in [grime, mud, *settled] if glow else ():
        lit_by = maths("MULTIPLY", lit_by, maths("SUBTRACT", 1.0, maths("MULTIPLY", s, .85)))
    out = node("ShaderNodeOutputMaterial")
    for which, value in (("color", tone), ("rough", shiny), ("metal", shown if metal else 0.0), ("ao", shade), ("glow", lit_by), ("mask", solid)):
        e = node("ShaderNodeEmission")
        put(e.inputs[0], (value,) * 3 + (1.0,) if isinstance(value, float) else value)
        m[which] = e.name
    d = node("ShaderNodeBsdfDiffuse")
    L.new(bump.outputs[0], d.inputs["Normal"])
    m["normal"] = d.name
    L.new(N[m["color"]].outputs[0], out.inputs[0])
    return m


def show(m, which):
    t = m.node_tree
    t.links.new(t.nodes[m[which]].outputs[0], next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
