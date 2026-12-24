"""The s&box project LaForge works for: its settings (laforge.json), its recipes, its surfaces."""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# what s&box knows; any other name silently becomes "default" (its game/**/*.surface, 24/12/2026)
SURFACES = {"cardboard", "ceramic", "default", "dirt", "fabric", "flesh", "glass", "grass", "metal", "metal.sheet", "plastic", "plastic.sheet",
            "rubber", "wood", "wood.sheet"}


def load(path):
    spec = importlib.util.spec_from_file_location("recipe_" + Path(path).stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Project:
    """root: the folder of a .sbproj, or None (then only `look` and `make --out` work). config: a laforge.json kept elsewhere."""

    def __init__(self, root=None, config=None):
        self.root = Path(root).resolve() if root else None
        if root and not any(self.root.glob("*.sbproj")):
            sys.exit(f"no .sbproj in {self.root}")
        self.assets = self.root and self.root / "Assets"
        path = Path(config).resolve() if config else self.root and self.root / "laforge.json"
        said = json.loads(path.read_text(encoding="utf-8")) if config or path and path.exists() else {}
        unknown = set(said) - {"folder", "prefix", "material", "recipes"}
        if unknown:
            sys.exit(f"{path}: unknown setting {', '.join(sorted(unknown))}")
        self.folder, self.prefix = said.get("folder", "models/props").strip("/"), said.get("prefix", "")
        self.material = path.parent / said["material"] if "material" in said else HERE / "templates" / "complex.vmat"
        self.sources = [HERE / "recipes"] + ([self.root / said.get("recipes", "laforge")] if self.root else [])
        self.work = (self.root or Path.cwd()) / ".laforge"      # pictures and quick looks: never in Assets

    @classmethod
    def find(cls, start, config=None):
        """The project around a folder."""
        start = Path(start).resolve()
        return cls(next((p for p in (start, *start.parents) if any(p.glob("*.sbproj"))), None), config)

    def recipes(self):
        """name -> file; a recipe of the project wins over the example of the same name."""
        return {p.stem: p for folder in self.sources for p in sorted(folder.glob("*.py"))}

    def recipe(self, name):
        """(file, module) of a recipe, its surface checked."""
        known = self.recipes()
        path = known.get(name) or known.get(name.removeprefix(self.prefix))
        if not path:
            sys.exit(f"no recipe {name}: {', '.join(known)}")
        module = load(path)
        surface = getattr(module, "SURFACE", "default")
        if surface not in SURFACES and not (self.assets and any(self.assets.rglob(surface + ".surface"))):
            sys.exit(f"{path.name}: s&box has no surface {surface}: {', '.join(sorted(SURFACES))}, or a .surface of the project")
        return path, module
