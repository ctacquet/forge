"""Wooden bowl of apples, each lying where it fell."""
SIZE = (.32, .32, .155)
TRIS = 6500
SURFACE = "wood"
DENSITY = 1400

APPLE = [(0, .009), (.004, .008), (.009, .0045), (.014, .0025), (.019, .003), (.025, .0075), (.031, .016), (.0355, .028), (.0375, .042), (.0355, .054), (.029, .063), (.020, .0665), (.011, .065), (.005, .060), (0, .056)]


def make(f, red="a3241e", green="93a03c"):
    r = f.random
    bowl = f.lathe([(0, 0), (.060, 0), (.064, .003), (.064, .008), (.095, .020), (.125, .040), (.147, .066), (.158, .092), (.16, .100), (.157, .1035), (.152, .101), (.139, .069), (.117, .046), (.088, .028), (.050, .017), (0, .014)], 40, name="bowl")
    f.part(bowl, "wood", "7a5232", wear=.4, dirt=.3, name="bowl", on="ground")
    apples, stems = [], []
    for i in range(9):
        apple = f.lathe(APPLE, 18, name="apple")
        stem = f.tube([(0, 0, .055), (.001, 0, .066), (.005, .001, .076)], .0011, 5)
        turn, a = (r.uniform(-60, 60), r.uniform(-60, 60), 0), i * 2.4
        for one in (apple, stem):
            one.rot(*turn).move(.05 * f.math.cos(a), .05 * f.math.sin(a), .11 + .08 * i)
        apples.append(apple.throw(carries=stem))             # the stem goes with its apple, and hits nothing
        stems.append(stem)
    f.drop(apples, on=bowl, friction=.8, bounce=.05, density=800)
    for i, apple in enumerate(apples):
        f.part(apple, "plastic", green if i % 4 == 1 else red, wear=0, dirt=.25, name="apple")
    f.part(stems, "wood", "4a3422", wear=0, name="stem", on="apple")
    f.hull(f.cyl(.10, .10, r2=.16, segs=12), f.cyl(.13, .05, at=(0, 0, .10), r2=.07, segs=10))
