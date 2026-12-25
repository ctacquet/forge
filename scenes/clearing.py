"""A clearing after the rain: a boar in the high grass, a chest at an old camp, a player in the field jacket."""


def scene(s):
    camp = (0, 0)
    s.ground(size=70, hills=1.1, rim=7, flat=[(*camp, 4.6)], bare=.4)
    s.sky("sunrise")
    s.put("chest", 1.9, -.4, turn=200, clear=(.60, .95))
    s.put("jerrycan", .2, 1.5, turn=35)
    s.put("weapon_crate", -1.2, 1.4, turn=-15)
    s.put("barrel", -1.9, .2)
    s.put("sandbag_wall", 2.6, -1.8, turn=60)
    s.put("boar", -2.2, 3.9, turn=200)
    s.grass(per_m2=9)
    s.rain(.5)
    s.lamp(-.3, .2, up=.5, radius=5)
    s.player(-4.5, -3.0, turn=35, wears=("field_jacket", "trousers/jeans/jeans", "shoes/boots/army_boots"))
    s.camera(-6.9, -6.2, up=1.7, look=(-.8, 1.0, .8))
