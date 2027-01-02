"""Photographed models, surfaces and skies, free of any right (CC0), from Poly Haven and ambientCG: found by words, brought by their identifier to
forge/ref/ID/, checked, with a source.json that says where they come from. Nothing is sent but the words looked for. No Blender needed."""
import datetime
import hashlib
import io
import json
import re
import shutil
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HAVEN, CG = "https://api.polyhaven.com", "https://ambientcg.com"
HOSTS = {"api.polyhaven.com", "dl.polyhaven.org", "ambientcg.com", "acg-download.struffelproductions.com"}
KINDS = ("sky", "surface", "model")                          # the three kinds of Poly Haven, by their number
HEAVY = 300                                                  # megabytes: past that, asked for twice
# the picture of a surface: how each site calls it
MAPS = {"color": ("Diffuse", "Color"), "normal": ("nor_gl", "NormalGL"), "rough": ("Rough", "Roughness"), "ao": ("AO", "AmbientOcclusion"), "height": ("Displacement", "Displacement"), "mask": ("Alpha", "Opacity")}


class FetchError(Exception):
    pass


def safe(url):
    at = urllib.parse.urlsplit(url)
    if at.scheme != "https" or at.hostname not in HOSTS:
        raise FetchError(f"refused an address that is neither of Poly Haven nor of ambientCG: {url}")
    return url


class Within(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, new):
        return super().redirect_request(req, fp, code, msg, headers, safe(new))


def get(url, most=2000):
    """The bytes at an address. most: megabytes."""
    ask = urllib.request.Request(safe(url), headers={"User-Agent": "forge-asset-fetch/1.0"})
    try:
        with urllib.request.build_opener(Within).open(ask, timeout=60) as r:
            data = r.read(most * 1_000_000 + 1)
    except OSError as e:
        raise FetchError(f"{urllib.parse.urlsplit(url).hostname} does not answer: {e}") from None
    if len(data) > most * 1_000_000:
        raise FetchError(f"{url} is larger than {most} MB")
    return data


def asked(url):
    return json.loads(get(url))


def search(words):
    """[(identifier, kind, site, its words)], those that carry every word, the best known first."""
    words = [w.lower() for w in words]
    found = [(v.get("download_count", 0), k, KINDS[v["type"]], "Poly Haven", ", ".join(v.get("tags", [])[:6])) for k, v in asked(f"{HAVEN}/assets").items()
             if all(w in " ".join([k, v["name"], *v.get("categories", []), *v.get("tags", [])]).lower() for w in words)]
    more = asked(f"{CG}/api/v2/full_json?" + urllib.parse.urlencode(dict(q=" ".join(words), type="Material,Atlas,Decal", limit=12, sort="Popular", include="tagData")))
    return [f[1:] for f in sorted(found, reverse=True)[:16]] + [(a["assetId"], "surface", "ambientCG", ", ".join(a.get("tags", [])[:6])) for a in more.get("foundAssets", [])]


def chosen(sizes, size):
    """The size asked, or the nearest under it, or the smallest."""
    number = lambda s: int(re.match(r"\d+", s)[0])
    under = [s for s in sizes if number(s) <= number(size)]
    return max(under, key=number) if under else min(sizes, key=number)


def listed(name, kind, size):
    """What to bring from Poly Haven: {path in the folder: dict(url, size, md5)}."""
    files = asked(f"{HAVEN}/files/{name}")
    if kind == "model":
        sizes = files["gltf"]
        one = sizes[chosen(sizes, size)]["gltf"]
        out = {f"{name}.gltf": one, **one.get("include", {})}
        for k, v in files.items():                           # its holes are in a picture that its .gltf forgets
            if k.lower().endswith("alpha"):
                v = v[chosen(v, size)]
                out[f"textures/{k}.png"] = v.get("png") or v["jpg"]
        return out
    if kind == "sky":
        sizes = files["hdri"]
        return {f"{name}.exr": sizes[chosen(sizes, size)]["exr"], "small.hdr": sizes[chosen(sizes, "1k")]["hdr"]}      # the small one, to find the sun
    out = {}
    for what, (word, _) in MAPS.items():
        if word in files:
            v = files[word][chosen(files[word], size)]
            kept = "jpg" if "jpg" in v else "png"
            out[f"{what}.{kept}"] = v[kept]
    if "color.jpg" not in out and "color.png" not in out:
        raise FetchError(f"{name} has no colour picture")
    return out


def pierced(folder, name):
    """Puts the holes of a model back in its colour pictures, and says in its .gltf that they are holes."""
    from PIL import Image
    path = folder / f"{name}.gltf"
    said = json.loads(path.read_text(encoding="utf-8"))
    masks = {p.stem.lower().removesuffix("alpha").strip("_"): p for p in (folder / "textures").glob("*.png") if p.stem.lower().endswith("alpha")}
    for m in said.get("materials", []):
        ink = m.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if not ink:
            continue
        image = said["images"][said["textures"][ink["index"]]["source"]]
        word = re.sub(r"_diff(use)?_\w+$", "", Path(image["uri"]).stem.lower()).removeprefix(name.lower()).strip("_")
        if word not in masks:
            continue
        colour, mask = Image.open(folder / image["uri"]).convert("RGB"), Image.open(masks[word]).convert("L")
        colour.putalpha(mask.resize(colour.size))
        new = f"textures/{Path(image['uri']).stem}.png"
        colour.save(folder / new)
        image.update(uri=new, mimeType="image/png")
        m.update(alphaMode="MASK", alphaCutoff=.4, doubleSided=True)
    path.write_text(json.dumps(said), encoding="utf-8")


def inside(folder, name):
    """A path of the folder, and never out of it."""
    at = (folder / name).resolve()
    if folder.resolve() not in at.parents:
        raise FetchError(f"refused a file that would be written elsewhere: {name}")
    return at


def bring(name, ref, size="2k", heavy=False):
    """Brings one to ref/NAME/: (its folder, kind, megabytes, what is in it). Already there at this size: nothing is asked again."""
    if not re.fullmatch(r"\w+", name):
        raise FetchError(f"{name} is not an identifier")
    folder, note = ref / name, ref / name / "source.json"
    if note.exists():
        said = json.loads(note.read_text(encoding="utf-8"))
        if said["size"] == size and all((folder / f).exists() for f in said["files"]):
            return folder, said["kind"], 0, said["files"]
    if folder.exists() and not note.exists():
        raise FetchError(f"{folder} exists and does not come from here: move it or rename it first")
    new = ref / f"{name}.part"
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)
    metres = None
    try:
        known = [v for k, v in asked(f"{HAVEN}/assets").items() if k == name]
        if known:
            kind, site, page = KINDS[known[0]["type"]], "Poly Haven", f"https://polyhaven.com/a/{name}"
            todo = listed(name, kind, size)
            metres = round(known[0]["dimensions"][0] / 1000, 2) if kind == "surface" and known[0].get("dimensions") else None
            weight = sum(f["size"] for f in todo.values()) / 1e6
            if weight > HEAVY and not heavy:
                raise FetchError(f"{name} weighs {weight:.0f} MB: add --heavy if that is really wanted")

            def one(item):
                at, f = item
                path, data = inside(new, at), get(f["url"])
                if len(data) != f["size"] or hashlib.md5(data).hexdigest() != f["md5"]:
                    raise FetchError(f"{at} did not arrive whole: try again")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            with ThreadPoolExecutor(4) as pool:
                list(pool.map(one, todo.items()))
            if kind == "model":
                pierced(new, name)
        else:
            kind, site, page = "surface", "ambientCG", f"https://ambientcg.com/view?id={name}"
            if not asked(f"{CG}/api/v2/full_json?" + urllib.parse.urlencode(dict(id=name))).get("foundAssets"):
                raise FetchError(f"nothing is called {name}: `fetch` with words looks for some")
            data = get(f"{CG}/get?" + urllib.parse.urlencode(dict(file=f"{name}_{size.upper()}-JPG.zip")), HEAVY)
            weight = len(data) / 1e6
            with zipfile.ZipFile(io.BytesIO(data)) as z:     # each picture is checked by its own sum as it is read
                for what, (_, word) in MAPS.items():
                    for n in z.namelist():
                        if n.endswith(f"_{word}.jpg") and z.getinfo(n).file_size < 2e8:
                            (new / f"{what}.jpg").write_bytes(z.read(n))
        files = sorted(p.relative_to(new).as_posix() for p in new.rglob("*") if p.is_file())
        if not files:
            raise FetchError(f"{name}: nothing in it that Forge can use")
        (new / "source.json").write_text(json.dumps(dict(id=name, kind=kind, site=site, page=page, licence="CC0 1.0, public domain", size=size, metres=metres, fetched=f"{datetime.date.today()}", files=files,
                                                         sha256={f: hashlib.sha256((new / f).read_bytes()).hexdigest() for f in files}), indent=1) + "\n", encoding="utf-8")
        if folder.exists():
            shutil.rmtree(folder)
        new.rename(folder)
    finally:
        shutil.rmtree(new, ignore_errors=True)
    return folder, kind, weight, files


USE = {"sky": 's.sky("{0}")', "surface": 'f.part(..., photo="{0}/{1}", tile=2), or s.ground(photos=dict(open="{0}"))', "model": 'f.scan("{0}/{0}.gltf", size), or f.grown("{0}/{0}.gltf", height) for a plant'}


def run(ref, names, size="2k", heavy=False):
    """The command: True when something went wrong."""
    try:
        if all(re.search(r"[\d_]", n) for n in names):
            for name in names:
                folder, kind, weight, files = bring(name, ref, size, heavy)
                colour = next((f for f in files if f.startswith("color")), "")
                print(f"ok   {name}: a {kind}, {f'{weight:.1f} MB' if weight else 'already there'}, free of any right (CC0), in {folder}\n     in a recipe: {USE[kind].format(name, colour)}")
            return False
        found = search(names)
        print("\n".join(f"{n:34} {k:8} {s:11} {w}" for n, k, s, w in found) or "nothing found: fewer words, in English")
        if found:
            print("then: fetch NAME [NAME ...] (--size 1k, 2k, 4k)")
        return False
    except FetchError as e:
        print(f"FAIL fetch: {e}")
        return True
