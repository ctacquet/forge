# Le site de Forge sbox

`public/` est le site, en fichiers simples : pas de construction. Pour le voir : `python -m http.server -d site/public`, puis http://localhost:8000.
En ligne : https://forge.ctacquet.com (Cloudflare Pages, projet `forge-sbox`). Chaque envoi sur la branche `site` met le site à jour ; dossier de sortie `site/public`, aucune commande de construction.

- `public/app.js` : les objets, les étapes et les textes des boutons ; `public/viewer.js` : la 3D (three.js 0.180.0, dans `public/lib/`).
- `recipes/` : les recettes montrées qui ne sont pas des exemples de l'outil. `broken_box` est ratée exprès.
- `data.py` : refait les modèles du site à partir de ceux que `make` a écrits dans un projet.

Le site est public et le dépôt privé : ne rien mettre dans `public/` qui doive rester privé.
La photo du jerrycan n'y est pas, sa licence n'a pas été lue : seuls les contours mesurés sont montrés.
