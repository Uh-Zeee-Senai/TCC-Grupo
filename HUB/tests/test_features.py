from datetime import datetime, timedelta
from email.message import Message
import io
import json
import os
import sqlite3
from pathlib import Path
import time
import unittest
from unittest.mock import MagicMock, patch

import test_hub as fixtures
from hub_core import HubStore, HubError
from hub_features import LOCAL_TZ
from hub_integrations import ExternalCatalog, valid_image, PlainText
from hub_server import GameHandler
from main import HubAPI


class FeatureTests(unittest.TestCase):
    setUp = fixtures.HubTests.setUp
    account = fixtures.HubTests.account
    play = fixtures.HubTests.play

    def admin(self):
        if self.store.setup_required():
            return self.store.setup_admin('Owner', 'secure-password')
        return self.store.login_admin('Owner', 'secure-password')

    def second_game(self):
        self.admin()
        game = dict(self.game)
        game.pop('id')
        game['titulo'] = 'Outro jogo'
        return self.store.save_game(game)

    def test_progress_is_separate_per_account_and_game_and_survives_restart(self):
        other = self.second_game()
        token = self.play()
        self.store.save_progress(token, {'level': 3, 'coins': 80})
        self.assertEqual(self.store.load_progress(token)['progress']['level'], 3)
        self.store.end_play(token)
        token2 = self.play('Another')
        self.assertEqual(self.store.load_progress(token2)['progress'], {})
        self.store.end_play(token2)
        token3 = self.store.begin_play(other, 'Player', '1234')[0]
        self.assertEqual(self.store.load_progress(token3)['progress'], {})
        self.store.end_play(token3)
        restored = HubStore(self.base)
        token4 = restored.begin_play('one', 'Player', '1234')[0]
        self.assertEqual(restored.load_progress(token4)['progress'], {'level': 3, 'coins': 80})

    def test_progress_validation_and_revocation(self):
        token = self.play()
        for invalid in [[], 'abc', {'n': float('nan')}, {'large': 'a'*32769}]:
            with self.assertRaises(HubError):
                self.store.save_progress(token, invalid)
        self.store.end_play(token)
        for method in [lambda: self.store.load_progress(token), lambda: self.store.save_progress(token, {})]:
            with self.assertRaises(HubError):
                method()

    def test_migration_preserves_legacy_accounts_and_completed_duration(self):
        user = self.account()
        with self.store.connect() as db:
            row = tuple(db.execute('SELECT id,nickname,nickname_key,salt,password_hash,role FROM users').fetchone())
        legacy = self.base / 'data' / 'legacy.sqlite3'
        connection = sqlite3.connect(legacy)
        try:
            connection.executescript('''
                CREATE TABLE users(id INTEGER PRIMARY KEY,nickname TEXT,nickname_key TEXT UNIQUE,salt TEXT,password_hash TEXT,role TEXT);
                CREATE TABLE plays(id INTEGER PRIMARY KEY,game_id TEXT,user_id INTEGER,started REAL,ended REAL,status TEXT);
            ''')
            connection.execute('INSERT INTO users VALUES(?,?,?,?,?,?)', row)
            now = time.time()
            connection.execute("INSERT INTO plays VALUES(1,'one',?,?,?,'finished')", (user['id'], now-120, now))
            connection.execute("INSERT INTO plays VALUES(2,'one',?,?,NULL,'playing')", (user['id'], now-3600))
            connection.commit()
        finally:
            connection.close()
        migrated = HubStore(self.base, legacy)
        self.assertEqual(migrated.authenticate('Player', '1234')['id'], user['id'])
        with migrated.connect() as db:
            rows = [dict(r) for r in db.execute('SELECT * FROM plays ORDER BY id')]
        self.assertEqual(rows[0]['elapsed'], 120)
        self.assertEqual(rows[1]['elapsed'], 0)
        self.assertEqual(rows[1]['ended'], rows[1]['started'])
        self.assertEqual(rows[1]['status'], 'interrupted')

    def test_global_ranking_sums_bests_per_game_and_mode(self):
        other = self.second_game()
        token = self.play()
        self.store.submit_score(token, 100)
        self.store.submit_score(token, 60)
        self.store.submit_score(token, 20, 'coop')
        self.store.end_play(token)
        token = self.store.begin_play(other, 'Player', '1234')[0]
        self.store.submit_score(token, 200)
        self.store.end_play(token)
        token = self.play('Second')
        self.store.submit_score(token, 300)
        rows = self.store.global_ranking()
        self.assertEqual([(r['nickname'], r['score'], r['games']) for r in rows], [('Player', 320, 2), ('Second', 300, 1)])

    def test_shared_computer_allows_only_one_game_and_clears_admin_access(self):
        other = self.second_game()
        self.account()
        token = self.store.begin_play('one', 'Player', '1234')[0]
        self.assertIsNone(self.store.admin_user())
        with self.assertRaises(HubError):
            self.store.begin_play(other, 'Player', '1234')
        self.store.end_play(token)
        self.assertTrue(self.store.begin_play(other, 'Player', '1234')[0])

    def test_checkpoint_and_crash_do_not_add_offline_hours(self):
        token = self.play()
        self.store.sessions[token]['tick'] -= 120
        with self.store.connect() as db:
            db.execute('UPDATE plays SET started=started-120')
        self.store.checkpoint()
        with self.store.connect() as db:
            old = dict(db.execute('SELECT * FROM plays').fetchone())
            db.execute('UPDATE plays SET heartbeat=heartbeat-3600')
        restarted = HubStore(self.base)
        with restarted.connect() as db:
            new = dict(db.execute('SELECT * FROM plays').fetchone())
        self.assertAlmostEqual(new['elapsed'], 120, delta=2)
        self.assertEqual(new['status'], 'interrupted')
        self.assertEqual(new['ended'], old['heartbeat']-3600)
        self.assertEqual(restarted.sessions, {})

    def test_statistics_split_midnight_and_exclude_failed_sessions(self):
        user = self.account()
        midnight = datetime.combine(datetime.now(LOCAL_TZ).date(), datetime.min.time(), LOCAL_TZ).timestamp()
        with self.store.connect() as db:
            db.execute("INSERT INTO plays(game_id,user_id,started,ended,elapsed,status) VALUES(?,?,?,?,?,'finished')", ('one', user['id'], midnight-1800, midnight+1800, 3600))
            db.execute("INSERT INTO plays(game_id,user_id,started,ended,elapsed,status) VALUES(?,?,?,?,?,'failed')", ('one', user['id'], midnight, midnight+3600, 3600))
        stats = self.store.statistics(7)
        self.assertEqual(stats['plays'], 1)
        self.assertEqual(stats['active_players'], 1)
        self.assertEqual(stats['seconds'], 3600)
        self.assertEqual([round(row['seconds']) for row in stats['daily'][-2:]], [1800, 1800])

    def test_admin_account_listing_has_no_passwords_and_disable_is_enforced(self):
        user = self.account()
        self.admin()
        dashboard = self.store.admin_dashboard(7)
        serialized = json.dumps(dashboard)
        for forbidden in ['password_hash', 'salt', 'secure-password']:
            self.assertNotIn(forbidden, serialized)
        self.store.set_user_enabled(user['id'], False)
        with self.assertRaisesRegex(HubError, 'desativada'):
            self.store.authenticate('Player', '1234')
        self.store.set_user_enabled(user['id'], True)
        self.assertEqual(self.store.authenticate('Player', '1234')['id'], user['id'])
        with self.assertRaises(HubError):
            self.store.set_user_enabled(self.store.admin_user()['id'], False)
        self.store.logout_admin()
        with self.assertRaises(HubError):
            self.store.admin_dashboard()

    def test_statistics_period_is_validated(self):
        for value in ['30', True, -1, 10000, "7; DROP TABLE users"]:
            with self.assertRaises(HubError):
                self.store.statistics(value)

    def test_player_profile_requires_password_and_returns_only_own_results(self):
        token = self.play()
        self.store.submit_score(token, 80)
        profile = self.store.player_profile('Player', '1234', 'one')
        self.assertEqual(profile['records'], [{'mode': 'solo', 'score': 80}])
        with self.assertRaises(HubError):
            self.store.player_profile('Player', 'wrong', 'one')

    def test_external_provider_whitelist_html_stripping_and_permissions(self):
        for url in ['https://evil.example/image.png', 'http://upload.wikimedia.org/x', 'https://user:pass@media.rawg.io/x', 'https://media.rawg.io.evil.example/x', 'https://media.rawg.io:123/x']:
            self.assertFalse(valid_image(url))
        self.assertEqual(PlainText('<a href="evil">Artist &amp; Friend</a>').text(), 'Artist & Friend')
        catalog = ExternalCatalog(self.store)
        with self.assertRaises(HubError):
            catalog.search('commons', 'space')
        self.admin()
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(HubError, 'RAWG_API_KEY'):
                catalog.search('rawg', 'space')

    def test_rawg_mock_cache_and_cover_cannot_change_game_code(self):
        self.admin()
        catalog = ExternalCatalog(self.store)
        payload = {'results': [{'id': 1, 'name': 'Space', 'slug': 'space-game', 'background_image': 'https://media.rawg.io/media/games/cover.jpg', 'released': '2026-01-01'}]}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(payload).encode()
        with patch.dict(os.environ, {'RAWG_API_KEY': 'private-rawg-key'}), patch('urllib.request.build_opener') as opener:
            opener.return_value.open.return_value = response
            rows = catalog.search('rawg', 'space')
            again = catalog.search('rawg', 'space')
            opener.return_value.open.assert_called_once()
        self.assertEqual(rows, again)
        self.assertNotIn('private-rawg-key', json.dumps(rows))
        catalog.apply_cover('one', 'rawg', 'space', '1')
        self.assertEqual(self.store.game('one')['caminho'], 'jogos/sample/main.py')
        self.assertEqual(self.store.games()[0]['attribution'], 'Dados e imagem: RAWG')
        with self.assertRaises(HubError):
            catalog.apply_cover('one', 'rawg', 'space', 'forged')

    def test_commons_only_returns_recognized_licenses_and_image_mimes(self):
        catalog = ExternalCatalog(self.store)
        def image(license_name):
            return {'pageid': 1, 'title': 'File:Stars.jpg', 'imageinfo': [{'mime': 'image/jpeg', 'thumburl': 'https://upload.wikimedia.org/wikipedia/commons/a/ab/stars.jpg', 'descriptionurl': 'https://commons.wikimedia.org/wiki/File:Stars.jpg', 'extmetadata': {'Artist': {'value': '<b>Photographer</b>'}, 'LicenseShortName': {'value': license_name}}}]}
        self.assertEqual(len(catalog._commons({'query': {'pages': {'1': image('CC BY-SA 4.0')}}})), 1)
        self.assertEqual(catalog._commons({'query': {'pages': {'1': image('All rights reserved')}}}), [])

    def test_progress_http_and_end_session_without_sockets(self):
        token = self.play()
        def request(path, data):
            handler = object.__new__(GameHandler)
            handler.store = self.store
            handler.server = type('Server', (), {'server_port': 12345})()
            handler.path = path
            handler.requestline = 'POST '+path+' HTTP/1.1'
            handler.request_version = 'HTTP/1.1'
            body = json.dumps(data).encode()
            handler.headers = Message()
            for key, value in {'Host': '127.0.0.1:12345', 'Content-Type': 'application/json', 'Content-Length': str(len(body)), 'Authorization': 'Bearer '+token}.items():
                handler.headers[key] = value
            handler.rfile, handler.wfile = io.BytesIO(body), io.BytesIO()
            handler.do_POST()
            return handler.wfile.getvalue()
        self.assertIn(b'200 OK', request('/progress/save', {'progress': {'stage': 4}}))
        self.assertIn(b'"stage": 4', request('/progress/load', {}))
        self.assertIn(b'200 OK', request('/session/end', {}))
        self.assertIn(b'400 Bad Request', request('/progress/load', {}))

    def test_game_audio_volume_validation(self):
        api = HubAPI(self.store, None, None)
        for volume in [-1, 2, True, float('nan'), '100']:
            self.assertFalse(api.launch('one', 'Player', '1234', {'game_volume': volume})['ok'])


if __name__ == '__main__':
    unittest.main()
