# Le site de Forge sbox

`public/` est ce qui est en ligne, en fichiers simples. Les pages y sont écrites par `build.py` à partir de `pages/` : ne pas les modifier à la main.
Pour voir le site : `python site/build.py --serve`, puis http://localhost:8000.
En ligne : https://forge.ctacquet.com (Cloudflare Pages, projet `forge-sbox`). Chaque envoi sur `main` met le site à jour ; dossier de sortie `site/public`, aucune commande de construction là-bas : les pages construites sont dans le dépôt. Une branche `site-*` donne un aperçu, à une adresse publique.

- `build.py` : **à lancer avant chaque envoi.** Écrit chaque page en anglais (`/props`) et en français (`/fr/props`), refuse un lien ou une image qui ne mène nulle part, et change l'adresse des fichiers (`?v=...`) : les navigateurs les gardent 4 heures, et un ancien script avec une nouvelle page la casse.
- `pages/NOM.html` : le contenu d'une page, `[[English||Français]]` pour chaque texte ; `pages/layout.html` : ce que toutes partagent. La liste des pages est `MAP` dans `build.py`. `data-nav` sur une section en fait une entrée de la barre « sur cette page ».
- `public/common.js` : ce que toutes les pages partagent ; `public/NOM.js` : les vues et boutons d'une page, avec leurs textes par paires [anglais, français]. `public/cabin.js` monte la cabane comme `s.build()` de `scene.py`.
- Une nouveauté : une ligne en haut de `pages/new.html`, puis la liste « Essayé dans s&box » de `pages/start.html`.
- `public/story.js` : la pompe qui se construit, entièrement calculée à partir d'un temps en secondes.
- `public/viewer.js` : la 3D (three.js 0.180.0, dans `public/lib/`), un seul moteur de rendu pour toutes les vues ; `public/icons.svg` : les icônes.
- "Puis joue dedans" : `img/game-NOM.webp` (Forge seul) et `img/game-NOM-tripo.webp`, prises avec la même caméra ; la liste est `twins` dans `places.js`.
- `cutouts.mjs` : refait les images sans fond (`img/cut-*.webp`) à partir des modèles du site. `img/game-*.webp` : captures prises dans s&box, réduites.
- Réglages (rouage) : langue, animations, qualité de la 3D, gardés dans le navigateur.
- `recipes/` : les recettes montrées qui ne sont pas des exemples de l'outil. `broken_box` est ratée exprès.
- `data.py` : refait les modèles du site à partir de ceux que `make` a écrits dans un projet ; `--pump` refait les pièces de la pompe.
  `--rig` y ajoute les os, les mouvements et le poil d'un modèle qui bouge (coffre, sanglier), que `rigged()` de `viewer.js` joue.
- `examples/lantern.html` (dans `public/`) : ce que `make lantern --page` écrit, tel quel.
- `docs.py` : recopie `AGENTS.md` et les sujets de `guide/` dans `public/docs.md`, `ANIMALS.md` dans `public/animals.md` (la page y lit aussi les demandes à copier) et `public/llms-full.txt`, la doc que lisent les IA. À relancer après un changement de `AGENTS.md`, de `guide/` ou d'une recette d'exemple.

La photo du jerrycan n'y est pas, sa licence n'a pas été lue : seuls les contours mesurés sont montrés.
Les polices (licence OFL) et three.js (MIT) gardent leur texte de licence à côté d'eux.
