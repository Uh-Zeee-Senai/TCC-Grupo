"""Prepara o ambiente local do MID Launcher e inicia a aplicacao."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import venv
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
REQUIREMENTS = ROOT / "HUB" / "requirements.txt"
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
MARKER = VENV / ".mid-requirements.sha256"


def main() -> int:
    if sys.version_info < (3, 11):
        print("MID Launcher requer Python 3.11 ou mais recente.", file=sys.stderr)
        return 1
    try:
        digest = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()
        if not PYTHON.is_file():
            print("[MID] Criando o ambiente virtual .venv...", flush=True)
            venv.EnvBuilder(with_pip=True).create(VENV)
        if not MARKER.is_file() or MARKER.read_text(encoding="ascii").strip() != digest:
            print("[MID] Instalando dependencias (necessita de internet na primeira vez)...", flush=True)
            subprocess.run(
                [str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check", "-r", str(REQUIREMENTS)],
                cwd=ROOT,
                check=True,
            )
            temporary = MARKER.with_suffix(".tmp")
            temporary.write_text(digest + "\n", encoding="ascii")
            temporary.replace(MARKER)
        print("[MID] Abrindo o launcher...", flush=True)
        return subprocess.run([str(PYTHON), str(ROOT / "HUB" / "main.py"), *sys.argv[1:]], cwd=ROOT).returncode
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"[MID] Falha na preparacao ou na abertura: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
