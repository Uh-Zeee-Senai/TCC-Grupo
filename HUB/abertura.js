// A abertura e o carregamento do catálogo acontecem em paralelo.
(() => {
  const played = 'orbit.abertura.v1';
  try { if (sessionStorage.getItem(played)) return; } catch {}
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

  const dialog = document.getElementById('abertura');
  const video = document.getElementById('abertura-video');
  const sound = document.getElementById('abertura-som');
  let done = false;
  let timer;
  let lastTime = -1;

  function finish() {
    if (done) return;
    done = true;
    clearTimeout(timer);
    video.pause();
    video.removeAttribute('src');
    video.load();
    dialog.close();
    try { sessionStorage.setItem(played, '1'); } catch {}
    document.getElementById('main').focus({preventScroll:true});
  }
  function watchdog() {
    if (!done) {
      clearTimeout(timer);
      timer = setTimeout(finish, 3500);
    }
  }
  document.getElementById('abertura-pular').addEventListener('click', finish);
  sound.addEventListener('click', () => {
    video.muted = !video.muted;
    sound.textContent = video.muted ? 'Ativar som' : 'Desativar som';
    sound.setAttribute('aria-pressed', String(!video.muted));
  });
  dialog.addEventListener('cancel', event => { event.preventDefault(); finish(); });
  video.addEventListener('ended', finish);
  video.addEventListener('error', finish);
  video.addEventListener('timeupdate', () => {
    if (video.currentTime !== lastTime) {
      lastTime = video.currentTime;
      watchdog();
    }
  });
  dialog.showModal();
  video.src = 'media/abertura.mp4';
  watchdog();
  video.play().catch(finish);
})();
