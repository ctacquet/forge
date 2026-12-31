# Movements that live: blows, gestures, reactions

For `c.act` (a character), `b.gesture` (the human) and what you write by hand with them. Write the poses; Forge does the rest:

- It goes through the poses **without stopping** at each one. To hold one, say it twice: `(.5, up), (1.4, up)`.
- `hit=.4` (or `(.4, .7)`): the key where a blow, a stamp or a snap lands. It gets there at full speed and stops dead. Without it a blow slows down before it lands, and reads as a push.
- The chest follows the body, the head the chest, the hand its arm, and the fingers close from the little one to the thumb, a few hundredths of a second apart. `late=0`: all at once; `late=2`: heavier, softer.

## Before the poses

Say in one line what it does and why ("it hears something behind it"). Then three to five poses, no more:

1. **Before**: a small move the other way. Down before up, back before ahead. .15 to .35 s; longer for what is heavy.
2. **The action**: the pose one must recognise in a black silhouette. Hands away from the trunk, the two sides not alike.
3. **After**: a little too far, then back. What is heavy stops last.
4. **Rest**.

- **Weight** comes from the body, not from the arms: the chest or the body leads, and goes down before it goes up.
- **How long**: a blow .3 to .5 s before it lands, .3 to .5 after; a reaction to a shot is there within .1 s; a gesture that is read (salute, point) is held .5 s at least.
- **An arm that goes from one side to the other** passes in front of the chest, never near its shoulder, where the elbow flips: add a pose on the way.
- One thing at a time. A movement that has everything moving says nothing.

## The hands of the human

`right_hand=` and `left_hand=` in a pose of `b.gesture`: `relaxed open fist point thumbs_up two three four ok pinch grip hook`.
`right_fist=0` to `1` still closes them all together. The palm must look the right way too: `right_fingers`, `right_palm`.

```python
up = dict(right=(.30, -.30, 1.35), right_elbow=(-.2, -.6, -1), right_fingers=(1, .2, 0), right_palm=(0, 1, 0), right_hand="thumbs_up")
b.gesture("approve", 1.8, [(0, {}), (.4, up), (1.2, up), (1.8, {})])
```

## What `look` says

- `goes 3.2 cm into`: two parts that do not touch at rest go through each other during that clip. Move the hand, or give the arm a pose on the way. Under 1 cm it says nothing. Not measured on a skin that bends, nor in falls: look at those.
- `a jolt`: a joint turns by itself in a single frame.
- Then open `.forge/NAME_CLIP.gif`. Name what leaves first and what stops last: if it is everything together, it is stiff; if nothing ever stops, it wriggles.
