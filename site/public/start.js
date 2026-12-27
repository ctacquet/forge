// The page to get started: the request to paste in an assistant.
import { $, el, press, T } from './common.js';

{
  const wishes = [['an army ammunition box from the 1960s, 30 × 15 × 19 cm. Green metal, paint worn at the corners, a little rust at the foot. Hinged lid, handle on top, CAL .50 stencilled on the side', "une caisse de munitions de l'armée, années 1960, 30 × 15 × 19 cm. Métal vert, peinture usée aux angles, un peu de rouille au pied. Couvercle à charnière, poignée dessus, CAL .50 au pochoir sur le côté", ['army ammunition box, in detail', "caisse de munitions, en détail"]], ['a rusty fuel tank on two steel cradles', 'une cuve à fuel rouillée sur deux berceaux en acier'], ['a wooden workbench with a vise', 'un établi en bois avec un étau'], ['a dented road sign on a leaning post', 'un panneau routier cabossé sur un poteau penché'], ['a walking mine robot, 2 m tall, yellow paint and pistons, that greets when I ask', 'un robot de mine qui marche, 2 m de haut, peinture jaune et vérins, qui salue quand je le demande', ['walking robot', 'robot qui marche']], ['a rusty crowbar held in one hand, that strikes from both sides', 'un pied-de-biche rouillé tenu à une main, qui frappe des deux côtés', ['crowbar in hand', 'pied-de-biche en main']], ['a weathered stone lion, 1.30 m tall. Use Tripo, I have an account, and tell me the cost first', "un lion en pierre abîmé, 1,30 m de haut. Utilise Tripo, j'ai un compte, et dis-moi le coût d'abord", ['stone lion, with Tripo', 'lion en pierre, avec Tripo']]];
  const wish = $('wish');
  let which = 0;
  const draw = () => {
    const what = wish.value.trim().replace(/\.$/, '') || '...';
    $('prompt').textContent = T([
      `Install Forge sbox if it isn't there yet: download https://github.com/ctacquet/forge/releases/latest/download/forge.zip and unzip it next to this s&box project, then install its requirements.txt.\nRead its AGENTS.md and follow it.\nThen make this prop for my game: ${what}.\nIf something that matters is missing, ask me before you model.\nWork with "look" until there are no errors and the picture is right, show me the picture, and run "make" once I agree.`,
      `Installe Forge sbox s'il n'est pas encore là : télécharge https://github.com/ctacquet/forge/releases/latest/download/forge.zip et décompresse-le à côté de ce projet s&box, puis installe son requirements.txt.\nLis son AGENTS.md et suis-le.\nFabrique ensuite cet objet pour mon jeu : ${what}.\nS'il manque quelque chose d'important, demande-moi avant de modéliser.\nTravaille avec « look » jusqu'à ce qu'il n'y ait plus d'erreur et que l'image soit bonne, montre-moi l'image, et lance « make » quand je suis d'accord.`]);
  };
  wish.oninput = () => { which = -1; press($('chips'), null); draw(); };
  wish.value = T(wishes[which]);
    $('chips').replaceChildren(...wishes.map((w, i) => { const b = el('button', { type: 'button', textContent: T(w[2] || w), onclick: () => { which = i; wish.value = T(w); press($('chips'), b); draw(); } }); b.setAttribute('aria-pressed', i === which); return b; }));
  draw();
}
