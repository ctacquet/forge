# Weapons, tools and what a hand holds

One recipe makes the object, both hands on it, its movements in the first person, and how others see it carried. The arms and the body stay s&box's: read in the installed game, never copied. s&box must be installed (`"game"` in `forge.json` when it is not found).

Draw the object **as it is held**: x forward (the barrel, the edge of an axe), z up (the handle), life size. Then, after all the parts:

```python
h = f.held("pistol", grip=(-.0395, 0, .0985), trigger=(.041, 0, .083), muzzle=(.16, 0, .122), eject=(.05, -.012, .127), sight=(-.036, 0, .140))
h.fire(slide="slide", back=.034, hammer=("hammer", -38), trigger=("trigger", 12))      # names of bones, metres, degrees
h.reload("magazine", way=(-.21, 0, -1), out=.13, seconds=1.8)
```

- Kinds: `pistol smg rifle shotgun melee melee_two_handed item`.
- `grip`: for a gun, the hollow between thumb and index, at the top of the back of the handle. For the others, the middle of the handle, in the fist.
- `trigger`: its front, for the index. `sight`: the top of the rear sight, brought before the eye by attack2. `muzzle`, `eject`: the flash and the cases.
- `left=(x, y, z)`: under the fore-end; needed by smg, rifle and shotgun. `left=False`: one hand.
- A `pistol` is held in both hands unless `left=False`: the fingers of the left wrap those of the right, and both thumbs lie along its left side, pointing ahead. Keep that side clear under the slide.
- What moves by itself is a bone with `apart=True`: slide, hammer, trigger, magazine. The magazine's bone needs `tip=` at its foot: the left hand takes it there.
- The fingers close until they touch the object. Forge finds their angles: move the grip, not the fingers. On a sloping stock the hand leans by itself; its top must be 3 cm under the line of sight, or the hand hides it when aiming (a warning says so).

| Movement | Does |
|---|---|
| `h.fire(slide=, back=, hammer=, trigger=, pump=, seconds=)` | a shot, the same aimed, and the click of an empty gun; `pump=("pump", .08)`: the left hand works the fore-end |
| `h.reload("magazine", way=, out=, seconds=)` | the left hand takes it out and brings another |
| `h.swing(seconds=, hit=)` | a blow from the right, then one from the left; `hit`: when it lands |
| `h.use(mouth=, seconds=, tip=, moves=)` | brought to the mouth and tipped; `moves`: a cap that opens |
| `h.action("inspect", 2, [(0, {}), (.5, dict(rot=(0, 0, 40))), (2, {})])` | your own, played by `b_inspect` |

Idle, deploy, holster, sprint and aim are always there. A key of `action` may say `move`, `rot`, `left`, `left_rot`, `left_open`, `right`, `right_open`, `squeeze`, `parts={bone: (degrees, metres)}`.

- Seen thirty centimetres from the eye: `DENSITY = 3200` to `5000`, `WEAR_WIDTH = .0015`, bevels of .5 to 2 mm, 5,000 to 10,000 triangles.
- **Open `.forge/NAME_held.png`**: in the first person, aimed or striking, both sides of the hand, and a body carrying it. Then `NAME_clips.png` and `NAME_CLIP.gif`. Usual suspects: a finger through the object, a hand too low, an object that fills the view (`view=(x, y, z)`, the grip from the eye; `tilt=`).
- Written: `NAME.vmdl` (on the ground, and in the hand of others), `NAME_v.*` (the first person), `NAME_vm.prefab`, `NAME_wm.prefab`, and `NAME.prefab`, the one to use. `Code/ForgeHeld.cs` is put once in the project: it is yours to change.
- To try it: `s.player(0, 0, third=False, holds=("service_pistol", "hatchet"))` in a scene (`help scenes`).
- In the game: `NAME.prefab` in `StartingItems` of a `BaseInventoryComponent` on the player. Damage, ammunition and rate are on the prefab; for a flask, `ForgeHeld.OnUsed` is called at the sip. The keys 1 to 9 change objects (`SlotKeys`). It drives `b_attack`, `b_reload`, `b_sprint` and `ironsights` by itself.
- Known limit: with a high sun behind the player, the shadow of the body falls on the hand and the object. No setting removes it and keeps the shadow on the ground.
- Sounds are not made: give `AttackSound` and the others on the prefab.
- Examples: `recipes/service_pistol.py`, `recipes/hatchet.py`, `recipes/canteen.py`.
