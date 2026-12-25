# Forge sbox : un objet s&box en une recette

Une recette de 20 à 50 lignes donne tout ce que s&box attend : forme, textures peintes et usées, vrai métal, creux ombrés, relief, collision, versions de loin, `.vmdl` et `.vmat`.
Elle se construit dans Blender et marche pour n'importe quel projet s&box.
Pour les objets fixes. Pas pour ce qui bouge ou se tient en main, ni pour ce qui se sculpte (visage, animal).

## Installer

- Blender (essayé avec 5.2) : le plus récent de `Program Files` est pris tout seul, sinon la variable `BLENDER` donne le chemin de `blender.exe`.
- `pip install -r requirements.txt` (numpy, scipy, Pillow), avec Python 3.10 ou plus.

## Utiliser

Depuis le dossier d'un projet s&box (ou un de ses sous-dossiers), avec Forge sbox rangé à côté de lui :

```
python ../forge-sbox look jerrycan            forme et contrôles, sans textures : environ 20 s
python ../forge-sbox make jerrycan            tout, dans Assets/models/props/jerrycan/ : 1 à 3 min
python ../forge-sbox make jerrycan:rusty      une variante (jerrycan_rusty) ; jerrycan:all : la recette et toutes ses variantes
python ../forge-sbox make jerrycan --out X    la même chose dans le dossier X
python ../forge-sbox check                    contrôle les modèles du projet, sans Blender
python ../forge-sbox check jerrycan a.obj     contrôle ceux-là
python ../forge-sbox list                     les recettes et leurs variantes
python ../forge-sbox rule "..."               note une correction, relue avant chaque objet ; sans texte, les affiche
```

D'ailleurs : `--project <dossier du .sbproj>`.
Images dans `.forge/<nom>.png` du projet (ignoré par git) : deux vues, l'objet à côté d'un joueur de 1,8 m avec sa collision en orange, deux gros plans là où il y a le plus de détails, et la forme nue avec ses arêtes. Toujours les ouvrir : les contrôles ne jugent pas la beauté. Plusieurs variantes à la fois donnent aussi une planche `<nom>_variants.png`.

## Comparer à une image de référence

Une photo du vrai objet dans `ref/`, à côté de la recette, nommée `<recette>.<vue>.png` : `front`, `back`, `left`, `right` ou `top` (l'avant d'un objet est +x, sa gauche +y).
Vue bien à plat, sans perspective, détourée (fond transparent) ou sur fond uni. Un autre mot (`jerrycan.photo.jpg`) est seulement montré, pas mesuré.
`look` et `make` font alors, dans `.forge/` :

- `<nom>.compare.png` : la référence, l'objet vu du même côté, et les deux contours (rouge : il manque, bleu : il y a en trop) ;
- à l'écran, le contour en commun (en %) et les cinq plus gros écarts, avec leur place en mètres dans la recette. L'image donne la forme, `SIZE` la taille : écrire les vraies dimensions d'abord ;
- `<nom>.review.md` : la consigne pour un relecteur neuf, qui ne voit que les images et donne cinq défauts au plus, le pire d'abord, chacun avec sa correction en chiffres.

Dans l'ordre : la forme avec `look`, puis les textures avec `make`. Au bout de trois essais, montrer le résultat plutôt que continuer ; `--fresh` repart de un.
Le contour ne dit rien de ce qui est dessiné à l'intérieur (creux, couleurs, usure) : c'est le travail du relecteur.

## Règles apprises

`RULES.md` garde les corrections données par la personne, une par ligne, écrites comme ce qu'il faut faire la prochaine fois. `look` et `make` les affichent en premier.
Une correction reçue se note tout de suite : `rule "Les poignées sont rondes, jamais carrées"`. Avec `--here`, elle va dans le `RULES.md` des recettes du projet et ne vaut que pour lui.

**`make` sans `--out` écrit dans `Assets/` du projet** et remplace le modèle du même nom : ce qui s'y trouve peut partir chez les joueurs à la prochaine publication.

## Régler un projet

Rien n'est obligatoire. Pour changer quelque chose, un `forge.json` à côté du `.sbproj` :

| Réglage | Par défaut | Sert à |
|---|---|---|
| `folder` | `models/props` | où vont les modèles, dans `Assets` |
| `prefix` | rien | début du nom des modèles, par exemple `prop_` |
| `material` | `complex.shader` de s&box | un modèle de `.vmat` à soi, chemin depuis le `forge.json` ; `${key}` et `${folder}` y sont remplacés |
| `metal` | `true` | `false` si le shader ignore le métal : pas de texture de métal, et des couleurs qui l'imitent |
| `recipes` | `forge` | dossier des recettes du projet ; elles passent avant les exemples du même nom |

`--config <fichier>` lit un autre `forge.json`. `examples/rustlegacy/` donne les réglages de Rust Legacy (`prop_`, `models/legacy`, son shader).

## Écrire une recette

`forge/<nom>.py` dans le projet, en mètres, Z en haut, posé sur z = 0. La première ligne dit ce que c'est.

```python
"""Small ammo box."""
SIZE = (.30, .15, .19)      # vérifiée : le modèle doit mesurer ça
TRIS = 1500                 # budget, dépassé = avertissement
SURFACE = "metal"           # bruit des pas et des balles ; noms connus de s&box dans common.py, ou un .surface du projet
DENSITY = 900               # pixels de texture par mètre (700 par défaut)
PARTS = [                   # la liste des pièces, écrite avant de modeler
    ("body", 1, (.30, .15, .17), (0, 0, .085), "4a5238", "paint"),
    ("lid", 1, (.30, .15, .03), (0, 0, .175), "4a5238", "paint"),
]


def make(f):
    body = f.box(.30, .15, .17).bevel(.006, 2)
    body.cut(f.box(.2, .02, .05, at=(0, .075, .06)))
    f.part(body, "paint", "4a5238", wear=.6, rust=.3, name="body")
    f.part(f.box(.30, .15, .03, at=(0, 0, .16)).bevel(.004), "paint", "4a5238", wear=.8, name="lid")
    f.mark("CAL .50", (0, -.075, .09), "right", height=.03)
    f.hull(f.box(.30, .15, .19))
```

- **Formes** : `box`, `cyl`, `outline` (contour extrudé), `lathe` (profil tourné), `tube` (tuyau), `sack`.
- **Formes toutes prêtes** : `barrel` (douves, cercles, fonds), `rope` (corde torsadée le long d'un chemin), `basket` (tressage, montants, bord, fond), `tarp` (bâche tenue par ses quatre coins, qui pend), `cover` (bâche posée sur une caisse). Les trois premières rendent plusieurs listes de pièces, à donner à `part`. Exemple : `recipes/barrel.py`.
- **Gestes** : `move`, `rot`, `scale`, `mirrored`, `at` (copies), `bevel`, `warp`, `dent`, `grid`, `cut`, `add`. Une découpe qui rate ou laisse un trou arrête la recette et dit laquelle.
- **`part(solides, matière, couleur, wear, dirt, rust)`** : matières dans `looks.py` (paint, steel, gunmetal, rust, wood, plastic, rubber, cloth, concrete). L'usure va aux arêtes, la saleté aux creux et au pied.
- **`part(..., name="handle", on="body")`** : dit à quoi la pièce est fixée (un nom, plusieurs, ou `"ground"`). Plus de 1 mm d'écart est une erreur, avec la distance. Sans `on`, un écart de 1 à 12 mm donne un avertissement.
- **`hull(...)`** : la collision, une enveloppe convexe par appel.
- **`mark("CAL .50", at, facing, height=.03)`** : un texte peint au pochoir dans la texture, usé et rouillé avec l'objet, sans un triangle de plus. `at` est son milieu, sur la surface ; `facing` le côté d'où on le lit (`front`, `back`, `left`, `right`, `top`) ; `height` la hauteur d'une majuscule. `\n` va à la ligne, `rot` tourne, `stencil=False` ôte les ponts du pochoir, `on="body"` ne peint que ces pièces. Un logo : `mark(image="logo.png", ...)`, et une police : `font="x.ttf"`, fichiers rangés dans `ref/` à côté de la recette.
- **`PARTS`** : la liste des pièces, écrite avant de modeler. Une ligne chacune : nom, nombre, taille d'une seule, milieu de l'ensemble, couleur, matière (`None` : non précisé). `look` et `make` disent la pièce oubliée (erreur), et celle qui n'a pas la taille, la place ou la matière prévue, ou qui n'était pas dans la liste (avertissement).
- **Variantes** : `make(f, colour="4a5238", rust=.35)` et `VARIANTS = {"rusty": dict(rust=1)}`. Les noms en minuscules vont à `make`, ceux en majuscules remplacent un réglage (`SIZE`, `TRIS`, `SEED` pour une autre usure).
- Autres réglages : `CLOSE = [(x, y, z, largeur)]` (choisir les gros plans), `WEAR_WIDTH` (largeur de l'usure), `HANGS = True` (objet suspendu ou en morceaux : ne pas chercher de pièce en l'air).

## Ce que `check` trouve

| Erreur | Ce que voit le joueur |
|---|---|
| `touches nothing` | une pièce en l'air, à plus de 1,2 cm de tout le reste et du sol |
| `flickers` | deux surfaces au même endroit qui scintillent |
| `inside out` | une pièce à l'envers, on voit à travers |
| `meant` | une mauvaise taille |
| `stands ... mm off` | une pièce décollée de celle qui la porte (`look` et `make` seulement) |
| `marking ... falls on the model` | un marquage à côté de l'objet (`look` et `make` seulement) |
| `PARTS: no ...` | une pièce prévue mais oubliée (`look` et `make` seulement) |
| `texture coordinates` | une surface sans texture |

Avertissements : trop de triangles, texture étirée ou presque vide, marquage caché ou trop petit pour être net, collision loin de ce qui est dessiné (mur invisible).
Il lit le `.obj` seul : il ne sait pas ce que la matière cache, ni ce que s&box en fait. La première erreur d'un modèle se regarde avant de corriger.

## Fichiers

`kit.py` formes, `looks.py` matières, `marks.py` marquages, `pack.py` dépliage, cuisson et fichiers s&box, `sheet.py` images, `build.py` ce qui tourne dans Blender, `audit.py` contrôles (sans Blender), `compare.py` comparaison aux références (sans Blender), `common.py` projet et réglages, `templates/` textes des `.vmdl` et `.vmat`, `recipes/` quatre exemples.
Tests, sans Blender : `python tests/test_forge.py`.

## Vu dans s&box

Le 24/12/2026, moteur 26.12.18, dans un projet vierge avec les réglages par défaut : `weapon_crate` et la caisse de munitions du README compilent, à la bonne taille, avec leur collision et deux versions de loin.
Le 25/12/2026, même moteur : `jerrycan`, `jerrycan:rusty` et `barrel` compilent, à la bonne taille, avec leur collision ; le métal reflète le ciel et les creux sont ombrés.
Le même jour : `jerrycan` et `weapon_crate` avec leurs marquages, lisibles, à l'endroit et sur les bons côtés. Les textures fines arrivent avec un léger retard : une capture prise trop tôt est floue.
Pas encore vu dans s&box : `basket`, `tarp`, `cover`, un marquage fait d'un logo, et ces objets avec les réglages de Rust Legacy.

s&box ne signale pas un nom de réglage faux dans un `.vmat` : il compile, et la texture manque sans un mot. Après un changement de `templates/`, regarder le modèle dans le moteur, dans une scène avec un ciel (sans reflets, le métal est noir).

## Origine

Sortie de Rust Legacy (`tools/forge`, commit 9994ab1cd du 24/12/2026). La façon de travailler (recette courte, contrôles expliqués en mots, aperçu rapide) vient de [Bob](https://github.com/Bndrwe/bob), sous licence MIT ; Forge sbox est écrit à part, en Python pour Blender.
