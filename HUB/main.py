"""Entrada desktop. Execute: python HUB/main.py"""
import importlib.util
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import threading

from hub_core import HubError, HubStore, api_result
from hub_server import GameServer
from hub_integrations import ExternalCatalog

BASE_DIR = Path(__file__).resolve().parent


class GameBridge:
    """Ponte exclusiva do jogo HTML local, sem acesso à administração."""
    def __init__(self, store, token):
        self._store, self._token = store, token

    @api_result
    def submit_score(self, score, mode="solo"):
        return self._store.submit_score(self._token, score, mode)

    @api_result
    def load_progress(self):
        return self._store.load_progress(self._token)

    @api_result
    def save_progress(self, progress):
        return self._store.save_progress(self._token, progress)


    @api_result
    def save_result(self, progress, score, mode="solo"):
        return self._store.save_result(self._token, progress, score, mode)


class HubAPI:
    def __init__(self, store, server, webview):
        self._store, self._server, self._webview = store, server, webview
        self._window = None
        self._processes = {}
        self._children = {}
        self._browser_host = None
        self._fullscreen = True
        self._launch_lock = threading.Lock()
        self._closing = False
        self._shutdown = threading.Event()
        self._catalog = ExternalCatalog(store)

    @api_result
    def bootstrap(self):
        with self._store.lock:
            active = [{"game_id": s["game_id"], "nickname": s["nickname"]} for s in self._store.sessions.values()]
        with self._store.connect() as db:
            audio = db.execute("SELECT value FROM meta WHERE key='audio'").fetchone()
        return {"audio": json.loads(audio[0]) if audio else None, "games": self._store.games(), "admin": self._store.admin_user(),
                "setup_required": self._store.setup_required(),
                "assistant_ready": bool(os.environ.get("OPENAI_API_KEY")),
                "fullscreen": self._fullscreen, "active": active,
                "statistics": self._store.statistics(30), "integrations": self._catalog.status()}

    @api_result
    def set_audio_preferences(self, values):
        if not isinstance(values, dict) or set(values) != {'music','track','volume','game_volume'}:
            raise HubError('Preferências de áudio inválidas.')
        if type(values['music']) is not bool or values['track'] not in ('orbit','circuit'):
            raise HubError('Trilha inválida.')
        for key in ('volume','game_volume'):
            if type(values[key]) not in (float, int) or not 0 <= values[key] <= 1:
                raise HubError('Volume inválido.')
        with self._store.connect() as db:
            db.execute("INSERT INTO meta(key,value) VALUES('audio',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                       (json.dumps(values),))
        return True

    @api_result
    def statistics(self, days=30):
        return self._store.statistics(days)

    @api_result
    def global_ranking(self):
        return self._store.global_ranking()

    @api_result
    def player_profile(self, nickname, password, game_id):
        return self._store.player_profile(nickname, password, game_id)

    @api_result
    def admin_dashboard(self, days=30):
        return self._store.admin_dashboard(days)

    @api_result
    def set_user_enabled(self, user_id, enabled):
        return self._store.set_user_enabled(user_id, enabled)

    @api_result
    def search_external(self, provider, query):
        return self._catalog.search(provider, query)

    @api_result
    def apply_external_cover(self, game_id, provider, query, result_id):
        return self._catalog.apply_cover(game_id, provider, query, result_id)

    @api_result
    def register(self, nickname, password):
        return self._store.register(nickname, password)

    @api_result
    def setup_admin(self, nickname, password):
        return self._store.setup_admin(nickname, password)

    @api_result
    def login_admin(self, nickname, password):
        return self._store.login_admin(nickname, password)

    @api_result
    def logout_admin(self):
        self._store.logout_admin()

    @api_result
    def save_game(self, data):
        return self._store.save_game(data)

    @api_result
    def delete_game(self, game_id):
        return self._store.delete_game(game_id)

    @api_result
    def ranking(self, game_id, mode="solo"):
        return self._store.ranking(game_id, mode)

    @api_result
    def audit(self):
        return self._store.audit()

    @api_result
    def assistant(self, message):
        return self._store.assistant(message)

    @api_result
    def toggle_fullscreen(self):
        self._window.toggle_fullscreen()
        self._fullscreen = not self._fullscreen
        return self._fullscreen

    @api_result
    def launch(self, game_id, nickname, password, options=None):
        with self._launch_lock:
            if self._closing:
                raise HubError("O launcher está encerrando.")
            if options is None:
                options = {}
            if not isinstance(options, dict):
                raise HubError('Configuração de áudio inválida.')
            volume = options.get('game_volume', 0.35)
            if type(volume) not in {int, float} or not 0 <= volume <= 1:
                raise HubError('Volume inválido.')
            token, game, user = self._store.begin_play(game_id, nickname, password)
            try:
                if game["tipo"] in {"python_gui", "python_terminal"}:
                    if game["tipo"] == "python_gui" and game["integration"] == "ready" and importlib.util.find_spec("pygame") is None:
                        raise HubError("Instale pygame-ce no Python que abriu o MID Launcher para jogar este arcade.")
                    path = self._store.safe_path(game["caminho"], "jogos", {".py"})
                    env = os.environ.copy()
                    for key in list(env):
                        if any(word in key.upper() for word in ("KEY", "TOKEN", "SECRET", "PASSWORD")):
                            env.pop(key, None)
                    env.update(PYTHONPATH=str(BASE_DIR), HUB_SESSION_TOKEN=token, HUB_PLAYER=user["nickname"], HUB_GAME_ID=game_id,
                               HUB_SCORE_URL=f"{self._server.url}/score", PYTHONIOENCODING="utf-8")
                    env['HUB_MUSIC_FILE'] = str(BASE_DIR / 'audio' / 'suspense.wav')
                    env['HUB_MUSIC_VOLUME'] = str(volume)
                    args = [sys.executable, str(path)]
                    if game["tipo"] == "python_terminal":
                        args = [sys.executable, str(BASE_DIR / "console_tk.py"), str(path), game["titulo"]]
                    log = open(self._store.database.parent / "games.log", "a", encoding="utf-8")
                    try:
                        process = subprocess.Popen(args, cwd=path.parent, env=env, stdout=log, stderr=log)
                    finally:
                        log.close()
                    self._processes[token] = process
                    threading.Thread(target=self._watch, args=(token, process), daemon=True).start()
                else:
                    bridge = None
                    if game["tipo"] == "html_local":
                        path = self._store.safe_path(game["caminho"], "jogos", {".html"})
                        url = self._server.game_url(path)
                        url += '?hub_volume=' + str(volume)
                        bridge = GameBridge(self._store, token)
                    else:
                        url = game["url"]
                    if self._browser_host:
                        window = self._browser_host.open(url, bridge)
                        self._children[token] = window
                        threading.Thread(target=self._wait_browser, args=(token, window), daemon=True).start()
                    else:
                        window = self._webview.create_window(game["titulo"], url=url, js_api=bridge,
                                                             width=1200, height=800, min_size=(640, 400))
                        self._children[token] = window
                        window.events.closed += lambda: self._finish_window(token)
                return {"message": f"Partida iniciada: {game['titulo']}", "nickname": user["nickname"]}
            except Exception:
                self._store.end_play(token, "failed")
                raise

    def _wait_browser(self, token, window):
        try:
            code = window.wait()
        except OSError:
            code = 1
        self._store.end_play(token, 'failed' if code else 'finished')
        self._children.pop(token, None)

    def _finish_window(self, token):
        self._store.end_play(token)
        self._children.pop(token, None)

    def _watch(self, token, process):
        code = process.wait()
        self._store.end_play(token, "finished" if code == 0 else "failed")
        self._processes.pop(token, None)

    def _close(self):
        self._shutdown.set()
        with self._launch_lock:
            self._closing = True
            with self._store.lock:
                for token in list(self._store.sessions):
                    self._store.end_play(token, "interrupted")
            for token, process in list(self._processes.items()):
                try:
                    if process.poll() is None:
                        if os.name == "nt":
                            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                           creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)
                        else:
                            process.terminate()
                except (OSError, subprocess.TimeoutExpired):
                    logging.exception("Não foi possível encerrar um processo de jogo")
            for token, window in list(self._children.items()):
                window.destroy()
            self._store.logout_admin()
        self._server.close()

    def _maintenance(self):
        while not self._shutdown.wait(15):
            try:
                self._store.checkpoint()
            except Exception:
                logging.exception('Falha ao persistir o tempo da partida')


def run(database):
    try:
        import webview
    except ImportError:
        webview = None
    logging.basicConfig(filename=database.parent / "hub.log", level=logging.ERROR, encoding="utf-8")
    store = HubStore(BASE_DIR, database)
    server = GameServer(store)
    api = HubAPI(store, server, webview)
    url = server.url + "/_hub/index.html"
    if not webview or "--browser" in sys.argv:
        from browser_host import BrowserHost
        try:
            host = BrowserHost(server.url)
            server.http.browser_host = api._browser_host = host
            window = host.open(url, api, launcher=True)
            threading.Thread(target=api._maintenance, daemon=True).start()
            if window.wait() != 0:
                raise HubError('O navegador não conseguiu abrir a janela do MID Launcher. Verifique a instalação do Edge ou Chrome.')
        finally:
            api._close()
        return
    window = webview.create_window("MID Launcher", url=url, js_api=api,
                                   width=1440, height=900, min_size=(600, 400), fullscreen=True,
                                   background_color="#0b1020", text_select=True)
    api._window = window
    window.events.closed += api._close
    webview.start(api._maintenance, private_mode=True)


def main():
    from hub_storage import private_database
    try:
        with private_database(BASE_DIR) as database:
            run(database)
    except HubError as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
