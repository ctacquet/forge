// The page of Tripo: the films, and the two boars side by side.
import { at } from './viewer.js';
import { $, el, films, press, T, wiper } from './common.js';

films($('film'), $('acts'), [['walk', ['Walk', 'Marche']], ['run', ['Run', 'Course']], ['charge', ['Charge', 'Charge']], ['fall', ['Fall', 'Chute']], ['fall-run', ['Fall at a run', 'Chute en course']]], k => 'tripo-' + k);
{
  wiper($('duel'));
  const [tripo, ours] = $('duel').querySelectorAll('img');
  const angles = [['side', ['Side', 'De côté']], ['head', ['Head', 'La tête']], ['fur', ['Coat', 'Le poil']], ['back', ['Back', 'De dos']], ['mesh', ['Triangles', 'Triangles']]];
  angles.forEach(([key, words], i) => {
    const b = el('button', { type: 'button', onclick: () => { press($('angles'), b); tripo.src = at(`img/versus-${key}-tripo.webp`); ours.src = at(`img/versus-${key}-forge.webp`); } });
    b.setAttribute('aria-pressed', !i);
    $('angles').append(b);
    b.textContent = T(words);
  });
}
