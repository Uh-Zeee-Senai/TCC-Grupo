"""Partidas dirigidas pelos controles e pelas regras reais, com banco temporário."""
import contextlib
from email.message import Message
import io
import importlib.util
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from browser_host import BrowserHost, GAME_METHODS
from hub_core import HubError, HubStore
from hub_server import GameHandler
from main import GameBridge
import hub_sdk


class GameTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = HubStore(BASE, Path(self.temp.name) / 'games.sqlite3')
        self.store.HASH_ROUNDS = 1000
        for name in ('Luna', 'Sol'):
            self.store.register(name, 'segredo')

    @contextlib.contextmanager
    def session(self, game, name='Luna'):
        token, _, _ = self.store.begin_play(game, name, 'segredo')
        def request(route, data):
            req = object.__new__(GameHandler)
            req.store, req.path = self.store, route
            req.server = type('Server', (), {'server_port': 5678})()
            req.requestline, req.request_version = 'POST ' + route, 'HTTP/1.1'
            req.headers = Message()
            body = json.dumps(data).encode()
            for k, v in {'Host': '127.0.0.1:5678', 'Authorization': 'Bearer ' + token,
                         'Content-Type': 'application/json', 'Content-Length': str(len(body))}.items():
                req.headers[k] = v
            req.rfile, req.wfile = io.BytesIO(body), io.BytesIO()
            req.do_POST()
            return json.loads(req.wfile.getvalue().split(b'\r\n\r\n', 1)[1])
        try:
            with patch.dict(os.environ, HUB_SESSION_TOKEN=token, HUB_PLAYER=name), patch.object(hub_sdk, '_request', request):
                yield token
        finally:
            self.store.end_play(token)

    def fnaf(self, commands):
        game = BASE / 'jogos' / 'Fnaf-main'
        with patch.object(sys, 'path', [str(game), *sys.path]), patch('builtins.input', side_effect=commands.split('|')), contextlib.redirect_stdout(io.StringIO()) as out:
            runpy.run_path(str(game / 'main.py'), run_name='__main__')
        return out.getvalue()

    def test_terminal_checkpoint_accounts_and_both_endings(self):
        with self.session('2'):
            self.fnaf('godmode|analisar|pegar fatia de pizza|ir oeste|ir oeste|analisar|pegar guitarra|sair')
        with self.session('2', 'Sol'):
            self.assertEqual(hub_sdk.load_progress()['data']['progress'], {})
        with self.session('2'):
            self.assertEqual(hub_sdk.load_progress()['data']['progress']['noite']['local_atual'], 'SALA_LIMPEZA')
            text = self.fnaf('ir leste|ir sul|analisar|pegar fazz coin|ir norte|usar fazz coin|ir sul|ir sul|usar fatia de pizza|ir norte|ir frente|ir norte|usar guitarra|ir sul|ir oeste|analisar|pegar instrumento musical|ir leste|ir norte|usar instrumento musical|ir sul|ir sul|ir oeste|ir leste|finalizar turno')
            self.assertIn('FINAL PADRÃO', text)
            self.assertEqual(self.store.ranking('2')[0]['score'], 900)
        with self.session('2'):
            text = self.fnaf('ir oeste|ir oeste|analisar|pegar guitarra|ir leste|ir sul|ir frente|ir norte|usar guitarra|ir sul|ir leste|digitar 1985|ir secreta|digitar 1985|ir saida_secreta|ir oeste|ir oeste|usar pelucia fredbear|ir leste|ir sul|ir oeste|ir leste|finalizar turno')
            self.assertIn('FINAL SECRETO', text)
            saved = hub_sdk.load_progress()['data']['progress']
            self.assertEqual(saved, {'version': 1, 'finais': ['padrao','secreto'], 'noite': None})
            self.assertEqual(self.store.ranking('2')[0]['score'], 900)

    def test_rollback_and_window_authority(self):
        with self.session('1') as token:
            bridge = GameBridge(self.store, token)
            host = BrowserHost('http://127.0.0.1:5678', 'test')
            grant = host._expose(bridge, GAME_METHODS)
            self.assertTrue(host.dispatch(grant, {'method':'save_result','args':[{'completed':1}, 1400]})['ok'])
            self.assertFalse(bridge.save_result({'completed':2}, -1)['ok'])
            self.assertEqual(bridge.load_progress()['data']['progress'], {'completed':1})
            with self.assertRaises(HubError):
                host.dispatch(grant, {'method':'save_game','args':[{}]})
            host.revoke(grant)
            with self.assertRaises(HubError):
                host.dispatch(grant, {'method':'load_progress','args':[]})
        self.assertFalse(bridge.submit_score(1500)['ok'])

    def test_private_migration_and_double_open(self):
        import sqlite3
        from hub_storage import private_database
        directory = Path(self.temp.name)
        base = directory / 'legacy'
        (base / 'data').mkdir(parents=True)
        old = base / 'data' / 'hub.sqlite3'
        with contextlib.closing(sqlite3.connect(old)) as db:
            db.execute('CREATE TABLE sample(value INTEGER)')
            db.execute('INSERT INTO sample VALUES (23)')
            db.commit()
        with patch.dict(os.environ, ORBIT_DATA_DIR=str(directory / 'private')):
            with private_database(base) as path:
                self.assertNotEqual(path, old)
                with contextlib.closing(sqlite3.connect(path)) as db:
                    self.assertEqual(db.execute('SELECT value FROM sample').fetchone()[0],23)
                with self.assertRaises(HubError), private_database(base):
                    pass
            with private_database(base) as path:
                self.assertTrue(path.is_file())

    def test_browser_rpc_and_saved_audio(self):
        from main import HubAPI
        from browser_host import HUB_METHODS
        host = BrowserHost('http://127.0.0.1:5678', 'test')
        api = HubAPI(self.store, None, None)
        token = host._expose(api, HUB_METHODS)
        def invoke(origin, grant, method, args):
            req = object.__new__(GameHandler)
            req.server = type('Server', (), {'server_port':5678,'browser_host':host})()
            req.path, req.requestline, req.request_version = '/_orbit/rpc','POST /_orbit/rpc','HTTP/1.1'
            req.headers = Message()
            body = json.dumps({'method':method,'args':args}).encode()
            for k,v in {'Host':'127.0.0.1:5678','Origin':origin,'Authorization':'Bearer '+grant,
                        'Content-Type':'application/json','Content-Length':str(len(body))}.items():
                req.headers[k]=v
            req.rfile, req.wfile = io.BytesIO(body), io.BytesIO()
            req.do_POST()
            return json.loads(req.wfile.getvalue().split(b'\r\n\r\n',1)[1])
        good = host.origin
        self.assertFalse(invoke('https://example.test',token,'bootstrap',[])['ok'])
        self.assertFalse(invoke(good,'wrong','bootstrap',[])['ok'])
        self.assertFalse(invoke(good,token,'save_game',[{}])['ok'])
        prefs = {'music':True,'volume':0.2,'game_volume':0.7,'track':'circuit'}
        self.assertTrue(invoke(good,token,'set_audio_preferences',[prefs])['ok'])
        self.assertEqual(invoke(good,token,'bootstrap',[])['data']['audio'],prefs)

    def test_coop_progress_survives_solo_game_over(self):
        folder = BASE / 'jogos' / 'jooj'
        with self.session('4'), patch.object(sys, 'path', [str(folder), *sys.path]):
            from arcade_profile import ArcadeProfile
            a = ArcadeProfile()
            players = [{'hp':100,'score':100},{'hp':50,'score':150}]
            a.record(True, 2, players, checkpoint=True)
            a.record(False, 1, players[:1], finished=True)
            another = ArcadeProfile()
            crew = [{'hp':0,'score':0},{'hp':0,'score':0}]
            self.assertEqual(another.resume(True,crew),2)
            self.assertEqual(crew,players)
            self.assertEqual(self.store.ranking('4','coop')[0]['score'],250)
            self.assertNotIn('solo',another.data['stages'])

    @unittest.skipUnless(importlib.util.find_spec('pygame'), 'Requer pygame-ce')
    def test_both_arcade_loops_score_and_resume(self):
        with patch.dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy', PYGAME_HIDE_SUPPORT_PROMPT='1'):
            import pygame
            directory = BASE / 'jogos' / 'jooj'
            for game, filename, score in [('3', 'DOOM-PAC.py', 20), ('4', 'space_invaders_coop_v3.py', 1005)]:
                for resume in (False, True):
                    turns = iter(range(4))
                    def events():
                        turn = next(turns)
                        world = sys._getframe(1).f_globals
                        def key(keycode):
                            return pygame.event.Event(pygame.KEYDOWN, key=keycode, unicode='')
                        if turn == 0:
                            return [key(pygame.K_1)] + ([key(pygame.K_RETURN)] * 2 if game == '4' else [])
                        if turn == 1:
                            self.assertEqual(world['p1']['name'], 'Luna')
                            if resume:
                                self.assertGreaterEqual(world['p1']['score'], score)
                                return [pygame.event.Event(pygame.QUIT)]
                            if game == '3':
                                world['pellets'][:] = [dict(x=world['p1']['x'], y=world['p1']['y'])]
                            else:
                                world['enemies'].clear()
                                boss = world['boss']
                                boss.update(active=True,hp=5)
                                world['player_bullets'].append(dict(x=boss['x'],y=boss['y'],vx=0,vy=0,owner=1,color=(255,255,255)))
                            return []
                        return [pygame.event.Event(pygame.QUIT)]
                    with self.session(game), patch.object(sys, 'path', [str(directory), *sys.path]), contextlib.chdir(self.temp.name), patch.object(pygame.event, 'get', new=events):
                        with self.assertRaises(SystemExit):
                            runpy.run_path(str(directory / filename), run_name='__main__')
                        self.assertGreaterEqual(self.store.ranking(game)[0]['score'], score)
                        checkpoint = hub_sdk.load_progress()['data']['progress']['stages']['solo']
                        self.assertEqual(checkpoint['players'][0]['score'], score)
                        self.assertEqual(hub_sdk.load_progress()['data']['progress']['stages']['solo']['stage'], 2)
