# Pictures and films to show a model

For a site, a store page, an icon, a trailer. The pictures of `look` and `make` are for checking; these are for showing. They are drawn from the finished files, so the model needs no recipe: `make` it first, or name any model of the project.

```
python ../forge render chest                              1920x1080, light studio: .forge/renders/chest-studio.png
python ../forge render chest --set dark --quality draft   small and fast, to choose the view and the set
python ../forge render chest --film turn                  a full turn in 6 s that loops, .mp4
python ../forge render chest --film open,close            its movements, one after the other
python ../forge render chest --film turn --frames 60:90   frames 60 to 90 only, as a film of their own
python ../forge render lantern chest jerrycan:rusty       side by side, from left to right
python ../forge render chest --set clear --size 512x512   no background: an icon, .png (a film: .webm)
python ../forge render path/to/model.vmdl                 also .glb, .gltf, .fbx, .obj, which can only turn
```

| Option | Says |
|---|---|
| `--set` | `studio` (light grey), `dark` (black, lit from behind), `day`, `dusk` (outside, on bare ground), `clear` (transparent) |
| `--film` | `turn`, or movements of the model by name; a wrong name prints the list |
| `--quality` | `draft` (half the size, rough), `good`, `best` (four times slower: a printed or very large picture) |
| `--view` | `hero` (three quarters), `front`, `back`, `left`, `right`, `top`, or two angles in degrees, round and up: `--view=-38,14` |
| `--pose` | turns the model first, degrees about x, y and z: `--pose=0,90,0` stands up a weapon that lies flat |
| `--size`, `--zoom` | `1920x1080`, up to 8192; `--zoom 1.3` comes nearer and may cut the model |
| `--fps`, `--seconds` | 30 by default; the length of a turn, or about how long a movement that loops goes on |
| `--frames` | with `--film`: the first and the last one to draw, counted from 1; `60:` goes on to the end |
| `--skin` | another set of materials of the `.vmdl` |
| `--out`, `--cpu` | another folder; not the graphics card |

- **Always start with `--quality draft`** and open the picture. Films last: a film is as many pictures as it has frames, 180 for a turn.
- **Time**: it uses the graphics card when Blender finds one, and says which. At 1920x1080, `good`: 5 s a picture and 2 s a frame on an RTX 4080 SUPER. On a processor alone a picture takes minutes and a film hours: warn the person first. A film that was stopped goes on from its last frame when the same command is given again.
- **Before a long film**, draw a second of it at the final quality with `--frames`, where the most happens, and look. Nothing is lost: the whole film, asked for with the same options, takes the frames already drawn.
- Light, shadows and camera follow the size of the model: a cup and a truck are lit alike. Films have motion blur.
- The lamp of a model with `f.light` lights the picture too.
- A material whose shader is not one of s&box is drawn from its colour, relief, roughness and metal pictures; its own effects are not. A picture that is missing is a warning.
- Far versions, and the wind in plants, are not drawn.
