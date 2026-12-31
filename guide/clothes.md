# Clothes and gestures

The body stays the s&box one, read from the installed game: Forge sbox only writes the garment and the gestures. Read `recipes/field_jacket.py` before starting.

```python
b = f.person()                                       # first
sleeves = [b.across(f"arm_lower_{s}", f"hand_{s}", .92) for s in "LR"]
jacket = f.cloth("torso", "arms", "legs", cuts=[((0, 0, .84), (0, 0, -1)), *sleeves], gap=.012, name="jacket")
f.part(jacket, "cloth", "50543f", bone=b.bones, soft=.02)
b.gesture("wave", 2.4, [(0, {}), (.5, dict(right=(.2, -.3, 1.64), right_fist=0)), (2.4, {})])
```

- `f.cloth` cuts a garment out of the skin of the named zones, `gap` metres away from it. Each cut, (place, direction), removes what lies beyond. Take the next zone too and cut it straight, or the hem follows the skin.
- A gesture is a list of poses in time: the hand goes to a place in metres and the elbow bends by itself. `right_hand="point"` gives the hand its shape. **Read `help acting` first**: timing, weight, shapes. It plays on the upper body while the legs walk: `renderer.Animation.Parameters.Trigger( "b_wave" )` once, `Set( "b_wave", true )` again and again.
- It also writes a `.clothing` file and a `.prefab`, the dressed human.
- Never copy the body or any other file of the game into a repository or a site.
