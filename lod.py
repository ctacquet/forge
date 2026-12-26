"""The far versions of a model: lighter ones that s&box puts in its place, once nobody can see the difference.

s&box picks one by the distance to the CENTRE of the object, whatever its size: it compares switch_threshold with 50 / (the pixels a ball
of 1 inch would cover there). Left to choose (0), ModelDoc changes 1 to 5 m away: the colours of small parts go, then the parts themselves,
before the eyes of the player. Its largest error is a share of the model too: 8 % of a building is a wall.
So both are written here from the size of the model: metres counted from its surface, and an error in metres.
"""
import math
import re

INCH = 39.37
PER_METRE = 100 * INCH / 1920                            # of switch_threshold, on a screen 1920 wide that shows 90 degrees
LEVELS = ((40.0, .02), (120.0, .03))                     # (metres from the surface, metres the shape may move): at most half a pixel. Over 3 cm, boards 2 cm thick twist and let the dark through
GRASS = ((12.0, .006), (24.0, .012))                     # by the thousand, and hidden at 30 m: sooner, for the same half pixel
MOST = .08                                               # of the size of the model: a small one keeps its shape
GROUP = re.compile(r'\t\t\t\t\t\{\n\t\t\t\t\t\t_class = "LODGroup"\n.*?\n\t\t\t\t\t\},\n', re.S)


def auto(prune=True):
    """The versions ModelDoc makes itself. prune: the last one loses its smallest loose parts. The seams of the texture may move, or nothing gets lighter."""
    return "".join(f'''					{{
						_class = "LODGroup"
						switch_threshold = 0.0
						auto_simplify_mode = 1
						auto_reduction = 0.5
						auto_max_error = 0.02
						auto_lock_border_vertices = false
						auto_permissive_simplification = true
						auto_protect_uv_seams = false
						auto_prune_isolated_components = {str(last).lower()}
						meshes = [  ]
					}},
''' for last in (False, prune))


def fitted(text, size, levels=LEVELS):
    """A .vmdl whose far versions, made by ModelDoc or by Forge, start where they are not seen. size: of the model, in metres, along its axes."""
    if len(GROUP.findall(text)) != len(levels) + 1 or not max(size):      # always whole, or not from Forge
        return text
    radius, n = math.hypot(*size) / 2, iter(range(len(levels) + 1))

    def group(found):
        said, i = found.group(0), next(n)
        if not i:
            return said
        metres, error = levels[i - 1]
        said = re.sub(r"switch_threshold = [\d.]+", f"switch_threshold = {(radius + metres) * PER_METRE:.1f}", said)
        said = re.sub(r"auto_max_error = [\d.]+", f"auto_max_error = {min(error / max(size), MOST):.6f}", said)
        return said.replace("auto_protect_uv_seams = true", "auto_protect_uv_seams = false")
    return GROUP.sub(group, text)
