"""Gives the files of the site a new address when they change (?v=...): browsers keep them for hours. Run before every push of the site.

One stamp for all of them, made from their content. index.html is always read afresh; scripts read the stamp from its <html data-v>.
"""
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

PUBLIC = Path(__file__).resolve().parent / "public"
PAGE = PUBLIC / "index.html"
files = [p for p in sorted(PUBLIC.rglob("*")) if p.is_file() and p != PAGE]
if node := shutil.which("node"):                      # one stray quote in a script stops the whole page
    for p in PUBLIC.glob("*.js"):
        subprocess.run([node, "--input-type=module", "--check"], input=p.read_bytes(), check=True)
h = hashlib.sha256()
for p in files:
    h.update(p.relative_to(PUBLIC).as_posix().encode() + p.read_bytes())
v = h.hexdigest()[:10]
s = PAGE.read_text(encoding="utf-8")
s = re.sub(r'<html lang="en"[^>]*>', f'<html lang="en" data-v="{v}">', s)
s = re.sub(r'((?:href|src|poster)="(?:style\.css|app\.js|icons\.svg|img/[\w.-]+))(?:\?v=\w+)?(?=["#])', rf"\1?v={v}", s)
scripts = {f"./{p.name}": f"./{p.name}?v={v}" for p in sorted(PUBLIC.glob("*.js")) if p.name != "app.js"}
table = json.dumps({"imports": {"three": "./lib/three.module.min.js", **scripts}}, separators=(",", ":"))
s = re.sub(r'(<script type="importmap">).*?(</script>)', lambda m: m[1] + table + m[2], s)
PAGE.write_text(s, encoding="utf-8", newline="\n")
print(v)
