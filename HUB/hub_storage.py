"""Diretório privado e trava de instância para o computador compartilhado."""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import tempfile

from hub_errors import HubError


@contextmanager
def private_database(base):
    home = Path(os.environ.get('LOCALAPPDATA') or (Path.home() / '.local' / 'share'))
    folder = Path(os.environ.get('ORBIT_DATA_DIR') or home / 'OrbitGameHub')
    folder.mkdir(parents=True, exist_ok=True)
    database = folder / 'hub.sqlite3'
    with (folder / 'launcher.lock').open('a+b') as lock:
        if lock.tell() == 0:
            lock.write(b'0')
            lock.flush()
        lock.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise HubError('O MID Launcher já está aberto com este banco de dados.') from None
        legacy = base / 'data' / 'hub.sqlite3'
        if legacy.is_file() and not database.exists():
            with tempfile.NamedTemporaryFile(dir=folder, delete=False) as temp:
                stage = Path(temp.name)
            try:
                from contextlib import closing
                with closing(sqlite3.connect(legacy)) as source, closing(sqlite3.connect(stage)) as dest:
                    source.backup(dest)
                stage.replace(database)
            finally:
                stage.unlink(missing_ok=True)
        yield database
