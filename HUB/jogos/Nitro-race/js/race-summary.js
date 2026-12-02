import { RaceCareer } from './career.js';

const byId = id => document.getElementById(id);
const fromHub = new URLSearchParams(location.search).has('hub_volume');
let career, selectedMenu, changedTrack = false;
const clock = ms => {
  const total = Math.round(ms / 10);
  return Math.floor(total / 6000) + ':' + String(Math.floor(total / 100) % 60).padStart(2, '0')
    + '.' + String(total % 100).padStart(2, '0');
};

function showBest() {
  const record = career?.profile?.records?.[byId('track-choice').value];
  byId('track-best').textContent = record
    ? 'Melhor tempo ' + clock(record.bestTime) + ' · ' + record.races + ' corrida(s)'
    : 'Três voltas · cinco adversários';
}
async function connect() {
  if (!window.pywebview?.api?.save_result) return;
  career ||= new RaceCareer(window.pywebview.api);
  try {
    const saved = await career.load();
    const choice = byId('track-choice');
    if (!changedTrack && selectedMenu?.state === 'title' && [...choice.options].some(o => o.value === saved.lastTrack)) {
      choice.value = saved.lastTrack;
      selectedMenu.selectedOptions[0] = saved.lastTrack;
    }
    showBest();
  } catch (error) { byId('track-best').textContent = error.message; }
}
export function prepareGrid(menu) {
  selectedMenu = menu;
  const choice = byId('track-choice');
  choice.onchange = () => { changedTrack = true; menu.selectedOptions[0] = choice.value; showBest(); };
  byId('grid-start').onclick = () => window.dispatchEvent(new CustomEvent('nitro:start'));
  window.addEventListener('pywebviewready', connect);
  connect();
}
export function startGrid() { byId('track-grid').hidden = true; }

export function showFinish(result, trackName) {
  const panel = byId('race-result'), status = byId('result-status');
  const retry = byId('retry-save'), replay = byId('race-again');
  byId('finish-track').textContent = trackName;
  byId('finish-place').textContent = result.place + 'º lugar';
  byId('finish-stats').textContent = clock(result.elapsed) + '   ·   ' + result.score.toLocaleString('pt-BR') + ' pontos';
  panel.hidden = false;
  async function save() {
    replay.disabled = true;
    retry.hidden = true;
    status.textContent = 'Salvando no MID Launcher…';
    try {
      if (!career) await connect();
      if (!career) throw Error('A conexão com o launcher está indisponível.');
      await career.finish(result);
      status.textContent = 'Resultado salvo no seu perfil.';
    } catch (error) {
      status.textContent = error.message;
      retry.hidden = false;
    } finally { replay.disabled = false; }
  }
  replay.onclick = () => location.reload();
  retry.onclick = save;
  if (fromHub) save();
  else status.textContent = 'Partida avulsa';
  panel.focus();
}
