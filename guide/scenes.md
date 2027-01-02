# A place to walk in

`make` the props first, then `python ../forge scene NAME`: it writes a playable `.scene` from `forge/scenes/NAME.py`.

```python
"""A camp beside a path, in a wood."""


def scene(s):
    s.ground(size=90, hills=.9, rim=7, flat=[(6, 3, 4)],                # metres; flat: places kept level
             photos=dict(open="Grass004", shade="forrest_ground_03", path="forest_ground_05", rock="mossy_rock"),
             paths=[[(-42, -14), (-9, -1), (17, 4), (43, 20)]])         # worn into the ground, nothing grows on them
    s.sky("kloofendal_48d_partly_cloudy_puresky")                       # a photographed one, or day, overcast, sunrise, night
    s.put("chest", 7.9, 3.2, turn=200, clear=(.60, .95))                # clear: no grass through the bottom of the open chest
    s.put("campfire", 3, 1, worn=1.9)                                   # worn: bare earth left by feet, this many metres from its middle; on a photographed ground
    s.put("lantern", 7.9, 3.2, on="chest")                             # on: laid on what is already put, until they touch; never guess a height. up=-.03 drives it in
    s.wood([("fir", 3), ("leafy_tree", 2)], gap=3.6, share=.6)
    s.strew([("mossy_rock", 1)], .4, gap=2.5, solid=True, sink=.18)     # how many on 100 square metres
    s.strew("wild_fern", 22, "shade", gap=.8)
    s.strew("wild_tuft", 60, "open", gap=.3, shadows=False)
    s.grass(per_m2=16, tall=.17, blades=42)
    s.player(-16, -6, turn=25)
    s.camera(-13, -4.6, up=1.65, look=(4, .5, 1.3))
```

- **Photographs**: `python ../forge fetch "forest ground"` searches Poly Haven and ambientCG, `fetch NAME [NAME ...]` brings surfaces, skies and models into `forge/ref/`, all free of any right (CC0), checked on arrival. Ask the person before bringing more than a few hundred MB.
- **The ground** wears up to four of them: `open` in the glades, `shade` under the trees, `path`, `rock` where it is steep. `("NAME", "b39c80")` darkens one, and the grass follows: under trees a pale floor looks wrong, and a lawn as bright as its photograph looks like plastic. Without `photos` it is painted.
- **A wood** has glades, an edge, young trees in front of old ones, and species that keep together. Call it after `put`, `flat` and `paths`, which it leaves alone, and before `strew`, which reads its shade: `shade`, `edge`, `open`, `damp` (hollows), `dry`, `path` (stones lying on it), `verge` (beside it) or `any`.
- **Each kind where it likes to live**: a third word in the list, for `wood` as for `strew`: `s.wood([("fir_old", 3, "damp"), ("leafy_tree_oak", 2, "dry"), ("leafy_tree_birch", 2, "edge")])`. Elsewhere it is rare. Four or five kinds, of three ages: with two, one sees the same tree everywhere.
- **Nature, in the right order**: big rocks and dead wood first (`solid=True`, few, sunk in the ground), then bushes at the edge, ferns in the shade, tufts in the open, and the short grass last. Three sizes of everything, in patches, with bare places left: it is the gaps that look real.
- What is strewn by the hundred stays light: under 3000 triangles each, `shadows=False` for what is ankle high.
- `s.build("cabin", plan, x, y)` puts up a building from its plan: `help building`. `s.rain(.5)` or `s.snow()`.
- Heights are above the ground, so nothing floats on a slope. With a photographed sky, the sun of the scene stands where it is in the picture.
- **Things explain each other.** A chest, a crate and a barrel on a lawn are a list; a block with its axe, split wood stacked by the wall, a bench turned to the fire are someone's evening. Decide who lives there and what they did an hour ago, then place by it: nothing stands alone, nothing is square to the world.
- **The hour decides the look.** A low sun (15 to 30 degrees: a late afternoon or morning sky) gives long shadows, warm edges and depth; noon is flat. Stand with the sun to the side, never behind you.
- Give the eye somewhere to go: a path that turns, something lit at its end, a dark mass beside the camera.

Full example: `scenes/clearing.py`. For a photographed one, the calls of this page in this order.
