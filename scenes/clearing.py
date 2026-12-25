"""A clearing after the rain: a boar in the high grass, a chest at an old camp, a player in the field jacket."""


def scene(s):
    camp = (0, 0)
    s.ground(size=70, hills=1.1, rim=7, flat=[(*camp, 3.5), (9, 5, 1.5)], bare=.4)
    s.sky("sunrise")
    s.put("chest", 1.2, .6, turn=200)
    s.put("jerrycan", .2, 1.5, turn=35)
    s.put("weapon_crate", -1.2, 1.4, turn=-15)
    s.put("barrel", -1.9, .2)
    s.put("sandbag_wall", 2.6, -1.8, turn=60)
    s.put("boar", 9, 5, turn=215)
    s.grass(per_m2=9)
    s.rain(.5)
    s.lamp(-.3, .2, up=.5, radius=5)
    s.player(-4.5, -3.0, turn=35, wears=("field_jacket", "trousers/jeans/jeans", "shoes/boots/army_boots"))
    s.camera(-4.6, -5.4, up=1.6, look=(2, 1.2, .5))
