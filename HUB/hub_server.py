"""HTTP apenas em loopback: assets dos jogos e pontuação com token de partida."""
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from urllib.parse import quote, unquote, urlsplit

from hub_core import HubError


class GameHandler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, '.js': 'text/javascript',
                      '.css': 'text/css', '.webp': 'image/webp', '.mp4': 'video/mp4'}

    def end_headers(self):
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        super().end_headers()

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def __init__(self, *args, store, **kwargs):
        self.store = store
        super().__init__(*args, directory=str(store.base / "jogos"), **kwargs)

    def log_message(self, *args):
        pass

    def _valid_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def _json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _asset_allowed(self):
        if not self._valid_host():
            return False
        url_path = unquote(urlsplit(self.path).path)
        if url_path.startswith('/_hub/'):
            relative = url_path[len('/_hub/'):]
            path = (self.store.base / relative).resolve()
            if relative in {'index.html', 'styles.css', 'app.js', 'jogos.json', 'abertura.js', 'media/abertura.mp4'}:
                return path.is_file()
            if relative in {'dashboard.js', 'dashboard.css', 'arcade.css', 'browser-bridge.js', 'audio/orbit.wav', 'audio/circuit.wav'}:
                return path.is_file()
            return path.is_relative_to(self.store.base / 'capas') and path.is_file() and path.suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp', '.svg'}
        root = (self.store.base / "jogos").resolve()
        path = (root / url_path.lstrip("/")).resolve()
        return path.is_relative_to(root) and path.is_file() and path.suffix.lower() in {
            ".html", ".css", ".js", ".json", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".ico", ".mp3", ".wav", ".ogg", ".ttf", ".woff", ".woff2"}

    def translate_path(self, path):
        url_path = unquote(urlsplit(path).path)
        if url_path.startswith('/_hub/'):
            return str(self.store.base / url_path[len('/_hub/'):])
        return super().translate_path(path)

    def do_GET(self):
        if not self._asset_allowed():
            self.send_error(404)
            return
        super().do_GET()

    def do_HEAD(self):
        if not self._asset_allowed():
            self.send_error(404)
            return
        super().do_HEAD()

    def _browser_call(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        host = getattr(self.server, 'browser_host', None)
        if not host or not self._valid_host() or self.headers.get('Origin') != origin:
            self._json(403, {'ok': False, 'error': 'Origem inválida.'})
            return
        try:
            length = int(self.headers.get('Content-Length', 0))
            if not 0 < length <= 196800 or self.headers.get_content_type() != 'application/json':
                raise HubError('Corpo inválido.')
            data = json.loads(self.rfile.read(length))
            authorization = self.headers.get('Authorization', '')
            if not isinstance(data, dict) or not authorization.startswith('Bearer '):
                raise HubError('Credencial inválida.')
            result = host.dispatch(authorization[7:], data)
            self._json(200, result)
        except (ValueError, RecursionError, TypeError):
            self._json(403, {'ok': False, 'error': 'Requisição não autorizada.'})

    def do_POST(self):
        if self.path == '/_orbit/rpc':
            self._browser_call()
            return
        if not self._valid_host() or self.path not in {"/score", "/result", "/progress/load", "/progress/save", "/session/end"} or self.headers.get("Origin"):
            self._json(403, {"ok": False, "error": "Requisição não autorizada."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            limit = 196800 if self.path in {'/progress/save', '/result'} else 2048
            if not 0 < length <= limit or self.headers.get_content_type() != "application/json":
                raise HubError("Requisição inválida.")
            data = json.loads(self.rfile.read(length))
            token = self.headers.get("Authorization", "").removeprefix("Bearer ")
            if not isinstance(data, dict):
                raise HubError('Objeto JSON inválido.')
            if self.path == '/score':
                result = self.store.submit_score(token, data.get("score"), data.get("mode", "solo"))
            elif self.path == '/result':
                result = self.store.save_result(token, data.get('progress'), data.get('score'), data.get('mode', 'solo'))
            elif self.path == '/progress/load':
                result = self.store.load_progress(token)
            elif self.path == '/progress/save':
                result = self.store.save_progress(token, data.get('progress'))
            else:
                with self.store.lock:
                    self.store._session(token)
                    self.store.end_play(token)
                result = {'ended': True}
            self._json(200, {"ok": True, "data": result})
        except (ValueError, TypeError, AttributeError, RecursionError):
            self._json(400, {"ok": False, "error": "Pontuação ou sessão inválida."})


class GameServer:
    def __init__(self, store):
        self.store = store
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(GameHandler, store=store))
        self.http.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def game_url(self, path: Path):
        return self.url + "/" + quote(path.relative_to(self.store.base / "jogos").as_posix())

    def close(self):
        self.http.shutdown()
        self.http.server_close()
