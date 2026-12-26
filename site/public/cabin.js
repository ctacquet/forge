// The cabin built from a plan, as s.build() does in scene.py: one letter for each corner, side and square.
import { dressed, THREE } from './viewer.js';

const GRID = 96 * .0254;                                        // metres from one post to the next
/** [piece, forward, left, turn in degrees] for each piece of the plan. */
export function pieces(rows) {
  const todo = [], get = (i, j) => rows[i]?.[j] ?? ' ', wide = rows[0]?.length || 0;
  for (let i = 0; i < rows.length; i++) for (let j = 0; j < wide; j++) {
    const a = (rows.length - 1) / 4 * GRID - i * GRID / 2, b = (wide - 1) / 4 * GRID - j * GRID / 2, what = get(i, j);
    if (i % 2 && j % 2) {
      if (what !== ' ') todo.push(['floor', a, b, 0]);
      if (what === '.') todo.push(['roof', a, b, 0]);
    } else if (i % 2 === j % 2) {
      if (what === '+') todo.push(['post', a, b, 0]);
      const round = new Set([-1, 1].flatMap(p => [-1, 1].map(q => get(i + p, j + q))));
      if (round.has('.') && round.size > 1) todo.push(['cap', a, b, 0]);
    } else {
      const [front, back] = j % 2 ? [get(i - 1, j), get(i + 1, j)] : [get(i, j - 1), get(i, j + 1)], side = j % 2 ? 0 : 90;
      if (what !== ' ') todo.push([{ W: 'window', D: 'door' }[what] || 'wall', a, b, side + 180 * (front !== ' ' && back === ' ')]);      // the outside of a wall is where there is no floor
      if ((front === '.') !== (back === '.')) todo.push(['rim', a, b, side + 180 * (front === '.')]);
    }
  }
  return todo;
}
const ready = {};
export async function raised(rows) {
  const todo = pieces(rows), all = new THREE.Group();
  const made = await Promise.all(todo.map(([piece]) => ready[piece] ??= dressed(piece === 'wall' ? 'cabin' : `cabin_${piece}`)));
  made.forEach((o, n) => {
    const [, a, b, turn] = todo[n], one = o.clone();
    one.position.set(b, 0, a);                                  // the recipe's x forward and y left are z and x here
    one.rotation.y = turn * Math.PI / 180;
    all.add(one);
  });
  return all;
}
