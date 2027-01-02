"""`help WORD`: one topic of guide/, or one function with its arguments, so that nobody has to read the code or the whole guide (no Blender needed)."""
import ast
import difflib
from pathlib import Path

HERE = Path(__file__).resolve().parent
# file: {class: how a recipe reaches it}
CODE = {"kit.py": {"Kit": "f.", "Solid": "solid."}, "sketch.py": {"Sketch": "sketch."}, "person.py": {"Person": "person."}, "beast.py": {"Beast": "animal."}, "creature.py": {"Creature": "creature."}, "held.py": {"Held": "held."},
        "scene.py": {"Scene": "s."}}
INNER = {"bm", "leaks", "repair", "volume", "corners", "area", "filled", "limits", "arm", "posed", "zone", "stand", "step", "surface", "tumble", "gait",
         "id", "part", "teeth", "fill", "earth", "renewed", "weather", "text", "write", "played", "carries"}      # not for recipes; `part` of a scene only
ONLY = {"Creature": {"bone", "leg", "arm", "tail", "wheel", "piston", "part", "hull", "long", "hang", "idle", "walk", "run", "gait", "jump", "act", "attack", "hurt", "death", "play", "moves"},
        "Held": {"fire", "reload", "swing", "use", "action"}}      # what a recipe uses of it


def topics():
    return {p.stem: p for p in [*sorted((HERE / "guide").glob("*.md"))]} | {"animals": HERE / "ANIMALS.md"}


def functions():
    """name -> [(how it is written, what it does)]"""
    made = {}
    for file, classes in CODE.items():
        for c in ast.parse((HERE / file).read_text(encoding="utf-8")).body:
            if not isinstance(c, ast.ClassDef) or c.name not in classes:
                continue
            for d in c.body:
                if not isinstance(d, ast.FunctionDef) or d.name[0] == "_" or (d.name not in ONLY[c.name] if c.name in ONLY else d.name in INNER and (c.name, d.name) != ("Kit", "part")):
                    continue
                d.args.args = d.args.args[1:]
                said = " ".join((ast.get_docstring(d) or "").split())
                made.setdefault(d.name, []).append((f"{classes[c.name]}{d.name}({ast.unparse(d.args)})", said))
    return made


def signature(name):
    """How the functions of that name are written, or None."""
    return "; ".join(how for how, _ in functions().get(name, ())) or None


def near(name, known):
    """The nearest name, for a typing mistake."""
    return next(iter(difflib.get_close_matches(name, known, 1, .6)), None)


def explain(word=""):
    """What `help` prints, or None when nothing fits."""
    word = word.strip().removeprefix("f.").split("(")[0].strip().lower()
    all_, known = topics(), functions()
    if not word:
        return "topics: " + ", ".join(all_) + "\nfunctions: " + ", ".join(sorted(known))
    if word in all_:
        return all_[word].read_text(encoding="utf-8").strip()
    if word in known:
        return "\n".join(how + (f"\n    {said}" if said else "") for how, said in known[word])
    lines = [f"{n}: {line.strip()}" for n, p in {"guide": HERE / "AGENTS.md", **all_}.items() for line in p.read_text(encoding="utf-8").splitlines() if word in line.lower()]
    if lines:
        return "\n".join(lines[:6])
    like = near(word, [*all_, *known])
    return f"nothing about {word}" + (f"; {like}?\n{explain(like)}" if like else "; `help` alone lists the words")
