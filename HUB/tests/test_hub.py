import json
import io
import inspect
from email.message import Message
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hub_core import HubError, HubStore
from hub_server import GameServer, GameHandler
from main import HubAPI, GameBridge


class HubTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name) / 'HUB'
        (self.base / 'jogos' / 'sample').mkdir(parents=True)
        (self.base / 'capas').mkdir()
        (self.base / 'jogos' / 'sample' / 'main.py').write_text('pass', encoding='utf-8')
        (self.base / 'jogos' / 'sample' / 'index.html').write_text('<h1>Jogo</h1>', encoding='utf-8')
        (self.base / 'capas' / 'cover.svg').write_text('<svg/>', encoding='utf-8')
        self.game = {'id': 'one', 'titulo': 'Sample', 'descricao': 'Teste', 'tipo': 'python_gui', 'caminho': 'jogos/sample/main.py', 'capa': 'capas/cover.svg', 'categoria': 'Arcade'}
        (self.base / 'jogos.json').write_text(json.dumps([self.game]), encoding='utf-8')
        self.store = HubStore(self.base)

    def account(self, name='Player'):
        return self.store.register(name, '1234')

    def play(self, name='Player'):
        self.account(name)
        return self.store.begin_play('one', name, '1234')[0]

    def local_open(self, request):
        try:
            return urllib.request.urlopen(request, timeout=3)
        except urllib.error.URLError as error:
            if getattr(error.reason, 'winerror', None) == 10013:
                self.skipTest('O sandbox bloqueia conexões de socket locais (WinError 10013).')
            raise

    def test_password_hash_case_insensitive_login_and_unique_nickname(self):
        self.account()
        self.assertEqual(self.store.authenticate('pLaYeR', '1234')['nickname'], 'Player')
        with self.store.connect() as db:
            row = db.execute('SELECT * FROM users').fetchone()
            self.assertNotEqual(row['password_hash'], '1234')
            self.assertEqual(len(row['salt']), 32)
        with self.assertRaises(HubError):
            self.account('PLAYER')

    def test_injection_and_invalid_nickname_do_not_bypass_login(self):
        self.account()
        for name in ["' OR 1=1 --", 'x<script>', 'ab', 'A' * 25]:
            with self.assertRaises(HubError):
                self.store.authenticate(name, '1234')
        with self.assertRaises(HubError):
            self.store.authenticate('Player', "' OR 1=1 --")
        self.assertEqual(self.store.ranking('one'), [])
        with self.assertRaises(HubError):
            self.store.ranking("one' OR 1=1 --")

    def test_player_cannot_manage_or_claim_admin(self):
        self.account()
        with self.assertRaises(HubError):
            self.store.login_admin('Player', '1234')
        for action in [lambda: self.store.save_game(self.game), lambda: self.store.delete_game('one'), self.store.audit]:
            with self.assertRaises(HubError):
                action()

    def test_admin_bootstrap_expiry_logout_and_audit(self):
        self.assertTrue(self.store.setup_required())
        self.store.setup_admin('Owner', 'secure-password')
        self.assertFalse(self.store.setup_required())
        with self.assertRaises(HubError):
            self.store.setup_admin('Owner2', 'secure-password')
        edited = dict(self.game, titulo="Sample '); DROP TABLE users; --")
        self.store.save_game(edited)
        self.assertEqual(self.store.game('one')['titulo'], edited['titulo'])
        self.assertEqual(self.store.audit()[0]['action'], 'edit_game')
        self.store.admin = (self.store.admin[0], 0)
        with self.assertRaises(HubError):
            self.store.delete_game('one')
        self.store.login_admin('Owner', 'secure-password')
        self.store.logout_admin()
        with self.assertRaises(HubError):
            self.store.save_game(self.game)

    def test_paths_and_url_validation(self):
        self.store.setup_admin('Owner', 'secure-password')
        for path in ['../jogos.json', 'jogos/../../jogos.json', str(self.base / 'jogos.json'), 'jogos/missing.py']:
            with self.assertRaises(HubError):
                self.store.save_game(dict(self.game, caminho=path))
        for url in ['javascript:alert(1)', 'http://example.com', 'https://user:secret@example.com']:
            with self.assertRaises(HubError):
                self.store.save_game(dict(self.game, tipo='web', url=url))

    def test_new_game_crud_persists_and_deleted_game_is_not_reimported(self):
        self.store.setup_admin('Owner', 'secure-password')
        data = dict(self.game)
        data.pop('id')
        game_id = self.store.save_game(data)
        self.assertNotEqual(game_id, 'one')
        self.assertEqual(len(self.store.games()), 2)
        self.store.delete_game('one')
        self.assertEqual([g['id'] for g in HubStore(self.base).games()], [game_id])

    def test_scores_keep_best_and_revoke_token_on_exit(self):
        token = self.play()
        for score in [100, 60, 180, 180]:
            self.store.submit_score(token, score)
        self.store.submit_score(token, 25, 'coop')
        self.assertEqual(self.store.ranking('one')[0], {'position': 1, 'nickname': 'Player', 'score': 180})
        self.assertEqual(self.store.ranking('one', 'coop')[0]['score'], 25)
        self.store.end_play(token)
        with self.assertRaises(HubError):
            self.store.submit_score(token, 999)
        self.assertTrue(self.store.games()[0]['last_played'])
        self.assertEqual(self.store.sessions, {})

    def test_ranking_order_and_ties(self):
        for name, points in [('Alpha', 50), ('Beta', 100), ('Gamma', 100)]:
            token = self.play(name)
            self.store.submit_score(token, points)
            self.store.end_play(token)
        self.assertEqual([r['nickname'] for r in self.store.ranking('one')], ['Beta', 'Gamma', 'Alpha'])

    def test_invalid_scores_tokens_and_modes(self):
        token = self.play()
        for score in [-1, True, 1.2, '100', None, 2_000_000_001]:
            with self.assertRaises(HubError):
                self.store.submit_score(token, score)
        for token_value in ['bogus', None]:
            with self.assertRaises(HubError):
                self.store.submit_score(token_value, 1)
        with self.assertRaises(HubError):
            self.store.submit_score(token, 100, 'invalid')
        self.store.sessions[token]['expires'] = 0
        with self.assertRaises(HubError):
            self.store.submit_score(token, 1)

    def test_open_game_cannot_be_started_twice_edited_or_deleted(self):
        self.play()
        self.store.setup_admin('Owner', 'secure-password')
        for action in [lambda: self.store.begin_play('one', 'Player', '1234'), lambda: self.store.save_game(self.game), lambda: self.store.delete_game('one')]:
            with self.assertRaises(HubError):
                action()

    def test_login_rate_limit(self):
        self.account()
        for _ in range(5):
            with self.assertRaises(HubError):
                self.store.authenticate('Player', 'bad-password')
        with self.assertRaisesRegex(HubError, 'Aguarde'):
            self.store.authenticate('Player', '1234')

    def test_http_score_token_origin_and_static_boundaries(self):
        token = self.play()
        server = GameServer(self.store)
        self.addCleanup(server.close)
        def score_request(token_value, origin=None):
            headers = {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token_value}
            if origin:
                headers['Origin'] = origin
            return urllib.request.Request(server.url + '/score', data=b'{"score": 200}', headers=headers)
        with self.local_open(score_request(token)) as response:
            self.assertTrue(json.load(response)['ok'])
        for request in [score_request('wrong'), score_request(token, 'https://evil.example')]:
            with self.assertRaises(urllib.error.HTTPError):
                self.local_open(request)
        with self.local_open(server.url + '/sample/index.html') as response:
            self.assertIn(b'Jogo', response.read())
        for path in ['/../hub.sqlite3', '/%2e%2e/jogos.json', '/sample/main.py', '/']:
            with self.assertRaises(urllib.error.HTTPError):
                self.local_open(server.url + path)
        self.store.end_play(token)
        with self.assertRaises(urllib.error.HTTPError):
            self.local_open(score_request(token))

    def test_sdk_transport_and_identity_are_session_scoped(self):
        import hub_sdk
        token = self.play()
        server = GameServer(self.store)
        self.addCleanup(server.close)
        with self.local_open(server.url + '/sample/index.html'):
            pass
        with patch.dict(os.environ, {'HUB_SESSION_TOKEN': token, 'HUB_PLAYER': 'Player', 'HUB_SCORE_URL': server.url + '/score'}):
            self.assertEqual(hub_sdk.player_name(), 'Player')
            self.assertTrue(hub_sdk.submit_score(321)['ok'])
            self.store.end_play(token)
            self.assertFalse(hub_sdk.submit_score(999)['ok'])
        self.assertEqual(self.store.ranking('one')[0]['score'], 321)

    def test_assistant_without_key_and_mocked_api_has_no_tools_or_secrets_in_context(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(HubError, 'OPENAI_API_KEY'):
                self.store.assistant('Olá')
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"output":[{"type":"message","content":[{"type":"output_text","text":"Hello"}]}]}'
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'test-private-key'}), patch('urllib.request.urlopen', return_value=response) as request:
            self.assertEqual(self.store.assistant('Sugira um jogo'), 'Hello')
            payload = json.loads(request.call_args.args[0].data)
            self.assertNotIn('tools', payload)
            self.assertFalse(payload['store'])
            self.assertNotIn('test-private-key', json.dumps(payload))
            self.assertNotIn('password', json.dumps(payload))

    def test_bridge_only_exposes_scoring_and_hub_launch_rejects_client_path(self):
        token = self.play()
        bridge = GameBridge(self.store, token)
        self.assertEqual([name for name in dir(bridge) if not name.startswith('_')], ['load_progress', 'save_progress', 'save_result', 'submit_score'])
        self.assertTrue(bridge.submit_score(10)['ok'])
        api = HubAPI(self.store, None, None)
        self.assertEqual(inspect.getfullargspec(api.launch).args, ['self', 'game_id', 'nickname', 'password', 'options'])
        self.assertFalse(api.launch({'id': 'one', 'caminho': '../evil.py'}, 'Player', '1234')['ok'])

    def test_failed_launch_revokes_session(self):
        self.account()
        api = HubAPI(self.store, type('Server', (), {'url': 'http://127.0.0.1:1'})(), None)
        with patch('subprocess.Popen', side_effect=OSError('failed')) as launch, self.assertLogs(level='ERROR'):
            self.assertFalse(api.launch('one', 'Player', '1234')['ok'])
            launch.assert_called_once()
        self.assertEqual(self.store.sessions, {})

    def test_http_handler_rejects_wrong_token_origin_host_and_body_without_socket(self):
        token = self.play()
        def request(token_value=token, origin=None, host='127.0.0.1:12345', body=b'{"score":400}'):
            handler = object.__new__(GameHandler)
            handler.store = self.store
            handler.server = type('Server', (), {'server_port': 12345})()
            handler.path = '/score'
            handler.requestline = 'POST /score HTTP/1.1'
            handler.request_version = 'HTTP/1.1'
            handler.headers = Message()
            handler.headers['Host'] = host
            handler.headers['Content-Type'] = 'application/json'
            handler.headers['Content-Length'] = str(len(body))
            handler.headers['Authorization'] = 'Bearer ' + token_value
            if origin:
                handler.headers['Origin'] = origin
            handler.rfile = io.BytesIO(body)
            handler.wfile = io.BytesIO()
            handler.do_POST()
            return handler.wfile.getvalue()
        self.assertIn(b'200 OK', request())
        self.assertEqual(self.store.ranking('one')[0]['score'], 400)
        self.assertIn(b'400 Bad Request', request('wrong'))
        self.assertIn(b'403 Forbidden', request(origin='https://evil.example'))
        self.assertIn(b'403 Forbidden', request(host='evil.example:12345'))
        self.assertIn(b'400 Bad Request', request(body=b'[]'))
        self.store.end_play(token)
        self.assertIn(b'400 Bad Request', request())

    def test_static_handler_denies_paths_outside_games_without_socket(self):
        handler = object.__new__(GameHandler)
        handler.store = self.store
        handler.server = type('Server', (), {'server_port': 12345})()
        handler.headers = Message()
        handler.headers['Host'] = '127.0.0.1:12345'
        for path in ['/../jogos.json', '/%2e%2e/jogos.json', '/sample/main.py', '/', '/_hub/data/hub.sqlite3', '/_hub/hub_core.py', '/_hub/../jogos.json']:
            handler.path = path
            self.assertFalse(handler._asset_allowed())
        handler.path = '/sample/index.html'
        self.assertTrue(handler._asset_allowed())


if __name__ == '__main__':
    unittest.main()
