"""The s&box project Forge sbox works for: its settings (forge.json), its recipes, its surfaces."""
import ast
import datetime
import importlib.util
import inspect
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# what s&box knows; any other name silently becomes "default" (its game/**/*.surface, 24/12/2026)
SURFACES = {"cardboard", "ceramic", "default", "dirt", "fabric", "flesh", "glass", "grass", "metal", "metal.sheet", "plastic", "plastic.sheet",
            "rubber", "wood", "wood.sheet"}


# `render`: its sets, and how finely it draws
SETS = ("studio", "dark", "day", "dusk", "clear")
QUALITY = {"draft": dict(samples=32, noise=.1, bounces=4, scale=.5), "good": dict(samples=256, noise=.02, bounces=8, scale=1),
           "best": dict(samples=1024, noise=.006, bounces=12, scale=1)}


RULES = """# Rules learnt from corrections

One line per correction the person made, written as what to do next time. Read before each new object: `rule` prints them, and so does the first `look` of an object.
"""


MODELS = {"h3.5": "v3.5-20261108", "h3.1": "v3.1-20260211"}      # Tripo's models by the name people say, the first one unless they choose


def tripo(answer=None, file=None):
    """Whether the person at this computer uses Tripo with Forge sbox: "yes", "no", or None when nobody asked yet. answer: "yes", "no", "forget",
    or the model they want ("h3.5", "h3.1"), which is also a yes: see `tripo_model`.
    Kept in their own folder: it is about their subscription, not about a project, and other people who work on it have their own answer."""
    file = Path(file or Path.home() / ".forge-sbox.json")
    try:
        said = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        said = {}
    if answer:
        said.pop("tripo", None)
        if answer == "forget":
            said.pop("tripo_model", None)
        elif answer in MODELS:
            said["tripo"], said["tripo_model"] = "yes", answer
        else:
            said["tripo"] = answer
        file.write_text(json.dumps(said, indent=2) + "\n", encoding="utf-8")
    return said.get("tripo") if said.get("tripo") in ("yes", "no") else None


def tripo_model(file=None):
    """The Tripo model to ask for: the one this person chose, else the first of MODELS."""
    try:
        chosen = json.loads(Path(file or Path.home() / ".forge-sbox.json").read_text(encoding="utf-8")).get("tripo_model")
    except (OSError, ValueError):
        chosen = None
    return chosen if chosen in MODELS else next(iter(MODELS))


def skintokens(answer=None, folder=None, file=None):
    """The folder of SkinTokens on this computer, "no", or None when nobody asked yet. answer: "yes" with its folder, "no" or "forget".
    Kept beside the answer about Tripo: it is about a graphics card and a disk, not about a project."""
    file = Path(file or Path.home() / ".forge-sbox.json")
    try:
        said = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        said = {}
    if answer:
        said.pop("skintokens", None)
        if answer != "forget":
            said["skintokens"] = "no" if answer == "no" else str(folder)
        file.write_text(json.dumps(said, indent=2) + "\n", encoding="utf-8")
    kept = said.get("skintokens")
    return kept if isinstance(kept, str) and kept else None


def load(path):
    spec = importlib.util.spec_from_file_location("recipe_" + Path(path).stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def variant_names(path):
    """The names in the VARIANTS of a recipe, read without running it; none when it cannot be read."""
    try:
        body = ast.parse(Path(path).read_text(encoding="utf-8")).body
    except SyntaxError:
        return []
    for step in body:
        if isinstance(step, ast.Assign) and any(getattr(t, "id", None) == "VARIANTS" for t in step.targets):
            if isinstance(step.value, ast.Dict):
                return [k.value for k in step.value.keys if isinstance(k, ast.Constant)]
            if isinstance(step.value, ast.Call):
                return [k.arg for k in step.value.keywords if k.arg]
    return []


def variant(module, name, which=None):
    """(what `make` is given, the settings) of a recipe or of one of its VARIANTS: small letters go to `make`, capitals replace a setting."""
    how = {k: v for k, v in vars(module).items() if k.isupper()}
    variants = how.pop("VARIANTS", {})
    if which is None:
        return {}, how
    if which not in variants:
        sys.exit(f"{name} has no variant {which}: {', '.join(variants) or 'it has none (VARIANTS)'}")
    said = variants[which]
    values = {k: v for k, v in said.items() if not k.isupper()}
    unknown = set(values) - set(list(inspect.signature(module.make).parameters)[1:])
    if unknown:
        sys.exit(f"{name}:{which}: make() takes no {', '.join(sorted(unknown))}")
    return values, {**how, **{k: v for k, v in said.items() if k.isupper()}}


def settle(made, folder):
    """Puts what was made in its folder of Assets, all at once. A file that did not change is left alone, so that s&box does not compile it again; one that it is reading is waited for."""
    for new in sorted(p for p in made.rglob("*") if p.is_file()):
        old = folder / new.relative_to(made)
        if old.exists() and old.stat().st_size == new.stat().st_size and old.read_bytes() == new.read_bytes():
            continue
        old.parent.mkdir(parents=True, exist_ok=True)
        for left in range(120, -1, -1):
            try:
                shutil.copyfile(new, old)
                break
            except PermissionError:
                if not left:
                    raise
                time.sleep(.5)


class Project:
    """root: the folder of a .sbproj, or None (then only `look` and `make --out` work). config: a forge.json kept elsewhere."""

    def __init__(self, root=None, config=None):
        self.root = Path(root).resolve() if root else None
        if root and not any(self.root.glob("*.sbproj")):
            sys.exit(f"no .sbproj in {self.root}")
        self.assets = self.root and self.root / "Assets"
        path = Path(config).resolve() if config else self.root and self.root / "forge.json"
        said = json.loads(path.read_text(encoding="utf-8")) if config or path and path.exists() else {}
        unknown = set(said) - {"folder", "prefix", "material", "recipes", "metal", "game"}
        if unknown:
            sys.exit(f"{path}: unknown setting {', '.join(sorted(unknown))}")
        self.folder, self.prefix = said.get("folder", "models/props").strip("/"), said.get("prefix", "")
        self.material = path.parent / said["material"] if "material" in said else HERE / "templates" / "complex.vmat"
        self.metal, self.game = said.get("metal", True), said.get("game")
        self.sources = [HERE / "recipes"] + ([self.root / said.get("recipes", "forge")] if self.root else [])
        self.ref = self.sources[-1] / "ref"                   # pictures and models from elsewhere
        self.work = (self.root or Path.cwd()) / ".forge"      # pictures and quick looks: never in Assets

    @classmethod
    def find(cls, start, config=None):
        """The project around a folder."""
        start = Path(start).resolve()
        return cls(next((p for p in (start, *start.parents) if any(p.glob("*.sbproj"))), None), config)

    def rule_files(self):
        """The corrections to respect: those for every project, then this one's."""
        return [folder / "RULES.md" for folder in self.sources[1:] + [HERE]][::-1]

    def rules(self):
        """The recorded corrections, one per line."""
        return [line for p in self.rule_files() if p.exists() for line in p.read_text(encoding="utf-8").splitlines() if line.startswith("- ")]

    def add_rule(self, text, here=False):
        """Records a correction, for every project or for this one."""
        if here and not self.root:
            sys.exit("no s&box project here: without --here the rule is for every project")
        path = self.rule_files()[1 if here else 0]
        path.parent.mkdir(parents=True, exist_ok=True)
        was = path.read_text(encoding="utf-8").rstrip() if path.exists() else RULES
        path.write_text(f"{was}\n- {' '.join(text.split())} ({datetime.date.today():%d/%m/%Y})\n", encoding="utf-8", newline="\n")
        return path

    def recipes(self):
        """name -> file; a recipe of the project wins over the example of the same name."""
        return {p.stem: p for folder in self.sources for p in sorted(folder.glob("*.py"))}

    def alone(self, name):
        """Stops when another recipe or variant writes the same model as `box` or `box:red`: one would replace the other without a word.
        A recipe of the project may take the name of an example's variant: it wins, as it does over an example of its own name."""
        known = self.recipes()
        recipe, _, which = name.partition(":")
        recipe = recipe if recipe in known else recipe.removeprefix(self.prefix)
        if recipe not in known:
            return                                       # `recipe` says so better
        target, example = f"{recipe}_{which}" if which else recipe, known[recipe].parent == HERE / "recipes"
        for other, path in known.items():
            if not example and path.parent == HERE / "recipes":
                continue
            twins = [other] + [f"{other}:{v}" for v in variant_names(path)]
            for twin in twins:
                if twin.replace(":", "_", 1).lower() == target.lower() and twin != (f"{recipe}:{which}" if which else recipe):      # Windows does not tell A from a
                    sys.exit(f"FAIL {name}: {twin} writes the same model, {self.prefix}{target}, and one would replace the other: rename one of the two")

    def recipe(self, name):
        """(file, module) of a recipe, its surface checked."""
        known = self.recipes()
        path = known.get(name) or known.get(name.removeprefix(self.prefix))
        if not path:
            sys.exit(f"no recipe {name}: {', '.join(known)}")
        try:
            module = load(path)
        except SyntaxError as e:
            sys.exit(f"FAIL {name}: line {e.lineno}: {e.msg} [{(e.text or '').strip()}]")
        surface = getattr(module, "SURFACE", "default")
        if surface not in SURFACES and not (self.assets and any(self.assets.rglob(surface + ".surface"))):
            sys.exit(f"{path.name}: s&box has no surface {surface}: {', '.join(sorted(SURFACES))}, or a .surface of the project")
        return path, module
