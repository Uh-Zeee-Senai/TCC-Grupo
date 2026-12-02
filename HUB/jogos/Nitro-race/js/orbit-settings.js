// Preferências locais de áudio e tela. Não armazena credenciais.
'use strict';
const orbitVolume = Number(new URLSearchParams(location.search).get('hub_volume') ?? .35);
const orbitMusic = document.getElementById('music');
if (orbitMusic) orbitMusic.volume = Number.isFinite(orbitVolume) ? Math.min(1, Math.max(0, orbitVolume)) : .35;
window.addEventListener('keydown', async event => {
  if (event.key !== 'F11') return;
  event.preventDefault();
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.querySelector('.container').requestFullscreen();
  } catch { /* O botão de tela cheia original continua disponível. */ }
});
