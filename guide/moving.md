# Parts that move

```python
f.bone("lid", at=(-.286, 0, .36), apart=True)       # turns about this point; everything else follows "root", which stays still
f.part(stave, "wood", bone="lid")                    # the part follows the bone, and so does its collision: f.hull(shape, bone="lid")
f.clip("open", .9, {"lid": [(0, (0, 0, 0)), (.9, (0, -107, 0))]})      # seconds, then degrees about x, y, z
f.clip("close", .7, {"lid": [(0, (0, -107, 0)), (.7, (0, 0, 0))]})
f.toggle("b_open", on="open", off="close")           # or f.play("spin") for a clip that never stops
```

- `apart=True` for what uncovers an inside (lid, door, drawer): the faces hidden under it are kept, and painted as if it were open.
- To slide instead of turning: `{"drawer": dict(move=[(0, (0, 0, 0)), (1, (.3, 0, 0))])}`, in metres. `f.bone(name, at, parent="lid")` hangs a bone on another.
- `f.clip(..., loop=True)` must end where it starts: a jump is an error. A part that dips under the ground is a warning.
- Look at `.forge/NAME_clips.png` (six moments of each clip) and `.forge/NAME_CLIP.gif`.
- Put `NAME.prefab` in the scene. In the game: `Renderer.Animation.Parameters.Set( "b_open", true );`. The older `Renderer.Set( ... )` does nothing here.
- Things that fall or collapse: `help falling` works the clip out for you.
- Full example: `recipes/chest.py`.
