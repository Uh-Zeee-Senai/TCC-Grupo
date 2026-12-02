"""Janelas Chromium independentes para Windows quando pywebview está indisponível."""
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import threading

from hub_errors import HubError

GAME_METHODS = ('load_progress', 'save_progress', 'submit_score', 'save_result')
HUB_METHODS = ('bootstrap', 'register', 'setup_admin', 'login_admin', 'logout_admin', 'launch',
               'set_audio_preferences', 'statistics', 'global_ranking', 'player_profile', 'admin_dashboard', 'set_user_enabled',
               'search_external', 'apply_external_cover', 'save_game', 'delete_game', 'ranking', 'audit', 'assistant')


def find_browser():
    for base in ('PROGRAMFILES(X86)', 'PROGRAMFILES', 'LOCALAPPDATA'):
        folder = os.environ.get(base)
        if not folder:
            continue
        for relative in ('Microsoft/Edge/Application/msedge.exe', 'Google/Chrome/Application/chrome.exe'):
            candidate = Path(folder) / relative
            if candidate.is_file():
                return str(candidate)
    for name in ('chromium', 'chromium-browser', 'google-chrome', 'microsoft-edge'):
        if path := shutil.which(name):
            return path
    raise HubError('Instale Microsoft Edge, Chrome ou as dependências desktop do MID Launcher.')


class BrowserWindow:
    def __init__(self, process, profile, release):
        self.process = process
        self.profile = profile
        self.release = release

    def wait(self):
        try:
            return self.process.wait()
        finally:
            self.release()
            self.profile.cleanup()

    def destroy(self):
        if self.process.poll() is None:
            self.process.terminate()


class BrowserHost:
    def __init__(self, origin, executable=None):
        self.origin = origin
        self.executable = executable or find_browser()
        self._windows = {}
        self._lock = threading.Lock()

    def _expose(self, api, methods):
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._windows[token] = {name: getattr(api, name) for name in methods}
        return token

    def revoke(self, token):
        with self._lock:
            self._windows.pop(token, None)

    def dispatch(self, token, request):
        with self._lock:
            methods = self._windows.get(token, {})
            name = request.get('method')
            method = methods.get(name) if isinstance(name, str) else None
        args = request.get('args')
        if not method or not isinstance(args, list) or len(args) > 5:
            raise HubError('Ação indisponível nesta janela.')
        return method(*args)

    def open(self, url, api=None, *, launcher=False):
        token = None
        if api is not None:
            if not url.startswith(self.origin + '/'):
                raise HubError('A ponte de jogos exige uma página local.')
            token = self._expose(api, HUB_METHODS if launcher else GAME_METHODS)
            url += '#orbit=' + token
        profile = tempfile.TemporaryDirectory(prefix='orbit-window-', ignore_cleanup_errors=True)
        try:
            args = [self.executable, '--app=' + url, '--user-data-dir=' + profile.name,
                    '--no-first-run', '--no-default-browser-check', '--disable-background-mode',
                    '--disable-sync', '--start-maximized']
            env = {k: v for k, v in os.environ.items() if not any(word in k.upper() for word in ('KEY','TOKEN','SECRET','PASSWORD'))}
            process = subprocess.Popen(args, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            self.revoke(token)
            profile.cleanup()
            raise
        return BrowserWindow(process, profile, lambda: self.revoke(token))
