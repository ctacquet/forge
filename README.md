# Forge sbox : un objet s&box en une recette

Une recette de 20 à 40 lignes donne tout ce que s&box attend : forme, textures peintes et usées, relief, collision, versions de loin, `.vmdl` et `.vmat`.
Elle se construit dans Blender et marche pour n'importe quel projet s&box.
Pour les objets fixes. Pas pour ce qui bouge ou se tient en main, ni pour ce qui se sculpte (visage, animal).

## Installer

- Blender (essayé avec 5.2) : le plus récent de `Program Files` est pris tout seul, sinon la variable `BLENDER` donne le chemin de `blender.exe`.
- `pip install -r requirements.txt` (numpy, scipy, Pillow), avec Python 3.10 ou plus.

## Utiliser

Depuis le dossier d'un projet s&box (ou un de ses sous-dossiers), avec Forge sbox rangé à côté de lui :

```
python ../forge-sbox look jerrycan            forme et contrôles, sans textures : environ 10 s
python ../forge-sbox make jerrycan            tout, dans Assets/models/props/jerrycan/ : 1 à 3 min
python ../forge-sbox make jerrycan --out X    la même chose dans le dossier X
python ../forge-sbox check                    contrôle les modèles du projet, sans Blender
python ../forge-sbox check jerrycan a.obj     contrôle ceux-là
python ../forge-sbox list                     les recettes
```

D'ailleurs : `--project <dossier du .sbproj>`.
Images dans `.forge/<nom>.png` du projet (ignoré par git) : deux vues, puis l'objet à côté d'un joueur de 1,8 m avec sa collision en orange. Toujours les ouvrir : les contrôles ne jugent pas la beauté.

**`make` sans `--out` écrit dans `Assets/` du projet** et remplace le modèle du même nom : ce qui s'y trouve peut partir chez les joueurs à la prochaine publication.

## Régler un projet

Rien n'est obligatoire. Pour changer quelque chose, un `forge.json` à côté du `.sbproj` :

| Réglage | Par défaut | Sert à |
|---|---|---|
| `folder` | `models/props` | où vont les modèles, dans `Assets` |
| `prefix` | rien | début du nom des modèles, par exemple `prop_` |
| `material` | `complex.shader` de s&box | un modèle de `.vmat` à soi, chemin depuis le `forge.json` ; `${key}` et `${folder}` y sont remplacés |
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


def make(f):
    body = f.box(.30, .15, .17).bevel(.006, 2)
    body.cut(f.box(.2, .02, .05, at=(0, .075, .06)))
    f.part(body, "paint", "4a5238", wear=.6, rust=.3)
    f.part(f.box(.30, .15, .03, at=(0, 0, .16)).bevel(.004), "paint", "4a5238", wear=.8)
    f.hull(f.box(.30, .15, .19))
```

- **Formes** : `box`, `cyl`, `outline` (contour extrudé), `lathe` (profil tourné), `tube` (tuyau ou corde), `sack`.
- **Gestes** : `move`, `rot`, `scale`, `mirrored`, `at` (copies), `bevel`, `warp`, `dent`, `grid`, `cut`, `add`. Une découpe qui rate ou laisse un trou arrête la recette et dit laquelle.
- **`part(solides, matière, couleur, wear, dirt, rust)`** : matières dans `looks.py` (paint, steel, gunmetal, rust, wood, plastic, rubber, cloth, concrete). L'usure va aux arêtes, la saleté aux creux et au pied.
- **`hull(...)`** : la collision, une enveloppe convexe par appel.
- Autres réglages : `WEAR_WIDTH` (largeur de l'usure), `HANGS = True` (objet suspendu ou en morceaux : ne pas chercher de pièce en l'air).

## Ce que `check` trouve

| Erreur | Ce que voit le joueur |
|---|---|
| `touches nothing` | une pièce en l'air, à plus de 1,2 cm de tout le reste et du sol |
| `flickers` | deux surfaces au même endroit qui scintillent |
| `inside out` | une pièce à l'envers, on voit à travers |
| `meant` | une mauvaise taille |
| `texture coordinates` | une surface sans texture |

Avertissements : trop de triangles, texture étirée, collision loin de ce qui est dessiné (mur invisible).
Il lit le `.obj` seul : il ne sait pas ce que la matière cache, ni ce que s&box en fait. La première erreur d'un modèle se regarde avant de corriger.

## Fichiers

`kit.py` formes, `looks.py` matières, `pack.py` dépliage, cuisson et fichiers s&box, `sheet.py` images, `build.py` ce qui tourne dans Blender, `audit.py` contrôles (sans Blender), `common.py` projet et réglages, `templates/` textes des `.vmdl` et `.vmat`, `recipes/` trois exemples.
Tests, sans Blender : `python tests/test_forge.py`.

## Vu dans s&box

Le 24/12/2026, moteur 26.12.18, dans un projet vierge avec les réglages par défaut : `weapon_crate` et la caisse de munitions du README compilent, à la bonne taille, avec leur collision et deux versions de loin.
Avec les réglages de Rust Legacy, le jerrycan sort identique à celui de l'outil d'origine.

## Origine

Sortie de Rust Legacy (`tools/forge`, commit 9994ab1cd du 24/12/2026). La façon de travailler (recette courte, contrôles expliqués en mots, aperçu rapide) vient de [Bob](https://github.com/Bndrwe/bob), sous licence MIT ; Forge sbox est écrit à part, en Python pour Blender.
