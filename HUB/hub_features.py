"""Estatísticas locais, administração de contas e progresso isolado por jogador."""
from datetime import datetime, timedelta, timezone
import json
import time

from hub_errors import HubError

LOCAL_TZ = timezone(timedelta(hours=-3), 'America/Sao_Paulo')


class HubFeatures:
    def _initialize_features(self, db):
        columns = {row['name'] for row in db.execute('PRAGMA table_info(users)')}
        if 'enabled' not in columns:
            db.execute('ALTER TABLE users ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1')
        if 'created' not in columns:
            db.execute('ALTER TABLE users ADD COLUMN created REAL')
        columns = {row['name'] for row in db.execute('PRAGMA table_info(plays)')}
        if 'elapsed' not in columns:
            db.execute('ALTER TABLE plays ADD COLUMN elapsed REAL NOT NULL DEFAULT 0')
            db.execute("UPDATE plays SET elapsed=MAX(0, MIN(86400, ended-started)) WHERE ended IS NOT NULL AND status!='failed'")
        if 'heartbeat' not in columns:
            db.execute('ALTER TABLE plays ADD COLUMN heartbeat REAL')
        db.executescript('''
            CREATE TABLE IF NOT EXISTS progress (
                user_id INTEGER NOT NULL REFERENCES users(id),
                game_id TEXT NOT NULL REFERENCES games(id) ON DELETE CASCADE,
                payload TEXT NOT NULL, updated REAL NOT NULL,
                PRIMARY KEY(user_id,game_id));
            CREATE TABLE IF NOT EXISTS game_assets (
                game_id TEXT PRIMARY KEY REFERENCES games(id) ON DELETE CASCADE,
                provider TEXT NOT NULL, source_url TEXT NOT NULL,
                attribution TEXT NOT NULL, license TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS api_cache (
                cache_key TEXT PRIMARY KEY, payload TEXT NOT NULL, expires REAL NOT NULL);
            CREATE INDEX IF NOT EXISTS plays_game_started ON plays(game_id,started);
            CREATE INDEX IF NOT EXISTS plays_finished ON plays(COALESCE(ended,heartbeat,started)) WHERE status!='failed';
            CREATE INDEX IF NOT EXISTS plays_started ON plays(started);
            CREATE INDEX IF NOT EXISTS plays_user_game ON plays(user_id,game_id);
        ''')

    def checkpoint(self):
        """Persistir uptime por relógio monotônico; reinícios não contabilizam downtime."""
        with self.lock:
            if not self.sessions:
                return
            tick, now = time.monotonic(), time.time()
            with self.connect() as db:
                for session in self.sessions.values():
                    delta = max(0, tick - session['tick'])
                    remaining = max(0, session['expires'] - (now - delta))
                    delta = min(delta, remaining)
                    db.execute('UPDATE plays SET elapsed=elapsed+?, heartbeat=? WHERE id=? AND ended IS NULL',
                               (delta, min(now, session['expires']), session['play_id']))
                    session['tick'] = tick

    def _session(self, token):
        session = self.sessions.get(token) if isinstance(token, str) else None
        if not session or session['expires'] < time.time():
            raise HubError('Sessão de jogo encerrada ou inválida.')
        return session

    def load_progress(self, token):
        with self.lock:
            session = self._session(token)
            with self.connect() as db:
                row = db.execute('SELECT payload,updated FROM progress WHERE user_id=? AND game_id=?',
                                 (session['user_id'], session['game_id'])).fetchone()
            return {'progress': json.loads(row['payload']) if row else {}, 'updated': row['updated'] if row else None}

    @staticmethod
    def _write_progress(db, session, progress):
        if not isinstance(progress, dict):
            raise HubError('O progresso precisa ser um objeto JSON.')
        try:
            payload = json.dumps(progress, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
            size = len(payload.encode('utf-8'))
        except (ValueError, TypeError, RecursionError):
            raise HubError('Progresso JSON inválido.') from None
        if size > 32768:
            raise HubError('O progresso deve ocupar no máximo 32 KB.')
        db.execute('''INSERT INTO progress VALUES(?,?,?,?) ON CONFLICT(user_id,game_id)
            DO UPDATE SET payload=excluded.payload,updated=excluded.updated''',
                   (session['user_id'], session['game_id'], payload, time.time()))

    def save_progress(self, token, progress):
        with self.lock:
            session = self._session(token)
            with self.connect() as db:
                self._write_progress(db, session, progress)
        return {'saved': True}

    def save_result(self, token, progress, score, mode='solo'):
        with self.lock:
            session = self._session(token)
            with self.connect() as db:
                self._write_progress(db, session, progress)
                self._write_score(db, session, score, mode)
        return {'saved': True}

    def player_profile(self, nickname, password, game_id):
        user = self.authenticate(nickname, password)
        self.game(game_id)
        self.checkpoint()
        with self.connect() as db:
            metrics = db.execute("SELECT COUNT(*) plays,COALESCE(SUM(elapsed),0) seconds,MAX(started) last_played FROM plays WHERE user_id=? AND game_id=? AND status!='failed'", (user['id'], game_id)).fetchone()
            records = [dict(r) for r in db.execute('SELECT mode,score FROM scores WHERE user_id=? AND game_id=? ORDER BY mode', (user['id'], game_id))]
            row = db.execute('SELECT updated FROM progress WHERE user_id=? AND game_id=?', (user['id'], game_id)).fetchone()
        return {'nickname': user['nickname'], **dict(metrics), 'records': records, 'progress_updated': row['updated'] if row else None}

    def global_ranking(self):
        with self.connect() as db:
            rows = db.execute('''SELECT u.nickname,SUM(s.score) score,COUNT(DISTINCT s.game_id) games,
                MAX(s.achieved) achieved FROM users u JOIN scores s ON s.user_id=u.id
                GROUP BY u.id ORDER BY score DESC,achieved ASC,u.nickname_key ASC LIMIT 100''').fetchall()
        return [{'position': i + 1, 'nickname': row['nickname'], 'score': row['score'], 'games': row['games']} for i, row in enumerate(rows)]

    def statistics(self, days=30):
        if type(days) is not int or days not in {7, 30, 90}:
            raise HubError('Escolha um período de 7, 30 ou 90 dias.')
        self.checkpoint()
        now = time.time()
        today = datetime.fromtimestamp(now, LOCAL_TZ).date()
        first = today - timedelta(days=days-1)
        cutoff = datetime.combine(first, datetime.min.time(), LOCAL_TZ).timestamp()
        with self.connect() as db:
            rows = db.execute('''SELECT p.*,u.nickname,g.titulo FROM plays p
                JOIN users u ON u.id=p.user_id JOIN games g ON g.id=p.game_id
                WHERE COALESCE(p.ended,p.heartbeat,p.started)>=? AND p.status!='failed' ''', (cutoff,)).fetchall()
            total_users = db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        daily = {(first + timedelta(days=i)).isoformat(): 0.0 for i in range(days)}
        games, players = {}, {}
        sessions = 0
        for row in rows:
            start = row['started']
            end = max(start, row['ended'] or row['heartbeat'] or start)
            overlap = max(0, min(end, now)-max(start, cutoff))
            # O relógio monotônico pode diferir do relógio civil após ajuste do sistema.
            seconds = min(row['elapsed'], overlap) if end > start else 0
            started_in_period = int(cutoff <= start <= now)
            if not seconds and not started_in_period:
                continue
            sessions += started_in_period
            game = games.setdefault(row['game_id'], {'id': row['game_id'], 'title': row['titulo'], 'seconds': 0, 'plays': 0})
            player = players.setdefault(row['user_id'], {'nickname': row['nickname'], 'seconds': 0, 'plays': 0, 'last_played': start})
            for item in [game, player]:
                item['seconds'] += seconds
                item['plays'] += started_in_period
            player['last_played'] = max(start, player['last_played'])
            if seconds:
                left, right = max(start, cutoff), min(end, now)
                day_index = int((left - cutoff) // 86400)
                while left < right:
                    boundary = min(right, cutoff + (day_index + 1) * 86400)
                    day = (first + timedelta(days=day_index)).isoformat()
                    daily[day] += seconds * (boundary - left) / overlap
                    left = boundary
                    day_index += 1
        return {'days': days, 'seconds': sum(v['seconds'] for v in games.values()), 'plays': sessions,
                'active_players': len(players), 'total_users': total_users,
                'games': sorted(games.values(), key=lambda g: (-g['plays'], -g['seconds'], g['title'])),
                'players': sorted(players.values(), key=lambda p: (-p['seconds'], -p['plays'], p['nickname'])),
                'daily': [{'date': date, 'seconds': seconds} for date, seconds in daily.items()]}

    def admin_dashboard(self, days=30):
        with self.lock:
            self.require_admin()
            stats = self.statistics(days)
            cutoff = datetime.combine(datetime.fromtimestamp(time.time(), LOCAL_TZ).date()-timedelta(days=days-1), datetime.min.time(), LOCAL_TZ).timestamp()
            with self.connect() as db:
                users = [dict(row) for row in db.execute('''SELECT u.id,u.nickname,u.role,u.enabled,u.created,
                    COUNT(p.id) plays,COALESCE(SUM(CASE WHEN p.status!='failed' THEN p.elapsed ELSE 0 END),0) seconds,
                    MAX(p.started) last_played FROM users u LEFT JOIN plays p ON p.user_id=u.id
                    GROUP BY u.id ORDER BY u.nickname_key''')]
                recent = [dict(row) for row in db.execute('''SELECT u.nickname,g.titulo,p.started,p.ended,p.elapsed,p.status
                    FROM plays p JOIN users u ON u.id=p.user_id JOIN games g ON g.id=p.game_id
                    WHERE p.started>=? ORDER BY p.started DESC LIMIT 50''', (cutoff,))]
            return {'statistics': stats, 'users': users, 'recent': recent}

    def set_user_enabled(self, user_id, enabled):
        with self.lock:
            admin = self.require_admin()
            if type(user_id) is not int or type(enabled) is not bool:
                raise HubError('Conta ou estado inválido.')
            if user_id == admin['id']:
                raise HubError('Você não pode desativar sua própria conta administrativa.')
            if any(s['user_id'] == user_id for s in self.sessions.values()):
                raise HubError('Encerre a partida desse jogador antes de desativar a conta.')
            with self.connect() as db:
                row = db.execute('SELECT role FROM users WHERE id=?', (user_id,)).fetchone()
                if not row:
                    raise HubError('Conta não encontrada.')
                if not enabled and row['role']=='admin' and db.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND enabled=1").fetchone()[0] <= 1:
                    raise HubError('Mantenha pelo menos um administrador ativo.')
                db.execute('UPDATE users SET enabled=? WHERE id=?', (int(enabled), user_id))
                self._audit(db, admin['id'], 'enable_user' if enabled else 'disable_user', str(user_id))
        return {'enabled': enabled}
