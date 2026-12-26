"""Builds the pages of the site, in English and in French, from site/pages/. Run it before every push that changes site/.

  python site/build.py            writes public/*.html, public/fr/*.html and sitemap.xml, and gives every file a new address when something changed
  python site/build.py --serve    the same, then shows the site on http://localhost:8000

A page is site/pages/NAME.html put inside layout.html. [[English||Français]] holds both languages, <section data-nav="..."> makes an entry of the bar "on this page".
Browsers keep the files of the site for hours: one stamp for all of them (?v=...), made from their content, changes their address. The pages themselves are always read afresh.
"""
import hashlib
import html
import http.server
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PUBLIC, PAGES = HERE / "public", HERE / "pages"
SITE = "https://forge.ctacquet.com"
LANGS = ("en", "fr")
# address, name in the bar, what one finds there, colour, picture
MAP = [
    ("props", ("Props", "Objets"), ("Crates, lanterns, chests that open, and how they age", "Caisses, lanternes, coffres qui s'ouvrent, et comment ils vieillissent"), "orange", "weapon_crate"),
    ("characters", ("Characters", "Personnages"), ("Robots, animals, clothes and gestures", "Robots, animaux, vêtements et gestes"), "lilac", "robot"),
    ("held", ("In hand", "En main"), ("Weapons, tools and flasks, with both hands on them", "Armes, outils et gourdes, avec les deux mains dessus"), "pink", "service_pistol"),
    ("places", ("Places", "Lieux"), ("Cabins from a plan, trees in the wind, whole scenes", "Cabanes d'après un plan, arbres au vent, scènes entières"), "peach", "cabin_whole"),
    ("tripo", ("Tripo", "Tripo"), ("Finished models made light, with a skeleton. Optional", "Des modèles tout faits, allégés et animés. En option"), "lime", "tripo-boar"),
    ("checks", ("Checks", "Contrôles"), ("What the tool finds wrong, and the photo as judge", "Ce que l'outil trouve à redire, et la photo comme juge"), "lilac", "jerrycan"),
    ("new", ("What's new", "Nouveautés"), ("Everything added, day by day", "Tout ce qui a été ajouté, jour après jour"), "pink", "lantern"),
    ("start", ("Get started", "Commencer"), ("One sentence for your AI, or four commands", "Une phrase pour ton IA, ou quatre commandes"), "orange", "water_pump"),
]


def spoken(text, lang):
    return re.sub(r"\[\[(.*?)\|\|(.*?)\]\]", lambda m: m[1 + LANGS.index(lang)], text, flags=re.S)


def address(name, lang):
    return ("/fr/" if lang == "fr" else "/") + ("" if name == "index" else name)


def picture(name):
    return f'<img src="/img/cut-{name}.webp" width="800" height="640" alt="" loading="lazy">'


def page(name, lang, layout):
    text = (PAGES / f"{name}.html").read_text(encoding="utf-8")
    head, body = re.match(r"<!--(.*?)-->\s*(.*)", text, re.S).groups()
    said = {k: spoken(v, lang) for k, v in json.loads(head).items()}
    i = LANGS.index(lang)
    link = lambda slug: f'href="{address(slug, lang)}"' + (' aria-current="page"' if slug == name else "")
    bar = "".join(f'<a {link(s)}{" class=go" if s == "start" else ""}>{n[i]}</a>' for s, n, *_ in MAP)
    menu = "".join(f'<li><a {link(s)}><b>{n[i]}</b><span>{about[i]}</span></a></li>' for s, n, about, *_ in MAP)
    parts = re.findall(r'<section id="([\w-]+)"[^>]*? data-nav="([^"]+)"', body)
    local = ""
    if len(parts) > 1:
        local = '<nav class="local" aria-label="[[On this page||Sur cette page]]"><div>' + "".join(f'<a href="#{a}">{b}</a>' for a, b in parts) + "</div></nav>"
    body = re.sub(r' data-nav="[^"]+"', "", body).replace("{{local}}", local)
    if "{{all}}" in body:
        body = body.replace("{{all}}", "".join(f'<a class="card" {link(s)} style="--c:var(--{colour})"><h3 class="big">{n[i]}</h3><p>{about[i]}</p>{picture(pic)}</a>' for s, n, about, colour, pic in MAP if s not in ("new", "start")))
    slugs = [s for s, *_ in MAP]
    after = ""
    if name in slugs and name != slugs[-1]:
        s, n, about, colour, pic = MAP[slugs.index(name) + 1]
        after = f'<a class="after" {link(s)} style="--c:var(--{colour})"><span>[[Next||Ensuite]]</span><b>{n[i]}</b><p>{about[i]}</p>{picture(pic)}</a>'
    for blank, value in dict(body=body, bar=bar, menu=menu, after=after, name=name, home=address("index", lang), here=address(name, lang), start=address("start", lang),
                             en=address(name, "en"), fr=address(name, "fr"), title=said["title"], about=said["about"], colour=said.get("colour", "#f4f1f8"),
                             script=f'<script type="module" src="/{name}.js"></script>' if (PUBLIC / f"{name}.js").exists() else '<script type="module" src="/common.js"></script>').items():
        layout = layout.replace("{{" + blank + "}}", value)
    made = spoken(layout, lang)
    if lang == "fr":                                     # inside a page, a link stays in its language
        made = re.sub(rf'(<a (?![^>]*data-lang)[^>]*?href=")/({"|".join(slugs)})(?=["#])', r"\1/fr/\2", made)
    if left := re.findall(r"\{\{\w+\}\}|\[\[|\]\]", made):
        sys.exit(f"{name} ({lang}): left over: {left[:3]}")
    return made


def stamp(pages):
    """Gives the files one address for this version, in the pages; scripts read it from <html data-v>."""
    made = {p for p in pages}
    files = [p for p in sorted(PUBLIC.rglob("*")) if p.is_file() and p not in made and p.suffix != ".html" and p.name != "sitemap.xml"]
    if node := shutil.which("node"):                     # one stray quote in a script stops the whole page
        for p in PUBLIC.glob("*.js"):
            subprocess.run([node, "--input-type=module", "--check"], input=p.read_bytes(), check=True)
    h = hashlib.sha256()
    for p in files:
        h.update(p.relative_to(PUBLIC).as_posix().encode() + p.read_bytes())
    v = h.hexdigest()[:10]
    scripts = {f"/{p.name}": f"/{p.name}?v={v}" for p in sorted(PUBLIC.glob("*.js"))}
    table = json.dumps({"imports": {"three": "/lib/three.module.min.js", **scripts}}, separators=(",", ":"))
    for path, s in pages.items():
        s = s.replace("{v}", v).replace("{imports}", table)
        s = re.sub(r'((?:href|src|poster)="/(?:[\w-]+\.(?:css|js|svg)|img/[\w.-]+))(?=["#])', rf"\1?v={v}", s)
        path.parent.mkdir(exist_ok=True)
        path.write_text(s, encoding="utf-8", newline="\n")
    return v


def checked(pages):
    """A link or a picture that leads nowhere is an error."""
    where = {"/" + p.relative_to(PUBLIC).as_posix().removesuffix("index.html").removesuffix(".html"): s for p, s in pages.items()}
    wrong = []
    for path, s in where.items():
        ids = re.findall(r'\bid="([^"]+)"', s)
        wrong += [f"{path}: two elements are called {i}" for i in {i for i in ids if ids.count(i) > 1}]
        for to in re.findall(r'(?:href|src|poster)="([/#][^"]*)"', s):
            file, _, part = html.unescape(to).partition("#")
            file = file.partition("?")[0]
            target = where.get(file or path)
            if target is None and not (PUBLIC / file[1:]).is_file():
                wrong.append(f"{path}: {to} does not exist")
            elif part and target is not None and f'id="{part}"' not in target:
                wrong.append(f"{path}: no part {to}")
    if wrong:
        sys.exit("\n".join(wrong))


class Clean(http.server.SimpleHTTPRequestHandler):
    """/props gives props.html, as the host of the site does."""
    def translate_path(self, path):
        p = Path(super().translate_path(path))
        return str(p.with_suffix(".html") if not p.exists() and p.with_suffix(".html").exists() else p)


def main():
    layout = (PAGES / "layout.html").read_text(encoding="utf-8")
    names = ["index", *(s for s, *_ in MAP)]
    pages = {PUBLIC / ("fr" if lang == "fr" else "") / f"{n}.html": page(n, lang, layout) for lang in LANGS for n in names}
    checked(pages)
    print(len(pages), "pages", stamp(pages))
    urls = "".join(f"<url><loc>{SITE}{address(n, lang)}</loc></url>" for n in names for lang in LANGS)
    (PUBLIC / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n', encoding="utf-8")
    if "--serve" in sys.argv:
        print("http://localhost:8000")
        http.server.ThreadingHTTPServer(("", 8000), lambda *a: Clean(*a, directory=str(PUBLIC))).serve_forever()


if __name__ == "__main__":
    main()
