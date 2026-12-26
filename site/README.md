# Le site de Forge sbox

`public/` est le site, en fichiers simples : pas de construction. Pour le voir : `python -m http.server -d site/public`, puis http://localhost:8000.
En ligne : https://forge.ctacquet.com (Cloudflare Pages, projet `forge-sbox`). Chaque envoi sur la branche `site` met le site à jour ; dossier de sortie `site/public`, aucune commande de construction.

- `public/index.html` : la page, en anglais ; `public/fr.js` : la même en français, une entrée par `data-t` ou `data-tl`. Les textes des boutons et des étapes sont par paires [anglais, français] dans `app.js` et `glyphs.js`.
- `public/story.js` : la pompe qui se construit, entièrement calculée à partir d'un temps en secondes.
- `public/viewer.js` : la 3D (three.js 0.180.0, dans `public/lib/`), un seul moteur de rendu pour toutes les vues ; `public/icons.svg` : les icônes.
- "Puis joue dedans" : `img/game-NOM.webp` (Forge seul) et `img/game-NOM-tripo.webp`, prises avec la même caméra ; la liste est `twins` dans `app.js`.
- `cutouts.mjs` : refait les images sans fond (`img/cut-*.webp`) à partir des modèles du site. `img/game-*.webp` : captures prises dans s&box, réduites.
- Réglages (rouage) : langue, animations, qualité de la 3D, gardés dans le navigateur. Une langue de plus : un fichier comme `fr.js`, un drapeau dans `icons.svg`, un bouton dans `#langs`, et les paires de `app.js`.
- `recipes/` : les recettes montrées qui ne sont pas des exemples de l'outil. `broken_box` est ratée exprès.
- `data.py` : refait les modèles du site à partir de ceux que `make` a écrits dans un projet ; `--pump` refait les pièces de la pompe.
  `--rig` y ajoute les os, les mouvements et le poil d'un modèle qui bouge (coffre, sanglier), que `rigged()` de `viewer.js` joue.
- `stamp.py` : **à lancer avant chaque envoi.** Change l'adresse des fichiers (`?v=...`) : les navigateurs les gardent 4 heures, et un ancien script avec la nouvelle page la casse.
- `docs.py` : recopie `AGENTS.md` et les sujets de `guide/` dans `public/docs.md`, `ANIMALS.md` dans `public/animals.md` (la page y lit aussi les demandes à copier) et `public/llms-full.txt`, la doc que lisent les IA. À relancer après un changement de `AGENTS.md`, de `guide/` ou d'une recette d'exemple.

La photo du jerrycan n'y est pas, sa licence n'a pas été lue : seuls les contours mesurés sont montrés.
Les polices (licence OFL) et three.js (MIT) gardent leur texte de licence à côté d'eux.
