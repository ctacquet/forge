# A place to walk in

`make` the props first, then `python ../forge scene NAME`: it writes a playable `.scene` from `forge/scenes/NAME.py`.

```python
"""A camp in the rain."""


def scene(s):
    s.ground(size=70, hills=1.1, flat=[(0, 0, 4.6)])     # metres; flat: places kept level
    s.sky("sunrise")                                     # day, overcast, sunrise, night
    s.put("chest", 1.9, -.4, turn=200, clear=(.60, .95))   # clear: no grass through the bottom of the open chest
    s.grass(per_m2=9)
    s.rain(.5)                                           # or s.snow()
    s.player(-4.5, -3, turn=35)
    s.camera(-6.9, -6.2, up=1.7, look=(-.8, 1.0, .8))
```

`s.build("cabin", plan, x, y)` puts up a building from its plan: `help building`.

Heights are above the ground, so nothing floats on a slope. Full example: `scenes/clearing.py`. Only `sunrise` has been looked at in s&box so far.
