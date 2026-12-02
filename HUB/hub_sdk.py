"""Contrato de integração dos jogos Python com o launcher."""
import json
import os
import urllib.request


def player_name():
    return os.environ.get("HUB_PLAYER", "Jogador local")


def _request(endpoint, data):
    token, url = os.environ.get("HUB_SESSION_TOKEN"), os.environ.get("HUB_SCORE_URL")
    if not token or not url:
        return {"ok": False, "error": "Jogo aberto fora do hub."}
    url = url.removesuffix('/score') + endpoint
    request = urllib.request.Request(url, data=json.dumps(data).encode(),
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=2) as response:
            return json.load(response)
    except (OSError, ValueError):
        return {"ok": False, "error": "Não foi possível comunicar com o hub."}


def submit_score(score: int, mode: str = "solo"):
    return _request('/score', {'score': score, 'mode': mode})


def load_progress():
    return _request('/progress/load', {})


def save_progress(progress):
    return _request('/progress/save', {'progress': progress})


def save_result(progress, score, mode="solo"):
    """Grava o checkpoint e o recorde na mesma transação."""
    return _request('/result', {'progress': progress, 'score': score, 'mode': mode})


def end_session():
    return _request('/session/end', {})
