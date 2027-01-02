# Characters of any skeleton

A robot, a drone on wheels, a machine with six legs: anything that is not the human of s&box (`help clothes`) nor a four-legged animal (`help animals`).
You say where its joints are and hang parts on them. Forge works out its walk, run, jump, blow, flinch and falls, and writes a player prefab.
Examples: `recipes/robot.py` (two legs, arms, pistons), `recipes/crawler.py` (six legs, one arm, an antenna). Read the nearer one.

```python
c = f.creature((0, 0, .98))                                  # the place of its body bone, metres, x ahead
c.bone("chest", (0, 0, 1.12), tip=(0, 0, 1.5))               # chest, neck and head are known by the ready-made movements
c.bone("head", (0, 0, 1.62), "chest", tip=(0, 0, 1.85))
c.leg("leg", [(0, .14, .95), (.05, .16, .52), (-.05, .16, .12), (0, .16, 0)], toe=.18, heel=.1)      # hip, knee, ankle, sole
c.arm("arm", [(0, .28, 1.45), (-.04, .36, 1.15), (.06, .38, .88), (.08, .38, .72)])                  # shoulder, elbow, wrist, fingers
c.part(c.hang(f.box(.12, .10, c.long("leg_1"), at=(0, 0, -c.long("leg_1"))).bevel(.01), "leg_1"), "paint", "c98a1b", bone="leg_1", name="thigh")
c.hull(f.box(.4, .5, .5, at=(0, 0, 1.1)), bone="chest")      # what shots hit
c.act("greet", 2, [(0, {}), (.5, dict(arm_r=(.15, -.45, 1.75), arm_r_point=(0, 0, 1))), (2, {})])
c.moves(walk=1.25, run=3.4)                                  # last: it falls on its parts
```

- **Left and right**: say the left only (y above 0); the right is its mirror. Parts on `leg_1` go on both. `both=True` for two parts on a single bone (ears), `pair=False` for one thing off the middle.
- **Limbs**: as many legs as you like, with as many joints. A leg must be a little bent at rest: that says which way it folds. `foot=False` for a leg that ends in a point.
- **Also**: `c.wheel(name, at, r)`, `c.tail(name, points)` (antenna, cable, tentacle), `c.piston(name, foot=(bone, place), head=(bone, place))`, whose bones are `name_a` and `name_b`. `look` warns when its rod leaves the tube in a movement: make the tube longer or move its ends.
- **`c.hang(solid, bone)`** lays a part drawn hanging down from (0, 0, 0) along its bone.
- **`c.act(name, seconds, keys)`**: a movement of its own. An arm takes the place of its wrist, a bone takes degrees, a leg takes metres. What a key does not say is at rest there. `hit=`: the second when a blow lands. Call it "attack" or "hurt" to replace the ready-made blow or flinch. **Read `help acting` first**: what makes a movement live.
- **`machine=False`** in `f.creature`: something alive, softer, which breathes.
- Not walking right? `c.walk(speed, reach=, lift=, lean=)`, `c.run`, `c.gait` one by one instead of `c.moves`; then `c.hurt()`, `c.death()` and `c.play()`.
- A creature that is alive starts from pictures of it, as animals do: `help animals`. Never from memory.

## Look

`look NAME` films each movement in `.forge/NAME_clips.png`. Read the warnings first: they say which part goes into which, in which clip and when. Then look at the feet, and at the end of both falls. The backward and sideways gaits are filmed by `make` only, the diagonal ones never.

## In the game

- `NAME_player.prefab` is a player: put it in the scene and press play. In a Forge scene: `s.player(0, 0, body="NAME")`.
- The PlayerController of s&box says by itself how it goes and where it looks. The rest is yours: `Renderer.Animation.Parameters.Trigger( "b_attack" );`, `b_hurt` when it is hit (it flinches while its legs go on), `b_greet` or any other `act`.
- `Set( "b_dead", true )` makes it fall where it stands, `b_dead_run` at a run. The ground is taken as flat. Cut the controls then (`UseInputControls = false`): the PlayerController would go on moving it. After a fall at a run the body lies up to 2 m ahead of its collider.
- For a creature that you move yourself, use `NAME.prefab` and set `move_x` (ahead) and `move_y` (to the right), in inches per second.
