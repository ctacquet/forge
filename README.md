# Forge sbox : un objet s&box en une recette

Une recette de 20 à 50 lignes donne tout ce que s&box attend : forme, textures peintes et usées, vrai métal, creux ombrés, relief, collision, versions de loin, `.vmdl` et `.vmat`.
Elle se construit dans Blender et marche pour n'importe quel projet s&box.
Pour les objets fixes, ceux dont des pièces bougent (coffre, porte, levier), les animaux, les personnages au squelette libre (robot, machine à six pattes, engin à roues), et ce qu'on tient en main (armes, outils, gourde), animés par AnimGraph 2. Un animal part toujours d'images : [ANIMAUX.md](ANIMAUX.md) donne la méthode et les demandes à faire à Nano Banana 3. Une statue ou un rocher : partir d'un modèle tout fait, voir « Un modèle tout fait, et Tripo ».

## Installer

- Blender (essayé avec 5.2) : le plus récent de `Program Files` est pris tout seul, sinon la variable `BLENDER` donne le chemin de `blender.exe`.
- Télécharger [forge.zip](https://github.com/ctacquet/forge/releases/latest/download/forge.zip) (environ 3 Mo) et le décompresser à côté du dossier du projet s&box : il contient un seul dossier, `forge`.
- Pour une [nouvelle version](https://github.com/ctacquet/forge/releases), décompresser son zip par-dessus l'ancien dossier. `RULES.md`, où sont tes corrections, n'est pas dans le zip : il reste.
- `pip install -r forge/requirements.txt` (numpy, scipy, Pillow), avec Python 3.10 ou plus.
- Pour modifier l'outil lui-même : `git clone --depth 1 https://github.com/ctacquet/forge`. Chaque envoi sur `main` publie une version tout seul, d'après les messages de commit (voir `CLAUDE.md`).

## Utiliser

Depuis le dossier d'un projet s&box (ou un de ses sous-dossiers), avec Forge sbox rangé à côté de lui :

```
python ../forge look jerrycan            forme et contrôles, sans textures : environ 20 s
python ../forge make jerrycan            tout, dans Assets/models/props/jerrycan/ : 1 à 3 min
python ../forge make jerrycan:rusty      une variante (jerrycan_rusty) ; jerrycan:all : la recette et toutes ses variantes
python ../forge look jerrycan --draw     en plus, un plan coté : .forge/jerrycan.svg
python ../forge make jerrycan --page     en plus, une page web : .forge/jerrycan.html
python ../forge make jerrycan --out X    la même chose dans le dossier X
python ../forge render jerrycan          une belle image du modèle fini, à montrer ; --film turn : un film
python ../forge check                    contrôle les modèles du projet, sans Blender
python ../forge check jerrycan a.obj     contrôle ceux-là
python ../forge lod                      règle à nouveau les versions de loin des modèles déjà faits, sans les refaire
python ../forge list                     les recettes et leurs variantes
python ../forge help bevel               une fonction, ou un sujet du guide : moving, falling, sculpting, hanging, scan, characters, clothes, held, building, plants, scenes, animals, pictures, render, settings
python ../forge rule "..."               note une correction, relue avant chaque objet ; sans texte, les affiche
python ../forge tripo                    Tripo est-il utilisé ici ? tripo yes, tripo no ou tripo forget : enregistre le choix ; tripo h3.5 ou tripo h3.1 : le modèle
python ../forge bones boar.glb 1.54 90   les articulations d'un modèle tout fait qui doit bouger, en lignes à mettre dans sa recette (demande SkinTokens)
python ../forge skintokens               SkinTokens est-il installé ? skintokens install DOSSIER, yes DOSSIER, no ou forget
```

D'ailleurs : `--project <dossier du .sbproj>`.
Images dans `.forge/<nom>.png` du projet (ignoré par git) : deux vues, l'objet à côté d'un joueur de 1,8 m avec sa collision en orange, deux gros plans là où il y a le plus de détails, et la forme nue avec ses arêtes. Toujours les ouvrir : les contrôles ne jugent pas la beauté. Plusieurs variantes à la fois donnent aussi une planche `<nom>_variants.png`.

`--page` range l'objet dans un seul fichier `.forge/<nom>.html`, d'un à quelques Mo : il s'ouvre dans un navigateur, sans connexion, et s'envoie à quelqu'un qui n'a ni Blender ni s&box. On y tourne l'objet, on voit sa forme nue, sa collision, une personne de 1,80 m à côté, et on joue ses mouvements. Avec `look`, l'objet n'a que des couleurs unies ; avec `make`, ses textures. Un vêtement y est montré seul, sans corps ni gestes : ceux-là appartiennent au jeu.

## De belles images et des films

`render` dessine un modèle fini pour le montrer : un site, une page de boutique, une icône, une bande-annonce. Il lit les fichiers du jeu (`.vmdl`, `.vmat`) : le modèle peut donc venir d'ailleurs que de Forge sbox, et un `.glb`, un `.fbx` ou un `.obj` marche aussi.

```
python ../forge render chest --quality draft              un essai, petit et rapide
python ../forge render chest --set dusk                   1920x1080, dehors, au soleil couchant
python ../forge render chest --film turn                  un tour complet de 6 s, qui boucle (.mp4)
python ../forge render chest --film open,close            ses mouvements, l'un après l'autre
python ../forge render lantern chest jerrycan:rusty       côte à côte, de gauche à droite
python ../forge render chest --set clear --size 512x512   sans fond, pour une icône (film : .webm)
```

- **Décors** (`--set`) : `studio` (gris clair), `dark` (noir, éclairé par derrière), `day` et `dusk` (dehors), `clear` (transparent). La lumière et le cadrage suivent la taille du modèle.
- **Finesse** (`--quality`) : `draft`, `good`, `best`. **Vue** (`--view`) : `hero`, `front`, `back`, `left`, `right`, `top`, ou deux angles, `--view=-38,14`. **Redresser** un modèle couché : `--pose=0,90,0`.
- Tout va dans `.forge/renders/`. La carte graphique sert si Blender en trouve une ; sans elle, une image prend quelques minutes et un film des heures. Un film arrêté reprend où il en était, avec la même commande. `--frames 60:90` n'en dessine qu'un passage, à juger avant de lancer le reste : le film entier reprend ensuite ces images.
- Le reste des réglages : `help render`.

## Demander un objet à une IA

L'IA lit `AGENTS.md`, puis demande le reste au besoin avec `help` (les sujets sont dans `guide/`) : elle dépense ainsi moins de tokens. Elle pose cinq questions au plus, avec une réponse proposée à chaque fois. Une demande qui dit déjà tout va plus vite. À copier, en changeant l'objet :

> Avec Forge sbox, fais une caisse de munitions de l'armée, années 60, 30 × 15 × 19 cm. Métal vert, peinture usée aux coins, un peu de rouille en bas. Couvercle à charnière, poignée dessus, « CAL .50 » au pochoir sur le côté.

Elle dit l'objet et son époque, sa taille, sa matière et son état (et où il est abîmé), puis les deux ou trois détails qui le font reconnaître. « Réaliste » ou « très détaillé » n'aident pas : dire ce qu'on doit voir.

L'univers du jeu se donne une seule fois par projet ; ensuite, une ligne par objet suffit :

```
python ../forge rule --here "World: station de montagne abandonnée, années 70. Tout est usé et humide. Aucune vraie marque."
```

## Comparer à une image de référence

Une photo du vrai objet dans `ref/`, à côté de la recette, nommée `<recette>.<vue>.png` : `front`, `back`, `left`, `right` ou `top` (l'avant d'un objet est +x, sa gauche +y).
Vue bien à plat, sans perspective, détourée (fond transparent) ou sur fond uni. Un autre mot (`jerrycan.photo.jpg`) est seulement montré, pas mesuré.
Pas de photo : `python ../forge help pictures` donne la demande à faire à un générateur d'images, et ce qu'il faut vérifier avant de s'en servir.
`look` et `make` font alors, dans `.forge/` :

- `<nom>.compare.png` : la référence, l'objet vu du même côté, et les deux contours (rouge : il manque, bleu : il y a en trop) ;
- à l'écran, le contour en commun (en %) et les cinq plus gros écarts, avec leur place en mètres dans la recette. L'image donne la forme, `SIZE` la taille : écrire les vraies dimensions d'abord ;
- les lignes à l'intérieur du contour (creux, plis, pièces posées), en rouge celles de l'image, en bleu celles de l'objet : un panneau trop haut ou oublié est signalé avec sa place. À vérifier à l'œil : un reflet, une rayure ou un mot de l'image sont aussi des lignes ;
- avec `make`, les couleurs, zone par zone : la place, la couleur du modèle et celle de l'image, plus la zone est rouge sur la planche, plus elles s'éloignent. Le modèle est vu sous une lumière égale, et une image plus sombre ou plus claire dans son ensemble n'est pas comptée : cela vient souvent de sa lampe. À vérifier à l'œil : une ombre, un reflet ou un mot de l'image sont aussi des couleurs ;
- `<nom>.review.md` : la consigne pour un relecteur neuf, qui ne voit que les images et donne cinq défauts au plus, le pire d'abord, chacun avec sa correction en chiffres.

Dans l'ordre : la forme avec `look`, puis les textures avec `make`. `--fresh` repart de un.
Chaque essai est gardé avec sa recette, dans `.forge/tries/`. Un essai devient le meilleur si l'ensemble progresse sans qu'aucune vue perde son contour ; sinon `back <nom>` remet la recette du meilleur (`back <nom> 3` : celle de l'essai 3).
L'IA continue donc seule tant que cela progresse, et s'arrête après trois essais de suite sans mieux, ou vingt en tout. Sans image à plat, elle montre toujours le résultat au bout de trois essais.
Les couleurs comptent entre deux essais faits avec `make` ; `make <nom> --out .forge/colours` les essaie sans toucher à `Assets/`. L'usure et le brillant ne sont pas mesurés à part : c'est le travail du relecteur.
Essayé le 30/12/2026 sur le jerrican : face à une image du modèle juste, un panneau monté exprès de 15 mm et un creux décalé de 10 mm sont retrouvés à 1 mm près, et un panneau supprimé est signalé à sa place, alors que le contour seul ne voyait rien. OpenCV, essayé à la place de ce calcul, donne les mêmes réponses pour 170 Mo de plus : il n'est pas utilisé.

## Un modèle tout fait, Tripo et SkinTokens

`f.scan("lion.glb", 1.30, tris=4500, turn=90)` prend un modèle fini et texturé (glb, gltf, fbx, obj), rangé dans `ref/` à côté de la recette, et en fait un objet s&box : à la bonne taille, avec peu de triangles, ses couleurs, ses reflets et son relief fin repeints sur la forme allégée. Collision, versions de loin et contrôles sont les mêmes que pour une recette. À donner à `part` avec la matière `"scan"` :

```python
f.part(f.scan("lion.glb", 1.30, tris=4500, turn=90), "scan", name="lion", on="ground")
```

- `1.30` : le plus grand côté, en mètres (ou trois tailles, qui l'étirent). `turn` met l'avant vers +x, `at` le place : le faire ici, car un scan déplacé ensuite perd ses textures (`make` le dit).
- `wear`, `dirt` et `rust` n'ont pas d'effet dessus ; `mark` marche, et d'autres pièces peuvent l'accompagner.
- Les trous que ses images découpent (feuilles, grillage, dentelle) et ce qui brille en lui (lampe, écran) sont gardés ; `glow=2` l'éclaire plus, `glow=0` l'éteint.

**[Tripo](https://www.tripo3d.ai) est facultatif.** Ce service payant fait un tel modèle à partir d'une image ou d'une phrase. Tout le reste de Forge sbox marche sans lui.

- **Le choix** se fait une fois par personne : `tripo yes` ou `tripo no`. Il est gardé dans `.forge-sbox.json`, dans le dossier personnel, jamais dans le projet ; il ne contient ni clé ni mot de passe. Après un « no », l'IA n'en parle plus ; `tripo forget` efface la réponse.
- **Le brancher** : dans son IA, ajouter un connecteur personnalisé avec l'adresse `https://msapi.tripo3d.ai/mcp` ([guide de Tripo](https://www.tripo3d.ai/product-doc/studio/mcp/mcp-guide)), puis se connecter à son compte. Il dépense les crédits de l'abonnement, sans clé. Forge sbox n'appelle jamais Tripo lui-même : c'est l'IA qui le fait, et elle annonce le coût avant.
- **Le fichier** : l'IA le télécharge elle-même, dans le cloud aussi, avec la commande de `help scan`. Si Tripo refuse, ouvrir le lien dans son propre navigateur et lui donner le glb.
- **Quand s'en servir** : pour ce qui se sculpte (statue, rocher, trophée, animal). Un animal à quatre pattes peut aussi marcher, courir, charger et mourir : poser le scan sur les os de `quadruped`, `f.part(f.scan(...), "scan", bone=[*b.bones, "tail"], soft=b.soft)`. `hind` et `front` acceptent une paire (gauche, droite) quand le modèle est debout un pied en avant. Une caisse ou un bidon reste mieux en recette : plus léger, plus net, aux cotes exactes, et gratuit.
- **Le modèle** : H3.5 par défaut, le plus fin (55 crédits avec textures 4K, décembre 2026). `tripo h3.1` choisit le précédent, plus lisse (40 crédits), et `tripo h3.5` y revient. Pour un seul objet, il suffit de le dire à l'IA.
- **Poil, écailles, écorce** : Tripo H3.5 les sculpte pour de vrai, et les alléger donne des éclats. `f.scan(..., calm=.007)` (en mètres) les fait passer de la forme au relief de la texture.
- Avant de publier un jeu, vérifier que son forfait Tripo permet l'usage commercial.

**[SkinTokens](https://github.com/VAST-AI-Research/SkinTokens) est facultatif aussi.** Ce programme gratuit (licence MIT) trouve les articulations d'un modèle tout fait, pour ne pas les mesurer à la main quand il doit bouger. Il tourne sur son propre ordinateur et n'envoie rien.

- **L'installer** : `skintokens install D:/skintokens`, hors du projet. Il faut une carte NVIDIA (essayé avec 16 Go de mémoire, il en prend environ 5), 25 Go libres pendant l'installation, 10 ensuite, et les programmes `git` et [`uv`](https://docs.astral.sh/uv/). Tout reste dans ce dossier : l'effacer désinstalle. Relancer la commande après une coupure reprend où elle en était. `skintokens no` : l'IA n'en parle plus.
- **S'en servir** : `bones boar.glb 1.54 90`, avec le même fichier, la même taille et le même `turn` que dans `f.scan`. Le programme tire au hasard : quatre squelettes sont faits, le meilleur est gardé, en cinq à dix minutes. Il affiche les lignes de la recette (`quadruped` pour un quadrupède, sinon `creature`) et une image, `.forge/boar_bones.png`, où vérifier que chaque articulation est bien dans son membre.
- **Ce qu'il ne fait pas** : le squelette, les poids et les animations restent ceux de Forge sbox. Essayé sur deux sangliers, une girafe (à relancer une fois sur deux), une machine à six pattes et un robot : bon pour les animaux ; une machine construite en pièces a déjà ses axes exacts dans sa recette.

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

`--config <fichier>` lit un autre `forge.json`. `examples/own_shader/` montre un projet qui a son propre shader et des noms en `prop_`.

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
- **Croquis** : `rect2d`, `circle2d`, `ellipse2d`, `slot2d` (trou allongé), `regpoly2d` (écrou), `poly2d` (points). On les travaille à plat, `fillet` (coins ronds), `chamfer`, `offset`, `add`, `cut`, `intersect`, `move`, `rot`, `mirrored`, puis on leur donne une épaisseur : `f.outline(f.rect2d(.3, .2, r=.03).cut(f.circle2d(.04)), .01, plane="xy")`. Les trous se percent ainsi sans découpe en volume.
- **`sweep(croquis, chemin, bend=, closed=)`** : un profil tiré le long d'un chemin (rampe, gouttière, cadre). `tube(..., cap="round")` : bouts en demi-boule, qui dépassent du chemin.
- **Fondus** : `smooth_add`, `smooth_cut`, `smooth_intersect(..., r=.03)`, un arrondi de rayon `r` là où deux formes se rencontrent, comme dans la fonte. Le résultat est ramené à `tris` triangles (1500 par défaut). Ce qui est plus fin que `voxel` (environ un tiers de `r`) se perd : ajouter après, en pièce à part, les petits rebords. Deux faces dans le même plan gonflent : en rentrer une un peu.
- **`scatter(petit, sur, nombre, faces="top", gap=, sink=)`** : des copies posées au hasard sur une surface (gravier, rivets, débris).
- **`load("piece.glb", part=, scale=)`** : une forme d'un autre logiciel, rangée dans `ref/` à côté de la recette (glb, gltf, obj, stl, ply, fbx). Réparée et refermée, avec sa couleur unie, sans ses textures (pour les garder : `scan`, plus haut). Souvent trop fine : `.decimate(800)`. Vérifier sa licence avant de publier.
- **Gestes** : `move`, `rot`, `scale`, `mirrored`, `at` (copies), `bevel`, `warp`, `dent`, `shear` (pencher), `noise` (surface irrégulière), `grid`, `decimate`, `repair`, `cut`, `add`. Donner toutes les découpes ensemble, `cut(liste)` : celles qui ne se touchent pas se font d'un coup. Une découpe qui rate ou laisse un trou arrête la recette et dit laquelle.
- **`part(solides, matière, couleur, wear, dirt, rust)`** : matières dans `looks.py` (paint, steel, gunmetal, rust, wood, plastic, rubber, cloth, burlap (toile de jute), leather (cuir), concrete, glass et frosted (on voit à travers), light (éclaire)). L'usure va aux arêtes, la saleté aux creux et au pied.
- **`part(..., chips=.5)`** : des bords vraiment ébréchés, qui se voient dans le contour, pour `concrete` (aussi la pierre et la brique) et `wood` (des échardes dans le sens du bois). Rien sans le demander. 0,25 : quelques coups ; 0,5 : usé ; 1 : en ruine. Cela coûte de 400 à 4000 triangles par pièce. `chip(...)` fait la même chose sur une seule forme, en réglant la profondeur et les triangles. Exemple : `recipes/road_block.py`.
- **`part(..., name="handle", on="body")`** : dit à quoi la pièce est fixée (un nom, plusieurs, ou `"ground"`). Plus de 1 mm d'écart est une erreur, avec la distance. Sans `on`, un écart de 1 à 12 mm donne un avertissement.
- **Contrôles dans la recette** : `assert f.clearance(lid, box) > .002, "le couvercle frotte"` arrête la recette avec ce message. `clearance` (jeu exact en mètres, 0 si ça se touche), `swing_clear(a, b, origin, axis, deg)` et `slide_clear(a, b, way, dist)` (le plus petit jeu pendant que `a` tourne ou glisse), `connected`, `grounded`, et `size()`, `volume()` d'une forme.
- **`hull(...)`** : la collision, une enveloppe convexe par appel.
- **`drop(solides, on=bol)`** : les solides tombent avec leur vrai poids, se cognent, s'empilent et roulent, puis restent où ils s'arrêtent : des fruits dans un bol, un tas de gravats. `solide.throw(speed=, spin=, mass=, carries=)` en lance un. Avec `clip="fall"`, l'objet reste entier et le jeu joue la chute quand `b_fall` passe à vrai. La chute est calculée une fois et gardée dans `.forge/falls` : `make` montre celle de `look`. Exemples : `recipes/apple_bowl.py`, `recipes/brick_wall.py` ; détails : `help falling`.
- **`part(..., photo="brique.jpg", tile=.6)`** : une image (png ou jpg, rangée dans `ref/`) donne la couleur, répétée tous les 60 cm ; la matière garde ses reflets, son usure et sa rouille. Ce qui est transparent dans un png devient un trou : grillage, dentelle, feuilles. `plane`, `sheet` (une grille de points) et `mesh` (à la main) font des surfaces sans épaisseur, vues des deux côtés, où l'image se pose sans `tile`. Exemple : `recipes/wire_fence.py` ; détails : `help pictures`.
- **`part(..., photo="stone")`** : une matière photographiée fournie avec Forge, teinte pour que la couleur demandée soit sa moyenne : `"stone"` (pierre), `"wood"` (bois, dont le fil suit chaque planche), `"brushed"` (métal brossé), `"leather"` (cuir, que la matière leather porte d'elle-même). À prendre pour ce qui se voit de près.
- **`mark("CAL .50", at, facing, height=.03)`** : un texte peint au pochoir dans la texture, usé et rouillé avec l'objet, sans un triangle de plus. `at` est son milieu, sur la surface ; `facing` le côté d'où on le lit (`front`, `back`, `left`, `right`, `top`) ; `height` la hauteur d'une majuscule. `\n` va à la ligne, `rot` tourne, `stencil=False` ôte les ponts du pochoir, `on="body"` ne peint que ces pièces. Un logo : `mark(image="logo.png", ...)`, et une police : `font="x.ttf"`, fichiers rangés dans `ref/` à côté de la recette.
- **`PARTS`** : la liste des pièces, écrite avant de modeler. Une ligne chacune : nom, nombre, taille d'une seule, milieu de l'ensemble, couleur, matière (`None` : non précisé). `look` et `make` disent la pièce oubliée (erreur), et celle qui n'a pas la taille, la place ou la matière prévue, ou qui n'était pas dans la liste (avertissement).
- **Variantes** : `make(f, colour="4a5238", rust=.35)` et `VARIANTS = {"rusty": dict(rust=1)}`. Les noms en minuscules vont à `make`, ceux en majuscules remplacent un réglage (`SIZE`, `TRIS`, `SEED` pour une autre usure). `box:red` et une recette `box_red` écriraient le même modèle : Forge s'arrête et demande de renommer l'un des deux.
- Autres réglages : `CLOSE = [(x, y, z, largeur)]` (choisir les gros plans), `WEAR_WIDTH` (largeur de l'usure), `HANGS = True` (objet suspendu ou en morceaux : ne pas chercher de pièce en l'air).

## Verre, lumière, mousse

- **Verre** : la matière `glass` (transparente, sale aux bords) ou `frosted` (dépoli). Donner un volume plein, pas creux. Il reçoit son propre `.vmat`, rangé à côté de l'autre.
- **Lumière** : la matière `light`, ou `glow=1.5` sur n'importe quelle pièce (0,5 un cadran, 1,5 un écran, 4 une ampoule). `f.light(at, colour, radius=)` éclaire aussi autour : l'objet a alors un `.prefab`, à poser dans la scène à la place du modèle. Pour éteindre dans le jeu : `renderer.MaterialGroup = "off"`, et couper la lumière.
- **`moss=.6`, `dust=.4`** sur `part` : mousse et poussière, seulement sur ce qui regarde le ciel.

Exemple : `recipes/lantern.py`.

## Plantes

`f.plant(6.5, 3.1, "tree")` fait un arbre entier (`tree`, `fir` ou `bush`), avec ses feuilles, la collision du tronc et deux versions légères pour le lointain. Le vent de s&box le fait bouger. Une autre `seed` donne une autre plante. Les feuilles sont des photos livrées avec Forge (chêne, orme, hêtre, érable, saule, sapin, pin). Exemples : `leafy_tree` (chêne, hêtre, bouleau), `fir`, `bush`. Le détail : `help plants`.

Pour les fougères, l'herbe ou les orties, `f.grown` prend une plante photographiée et la fait bouger au vent.

## Modèles, sols et ciels photographiés

`python ../forge fetch "wooden table"` cherche sur Poly Haven et ambientCG, où tout est libre de droits (CC0), et `fetch wooden_table_02` le range dans `forge/ref/` après contrôle, avec un `source.json` qui dit d'où il vient. Seuls les mots cherchés sont envoyés. Un modèle sert avec `f.scan`, une plante avec `f.grown`, un sol ou un ciel dans une scène. Au-delà de 300 Mo, il faut ajouter `--heavy`.

## Murs, angles et portes

`recipes/cabin.py` est une cabane en huit pièces (mur, fenêtre, porte qui s'ouvre, poteau, plancher, toit, bordure, coin) qui tombent sur la grille de l'éditeur : `make cabin:all`. `recipes/log_cabin.py` est une cabane en rondins sur la même grille, avec un toit à deux pentes en bardeaux, des pignons et une cheminée en pierres.

- **`f.joint(nom, at, way)`** dit où une pièce s'arrête. `look` et `make` vérifient qu'elle y arrive au millimètre et que son bout est le même que celui des pièces voisines ; sinon, ils disent laquelle et où.
- **Dans un lieu**, `s.build("cabin", ["+-+W+", "|. .|", "+-+D+"])` pose le bâtiment d'après son plan vu d'en haut. Les lettres : `help building`.

## Ce qui bouge

Exemple complet : `recipes/chest.py`. Dans `make(f)` :

```python
f.bone("lid", at=(-.286, 0, .36), apart=True)            # l'os tourne autour de ce point ; un parent et une pointe sont possibles
f.part(planche, "wood", bone="lid")                      # la pièce suit cet os (sinon : "root", qui ne bouge pas)
f.hull(couvercle, bone="lid")                            # sa collision aussi
f.clip("open", .9, {"lid": [(0, (0, 0, 0)), (.9, (0, -107, 0))]})      # secondes, puis degrés autour de x, y, z
f.clip("close", .7, {"lid": [(0, (0, -107, 0)), (.7, (0, 0, 0))]})
f.toggle("b_open", on="open", off="close")
```

- **`bone(nom, at, parent="root", tip=None, apart=False)`** : `apart=True` pour ce qui découvre un intérieur en bougeant (couvercle, porte, tiroir). Les faces cachées dessous sont gardées, et peintes comme si c'était ouvert.
- **`part(..., bone=("a", "b"))`** : la pièce plie entre plusieurs os, chaque point suit les plus proches (quatre au plus).
- **`clip(nom, secondes, gestes, loop=False, ease="smooth")`** : pour glisser au lieu de tourner, `{"lid": dict(move=[(0, (0, 0, 0)), (1, (.3, 0, 0))])}`, en mètres. Une fonction du temps (de 0 à 1) marche aussi.
- **`toggle(paramètre, on=, off=)`** : au repos, l'objet est à la fin de `off`. **`play(clip)`** : ce clip en continu (ventilateur, drapeau).
- Une boucle qui saute est une erreur ; une pièce qui passe sous le sol, un avertissement. Pour ce qui frotte : `swing_clear`.

Images en plus : `.forge/<nom>_clips.png` (six moments de chaque clip) et `.forge/<nom>_<clip>.gif`.
Fichiers en plus, dans le dossier du modèle : `.dmx` (forme avec os, et un par clip), `.skel`, `.anim`, `.ag` (le graphe) et `.prefab`, l'objet prêt à poser dans une scène, dont la collision suit les pièces. Dans le jeu :

```csharp
Renderer.Animation.Parameters.Set( "b_open", true );
```

C'est l'interface d'AnimGraph 2. L'ancienne, `Renderer.Set( "b_open", true )`, ne fait rien ici.

## Habiller et animer l'humain de s&box

Le corps reste celui de s&box, lu dans le jeu installé (trouvé tout seul par Steam, sinon `"game"` dans `forge.json`) : Forge n'écrit que le vêtement et les gestes. Exemple : `recipes/field_jacket.py`.

- **`b = f.person()`**, en premier, puis **`f.cloth("torso", "arms", "legs", cuts=[...], gap=.012)`** : un vêtement taillé dans la peau de ces zones, décollé d'elle. Chaque coupe `(place, direction)` enlève ce qui est au-delà ; `b.across("arm_lower_L", "hand_L", .92)` donne celle d'une manche. Prendre aussi la zone voisine (ici `legs`) et couper droit, sinon l'ourlet suit la peau.
- **`f.part(..., bone=b.bones, soft=.02)`** : la pièce suit le corps.
- **`b.gesture("wave", 2.4, [(0, {}), (.5, dict(right=(.2, -.3, 1.64), right_fist=0)), ...])`** : des poses à des instants, la main va à une place en mètres, le coude se plie seul, `right_hand="point"` donne sa forme à la main (`relaxed open fist point thumbs_up two three four ok pinch grip hook`). Joué sur le haut du corps par `b_wave`, pendant que les jambes marchent. `renderer.Animation.Parameters.Trigger("b_wave")` le joue une fois, `Set(..., true)` le répète.
- Fichiers en plus : `.clothing`, `.prefab` (l'humain habillé) et `.ag` (ses gestes par-dessus son graphe).

## Un personnage au squelette libre

Un robot, une machine à six pattes, un engin à roues : on dit où sont ses articulations, on accroche des pièces à ses os, et Forge calcule ses mouvements. Exemples complets : `recipes/robot.py` (deux jambes) et `recipes/crawler.py` (six pattes et un bras).

```python
c = f.creature((0, 0, .98))                                  # la place de l'os du corps, en mètres, x vers l'avant
c.bone("chest", (0, 0, 1.12), tip=(0, 0, 1.5))
c.bone("head", (0, 0, 1.62), "chest", tip=(0, 0, 1.85))
c.leg("leg", [(0, .14, .95), (.05, .16, .52), (-.05, .16, .12), (0, .16, 0)], toe=.18, heel=.1)      # hanche, genou, cheville, semelle
c.arm("arm", [(0, .28, 1.45), (-.04, .36, 1.15), (.06, .38, .88), (.08, .38, .72)])
c.part(cuisse, "paint", "c98a1b", bone="leg_1")              # dite à gauche, faite des deux côtés
c.act("greet", 2, [(0, {}), (.5, dict(arm_r=(.15, -.45, 1.75))), (2, {})])      # un geste à soi : la main va à cette place
c.moves(walk=1.25, run=3.4)                                  # repos, marche et course dans huit directions, saut, coup, sursaut, deux chutes
```

- Autant de jambes et d'articulations que voulu, `wheel` pour une roue, `tail` pour une antenne ou une queue, `piston` pour un vérin qui suit ses deux bouts.
- Les pieds sont posés d'abord, les jambes suivent : à la vitesse prévue, un pied posé ne glisse pas. Les chutes sont calculées avec le poids des pièces, sur un sol plat.
- En plus des fichiers habituels : `<nom>_player.prefab`, un joueur prêt à poser. Le `PlayerController` de s&box le fait marcher, courir, sauter et regarder. Dans une scène Forge : `s.player(0, 0, body="robot")`.
- Un geste passe par ses poses sans s'arrêter ; `hit=.4` dit quand un coup porte, et il y arrive à pleine vitesse ; la tête, les mains et les doigts suivent un peu après le reste. Comment faire un geste qui vit : `python ../forge help acting`.
- Dans le jeu : `renderer.Animation.Parameters.Trigger( "b_attack" )`, `"b_hurt"` quand il est touché, `"b_greet"` ou tout autre geste, `Set( "b_dead", true )` et `"b_dead_run"` pour les chutes.
- Le détail : `python ../forge help characters`. Une créature vivante part d'images, comme les animaux.

## Sculpter, draper, suspendre

- **`solid.sculpt(...)`** : des coups de pinceau sur un solide, comme sur de l'argile : creuser, ajouter, tirer, pincer, plisser, lisser, des deux côtés à la fois avec `mirror="y"`. Pour une tête de pierre, un rocher, un masque. Exemple : `recipes/stone_guardian.py`. `python ../forge help sculpting`.
- **`f.drape(1.9, 2.1, (0, 0, .84), on=caisses)`** : un vrai tissu qui tombe sur des objets, ou qui pend d'où on le tient (rideau, drapeau). Il est immobile dans le jeu. Exemple : `recipes/covered_crates.py`.
- **`f.hang(a, b, slack)`** et **`f.chain(...)`** : la courbe d'une corde ou d'une chaîne qui pend, et ses maillons. Exemple : `recipes/hanging_sign.py`. `python ../forge help hanging`.

## Armes, outils et objets en main

Une recette donne l'objet, les deux mains posées dessus, ses mouvements à la première personne et la façon dont les autres joueurs le voient porté. Les bras et le corps restent ceux de s&box, lus dans le jeu installé.

```python
h = f.held("pistol", grip=(-.0395, 0, .0985), trigger=(.041, 0, .083), muzzle=(.16, 0, .122), eject=(.05, -.012, .127), sight=(-.036, 0, .140))
h.fire(slide="slide", back=.034, hammer=("hammer", -38), trigger=("trigger", 12))
h.reload("magazine", way=(-.21, 0, -1), out=.13, seconds=1.8)
```

- L'objet se dessine comme il est tenu : canon ou tranchant vers +x, poignée vers le haut. **`grip`** : le creux entre le pouce et l'index pour une arme à feu, le milieu du manche pour le reste. Les doigts se ferment seuls jusqu'à toucher l'objet.
- Sortes : `pistol`, `smg`, `rifle`, `shotgun`, `melee`, `melee_two_handed`, `item`. Pour les armes longues, `left=(x, y, z)` dit où va la main gauche.
- Mouvements : **`fire`**, **`reload`**, **`swing`** (frapper), **`use`** (boire, utiliser), **`action`** (le sien). Tenir, sortir, ranger, courir et viser sont toujours faits.
- Images en plus : `.forge/<nom>_held.png` (ce que voit le joueur, la main des deux côtés, le corps qui porte l'objet) et les films des mouvements.
- Dans le jeu : mettre `<nom>.prefab` dans `StartingItems` d'un `BaseInventoryComponent` sur le joueur. `make` dépose une fois `Code/ForgeHeld.cs` dans le projet : balancement, visée, coup et utilisation. Dégâts, munitions et cadence se règlent sur le prefab. Les sons restent à donner. Pour essayer dans une scène Forge : `s.player(0, 0, third=False, holds=("service_pistol", "hatchet"))`, les touches 1 et 2 changent d'objet.
- Exemples : `service_pistol`, `hatchet`, `canteen`.

## Un lieu à parcourir

`python ../forge scene clearing` écrit une scène s&box complète depuis `scenes/clearing.py` (les siennes vont dans `forge/scenes/` du projet) : sol et collines, herbe, ciel, soleil, brume, pluie, objets posés sur le sol et joueur habillé. Faire les objets avec `make` d'abord. Relancer la commande réécrit la scène : si elle a été changée dans l'éditeur, une copie est gardée dans `.forge/scenes/`.

```python
def scene(s):
    s.ground(size=70, hills=1.1, flat=[(0, 0, 4.6)])       # mètres ; `flat` : des endroits plats
    s.sky("sunrise")                                       # day, overcast, sunrise, night
    s.put("chest", 1.9, -.4, turn=200, clear=(.60, .95))     # `clear` : pas d'herbe à travers le fond du coffre ouvert
    s.grass(per_m2=9)
    s.rain(.5)                                             # ou s.snow()
    s.wood([("fir", 3), ("leafy_tree_oak", 2, "dry")])     # un bois avec sa lisière et ses clairières
    s.strew("wild_fern", 22, "shade")                      # ce qui pousse à l'ombre, à la lisière, dans les creux, au bord du sentier
    s.player(-4.5, -3, turn=35)
    s.camera(-6.9, -6.2, up=1.7, look=(-.8, 1.0, .8))
```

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

Avertissements : trop de triangles, texture étirée ou presque vide, marquage caché ou trop petit pour être net, collision loin de ce qui est dessiné (mur invisible) ; et, pendant un mouvement (`look` et `make` seulement), une pièce qui en traverse une autre ou une articulation qui saute.
Il lit le `.obj` seul : il ne sait pas ce que la matière cache, ni ce que s&box en fait. La première erreur d'un modèle se regarde avant de corriger.

## Fichiers

`kit.py` formes, `sketch.py` croquis, `blend.py` fondus, `gaps.py` distances exactes, `drawing.py` plan coté, `looks.py` matières, `scan.py` modèles tout faits, `slivers.py` éclats trop fins pour un pixel, `marks.py` marquages, `pack.py` dépliage, cuisson et fichiers s&box, `sheet.py` images, `build.py` ce qui tourne dans Blender, `photo.py` images posées sur une pièce et leurs trous, `tumble.py` chutes calculées par la physique, `sculpt.py` coups de pinceau sur un solide, `drape.py` tissu qui tombe ou pend, `rig.py` os et clips, `dmx.py` et `graph.py` leurs fichiers, `motion.py` leurs images, `flesh.py` corps sculptés, `views.py` peau peinte par des images, `hair.py` poils découpés, `beast.py` gestes d'un quadrupède, `creature.py` personnages au squelette libre, `fall.py` chutes, `held.py` mains, prises et mouvements de ce qu'on tient, `compiled.py` squelette d'un modèle compilé de s&box, `scene.py` lieux (essai), `lod.py` versions de loin, `audit.py` contrôles (sans Blender), `compare.py` comparaison aux références et essais gardés (sans Blender), `inside.py` lignes à l'intérieur du contour (sans Blender), `plant.py` arbres et buissons, `leaves/` leurs feuilles photographiées, `wild.py` où poussent les choses dans un lieu, `fetch.py` modèles, sols et ciels libres de droits, `joints.py` raccords entre pièces (sans Blender), `common.py` projet et réglages, `skeleton.py` et `plain.py` articulations trouvées par SkinTokens (facultatif), `words.py` la commande `help`, `guide/` ses sujets, `page.py` et `web/` la page web (avec [three.js](https://threejs.org), licence MIT, texte à côté), `templates/` textes des `.vmdl` et `.vmat`, `recipes/` les exemples (`chest` s'ouvre, `boar` est un sanglier qui marche, court, charge et meurt, `water_pump` montre croquis, fondus, `sweep`, `scatter` et `swing_clear`, `wire_fence` une image trouée, `brick_wall` un mur qui s'écroule, `apple_bowl` un bol rempli, `stone_guardian` une tête sculptée, `covered_crates` une bâche tombée sur des caisses, `hanging_sign` une enseigne au bout de ses chaînes, `log_cabin` une cabane en rondins, `firewood` du bois fendu et une clôture).
Tests : `python tests/test_forge.py`, `test_rig.py`, `test_scene.py`, `test_creature.py`, `test_wild.py`, `test_render.py` et `test_skeleton.py`, sans Blender ; `python tests/test_shapes.py`, qui lance Blender lui-même.

## Vu dans s&box

Le 24/12/2026, moteur 26.12.18, dans un projet vierge avec les réglages par défaut : `weapon_crate` et la caisse de munitions du README compilent, à la bonne taille, avec leur collision et deux versions de loin.
Le 25/12/2026, même moteur : `jerrycan`, `jerrycan:rusty` et `barrel` compilent, à la bonne taille, avec leur collision ; le métal reflète le ciel et les creux sont ombrés.
Le même jour : `jerrycan` et `weapon_crate` avec leurs marquages, lisibles, à l'endroit et sur les bons côtés. Les textures fines arrivent avec un léger retard : une capture prise trop tôt est floue.
Le même jour : `chest` s'ouvre et se ferme, sa collision suit le couvercle ; `boar` marche, court, charge et meurt sans que ses pieds glissent, son poil est découpé, et ses versions de loin gardent des mèches entières. La scène `clearing` s'ouvre et se joue telle que Forge l'écrit : herbe partout sauf dans le coffre, joueur habillé qui marche, court et fait ses gestes.
Le même jour : `field_jacket` sur l'humain, sans trou ni peau qui traverse ; ses trois gestes se jouent une fois chacun pendant que les jambes marchent. Pas vu : la veste sur le corps féminin, ni ses versions de loin.
Le 26/12/2026 : `robot` et `crawler` joués avec le `PlayerController` : marche et course dans huit directions sans pied qui glisse, saut, regard, attaque, gestes par-dessus la marche, les deux chutes, lampes allumées. Restent : les pieds du robot peuvent se croiser un court instant quand il passe d'un coup de la course arrière au pas de côté, et glissent à la manette entre le côté et l'arrière.
Le même jour : `service_pistol`, `hatchet` et `canteen` en main, à la première et à la troisième personne : tir, visée, recharge, coups, gorgée, changement d'objet, jeter et ramasser. Pas vu : les armes longues, une créature qui porte un objet, le jeu à plusieurs. Soleil dans le dos, l'ombre du corps assombrit la main.
Le même jour : `lantern` (verre, flamme, lumière, groupe `off`), `leafy_tree`, `fir` et `bush` au vent par défaut du moteur (mouvement discret, feuilles attachées), et `cabin` montée par `s.build` : pas de trou entre les pièces, on entre et on sort par la porte. Avec le ciel `day`.
Pas encore vu dans s&box : les cordes de `barrel` et `weapon_crate` avec le tissu plus fin, les ciels `overcast` et `night`, `water_pump`, `basket`, `tarp`, `cover`, un marquage fait d'un logo, `lantern:mossy` avec le verre plus clair, et ces objets avec un shader à soi.

s&box ne signale pas un nom de réglage faux dans un `.vmat` : il compile, et la texture manque sans un mot. Après un changement de `templates/`, regarder le modèle dans le moteur, dans une scène avec un ciel (sans reflets, le métal est noir).

## Origine

La façon de travailler (recette courte, contrôles expliqués en mots, aperçu rapide) vient de [Bob](https://github.com/Bndrwe/bob), sous licence MIT ; Forge sbox est écrit à part, en Python pour Blender.
Le 25/12/2026, les nouveautés de Bob 1.3 utiles à un objet fixe ont été réécrites ici : croquis, fondus, découpes groupées, contrôles de jeu, `scatter`, `load`, plan coté. Laissés de côté : les formats STEP, USDZ et autres (s&box lit le `.obj`), les squelettes en FBX (Forge écrit les siens en DMX). Le dépliage de Bob existait déjà.
Le 26/12/2026, deux idées de Bob 1.3.1, réécrites ici : l'objet en une page web, et une aide par mot pour que l'IA lise moins.
Le 01/01/2027, trois idées de Bob 2.0, réécrites ici : la sculpture par coups de pinceau (`sculpt`), le tissu qui tombe ou pend (`drape`), les cordes et les chaînes qui pendent (`hang`, `chain`). Laissés de côté : l'eau, la neige et la pluie (s&box les fait dans le jeu), les corps mous, et son moteur lui-même : Blender reste celui de Forge sbox.
Le 31/12/2026 : les formes de la main viennent des angles mesurés sur les animations de [Handcraft](https://github.com/kevintngo/handcraft), de Kevin Ngo, sous licence MIT. Les règles de mouvement (le coup le plus rapide quand il porte, les parties l'une après l'autre) suivent des idées de [Blender Procedural Animation Skill](https://github.com/remi-kailli/blender-procedural-animation-skill), sous licence MIT, réécrites ici.

## Licence

[MIT](LICENSE) : chacun peut utiliser, modifier et redistribuer Forge sbox, y compris dans un projet commercial, en gardant le texte de la licence avec le code.
Les recettes d'exemple sont comprises, et les modèles que l'outil fabrique peuvent servir dans un jeu vendu, sans rien demander ni citer.
Une image, une police ou une forme venue d'ailleurs (`ref/`, `mark`, `load`) garde sa propre licence. SkinTokens et ses modèles ne sont pas dans ce dépôt : `skintokens install` les prend chez leurs auteurs.
