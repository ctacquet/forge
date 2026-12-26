"""The example jerrycan, from new to wreck: the wear slider of the site blends these."""
from pathlib import Path

import common

can = common.load(Path(common.__file__).parent / "recipes" / "jerrycan.py")
SIZE, TRIS, SURFACE, DENSITY, CLOSE, make = can.SIZE, can.TRIS, can.SURFACE, can.DENSITY, can.CLOSE, can.make
VARIANTS = {"0": dict(wear=0, rust=0), "1": dict(wear=.35, rust=.25), "2": dict(wear=.65, rust=.6), "3": dict(wear=1, rust=1)}
