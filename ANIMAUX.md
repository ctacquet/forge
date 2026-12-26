# Faire un animal : des images d'abord

Un animal sculpté de mémoire ne ressemble à rien. Le premier sanglier de Forge a été fait ainsi, avec une fourrure en couches : il a été refusé, à raison.
Le second part de deux planches dessinées par Nano Banana 3, un modèle d'images : la forme est calée dessus, la peau est peinte avec, et les soies sont des bandes découpées.
Exemple complet : `recipes/boar.py`, et ses planches dans `recipes/ref/boar.*.jpg`.

La méthode vaut pour tout ce qui se sculpte : animal, monstre, statue, visage. Un objet fait de pièces (caisse, pompe) s'en passe : une photo dans `ref/` suffit (voir le README).

## 1. Demander les planches

Deux images au format 16:9, en 4K si possible (2K suffit pour un petit animal), sur fond gris uni, sans ombre :

1. **le corps** : de côté, de face, de dos et de dessus, le même animal à la même échelle, et trois carrés de pelage de près ;
2. **la tête** : de côté, de trois quarts, de face et de dessus, avec la première planche donnée en référence, pour que ce soit le même animal.

Où : n'importe quel accès à Nano Banana 3 (Gemini, une API, ElevenLabs, ...). D'abord un abonnement qui le comprend déjà : l'application Gemini va jusqu'à 2K, en 16:9, sans rien de plus à payer. Pour la 4K, compter 6 à 8 centimes par image sur ElevenLabs en décembre 2026. Une IA qui suit ce guide demande avant de dépenser.

Pour le corps (remplacer ce qui est entre crochets) :

> A technical model sheet for a realistic 3D game animal: one [adult male European wild boar (Sus scrofa)], photorealistic, the same animal in four views on one plain neutral mid-grey background. From left to right, in one row, all at exactly the same scale and standing on the same ground line: 1) exact side view, facing left, orthographic, no perspective; 2) exact front view; 3) exact rear view; 4) exact top view seen from straight above, body horizontal, head to the left. The animal stands still in a neutral pose: four legs vertical and straight under the body, the near and far legs slightly offset so that all four can be seen, head carried naturally low and level, mouth closed, tail hanging. True anatomy: [massive high shoulders, short thick neck, long straight snout ending in a flat disc, slim lower legs, two toes and two dew claws]. Coat: [coarse dark grey-brown bristles with paler tips, a crest along the spine, almost black legs]. Under the row, three square close-ups of the coat: [shoulder bristles, flank bristles, lower leg with the hoof]. Flat, soft, even studio lighting from all sides, no cast shadows, no dark underside, natural colours, sharp focus everywhere, every hair clump readable. No text, no lines, no labels, no other object.

Pour la tête, avec la planche du corps en référence :

> The attached reference is the model sheet of a [wild boar]: it gives the exact animal. Create a second technical sheet of the same animal, only its head and neck, large, on the same plain neutral mid-grey background. Four views in one row, all at exactly the same scale and height, evenly spaced, without touching: 1) exact side view facing left, orthographic; 2) three-quarter view facing left; 3) exact front view, perfectly symmetrical; 4) exact top view seen from straight above, snout pointing down. Keep the same head as in the reference. Neck cut cleanly behind the ears. Flat, soft, even studio lighting from all sides, no cast shadows, sharp focus everywhere. No text, no lines, no labels.

Pour un animal à longue crinière ou à poil très long, demander aussi une version tondue : l'anatomie se lit dessus, et la version poilue sert aux mèches.

**Regarder les planches avant de modeler.** À refaire, trois essais au plus : une vue en perspective, une patte cachée, deux vues à des tailles différentes, une ombre au sol marquée, une oreille coupée. On corrige dans la même conversation : « same sheet, same animal, but ... ».

## 2. Mesurer

Découper chaque vue dans `ref/<recette>.<vue>.jpg` et choisir l'échelle : une vraie mesure (longueur de l'animal) donne le nombre de pixels par mètre.
Noter ensuite, en pixels, le sol, le museau, les yeux, les oreilles, le garrot, le dos, la croupe, le ventre, puis l'avant et l'arrière de chaque patte à quatre hauteurs. La vue de face donne les largeurs. Le poil dépasse la peau de 1 à 3 cm : sculpter la peau.
La tête est plus grande sur sa planche : son échelle est le rapport entre deux distances vues sur les deux (œil et bout du museau).

## 3. Sculpter

```python
b = f.quadruped(hips=..., chest=..., neck=..., head=..., nose=..., tail=..., hind=..., front=...)      # les articulations
L = f.limb
skin = f.flesh(
    L((-.71, 0, .60, .10, .12, .12), ..., (.66, 0, .50, .05, .07, .06, 2.6), end=.03),                 # croupe à museau
    L((.10, .09, .62, .10, .12, .13), ..., (.07, .108, .06, .035, .042, .038), toward=(1, 0, 0)),      # patte avant gauche
    L((.48, .10, .70, .016, .016, .016), (.45, .11, .70, .016, .016, .016), round=.02, cut=True),      # orbite, creusée
    round=.06, voxel=.010, tris=9500, name="skin")
```

- **`limb`** : des sections `(x, y, z, demi-largeur, devant, derrière, carrure)`. « Devant » est du côté de `toward` : le haut pour un tronc, l'avant pour une patte. Le passage d'une section à l'autre est lisse. `end=` aplatit les bouts, sinon ils sont ronds et dépassent.
- Tout se fait à gauche ou au milieu : la droite est le miroir.
- Muscles et os sont de petits `limb` posés dans la masse ; narines, bouche et orbites sont creusées avec `cut=True`.
- Yeux, défenses, sabots, disque du nez et oreilles sont des pièces à part, plus fines.

Commencer par le contour : `look` avec les vues détourées, ou une image de côté et de face à côté de la planche. Corriger la plus grosse erreur, recommencer. Ne passer à la peau que quand la forme seule, en gris, se reconnaît.

## 4. Peindre avec les planches

```python
side = f.view("boar.left.jpg", "left", at=(900, 1170), place=(0, 0, 0), scale=1150, where=lambda x, y, z: ...)
f.part(skin, "picture", views=[side, head, face, back, top], wear=0, dirt=0, smooth=80, bone=b.bones, soft=b.soft)
```

`at` est le pixel où tombe le point `place` du modèle, `scale` les pixels par mètre. Chaque vue peint ce qui lui fait face, et `where` dit où on lui fait confiance : la planche de la tête pour la tête, le dos pour la croupe, le dessus pour l'échine.
Le fond gris est remplacé par la couleur la plus proche. `clear=[(x0, y0, x1, y1)]` efface ce qui n'est pas de la peau : une défense, l'iris. Les clairs et les sombres de l'image donnent aussi le relief.
Une image contient déjà sa lumière : éclairée une seconde fois dans le jeu, elle pâlit. `shade=.8` l'assombrit et `rich=1.2` ravive ses couleurs ; ce sont les réglages par défaut.

L'œil ne se peint pas : il ne ferait qu'une dizaine de pixels, flous. Globe, iris, pupille et paupières sont des formes, posées dans l'orbite.

## 5. Le poil

```python
f.hair("skin", 640, long=.08, lie=(-1, 0, -.4), wide=.042, lift=.14, where=lambda x, y, z: ...)
```

Des bandes étroites et découpées, posées sur la peau, qui prennent la couleur de l'endroit où elles poussent. `lie` est le sens du poil, `lift` ce qui décolle, `where` la densité. Longueur, largeur et sens peuvent être des fonctions de la place.

- La peau peinte fait l'essentiel : les bandes cassent le contour et donnent l'épaisseur. En mettre peu sur la figure, et rien autour des yeux.
- Une série par rôle : flancs, crête, gorge et ventre, pattes, queue, bord des oreilles.
- Compter 8 triangles par bande avec `steps=2` : 1 500 bandes font 12 000 triangles.
- De loin, Forge retire des mèches entières et élargit celles qui restent. La simplification automatique de s&box les couperait en miettes : elle est désactivée pour ces modèles.
- Pas de fourrure en couches (`fur.shader`) pour un animal à soies : de près, elle fait des perles.

## 6. Bouger

`b.idle()`, `b.walk(pas, secondes)`, `b.run(...)`, `b.attack(...)`, `b.death(...)`, puis `b.play()` écrit le graphe d'AnimGraph 2. Dans le jeu :

```csharp
Renderer.Animation.Parameters.Set( "move_groundspeed", vitesse );      // unités par seconde : la marche et la course se règlent seules
Renderer.Animation.Parameters.Trigger( "b_attack" );                   // une fois ; Set( ..., true ) recommencerait sans fin
Renderer.Animation.Parameters.Set( "b_dead", true );               // touché debout ; en pleine course : "b_dead_run" à la place
```

La mort n'est pas dessinée, elle est calculée (`fall.py`) : le poids de chaque os, les butées des articulations, les muscles qui lâchent l'un après l'autre et le sol. `b.death()` s'écrit après la peau (`f.part`), car l'animal tombe sur elle, et après `b.run(...)`, dont `death_run` part. Le corps avance dans l'animation même : au moment de la mort, le jeu arrête de déplacer l'animal. Garder `move_groundspeed` à sa valeur 0,3 s de plus : remis à 0 tout de suite, l'animal se redresse un instant avant de tomber. Le sol est supposé plat.

## 7. Regarder avant de montrer

- Le modèle à côté de la planche, de côté et de face, à la même taille : quelqu'un qui ne connaît pas le projet doit dire le nom de l'animal en une seconde.
- La figure de près : l'œil est dans son orbite, les défenses sortent des lèvres, aucune tache grise du fond.
- Les racines des mèches : pas de bord droit, qui ferait des plumes.
- Un tour complet de la marche et de la course : les pieds ne glissent pas, le ventre ne se plie pas.
- Puis dans s&box, dans une scène avec un ciel.

Une correction reçue se note avec `rule "..."`, tout de suite.
