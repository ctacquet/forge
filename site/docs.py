"""Copies the guide of AGENTS.md to the site as plain text (docs.md), the one of ANIMALS.md (animals.md), and both again with the example recipes (llms-full.txt). Run after changing any of them."""
from pathlib import Path

FORGE = Path(__file__).resolve().parents[1]
PUBLIC = FORGE / "site" / "public"
guide = (FORGE / "AGENTS.md").read_text(encoding="utf-8")
recipes = [f"## recipes/{p.name}\n\n```python\n{p.read_text(encoding='utf-8')}```\n" for p in sorted((FORGE / "recipes").glob("*.py"))]
recipes += [f"## scenes/{p.name}\n\n```python\n{p.read_text(encoding='utf-8')}```\n" for p in sorted((FORGE / "scenes").glob("*.py"))]
animals = (FORGE / "ANIMALS.md").read_text(encoding="utf-8")
(PUBLIC / "docs.md").write_text(guide, encoding="utf-8", newline="\n")
(PUBLIC / "animals.md").write_text(animals, encoding="utf-8", newline="\n")
(PUBLIC / "llms-full.txt").write_text(guide + "\n" + animals + "\n# Complete recipes\n\n" + "\n".join(recipes), encoding="utf-8", newline="\n")
