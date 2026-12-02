"""Provedores externos opcionais. Nunca executar código ou instalar jogos via API."""
from html.parser import HTMLParser
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

from hub_errors import HubError


def https_host(value, hosts):
    try:
        url = urllib.parse.urlsplit(value)
        return url.scheme == 'https' and url.hostname in hosts and not url.username and not url.password and url.port in {None, 443}
    except (ValueError, TypeError, AttributeError):
        return False


def valid_image(value):
    return isinstance(value, str) and len(value) <= 2000 and https_host(value, {'media.rawg.io', 'upload.wikimedia.org'})


class PlainText(HTMLParser):
    def __init__(self, value):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.feed(str(value))

    def handle_data(self, text):
        self.parts.append(text)

    def text(self):
        return ' '.join(''.join(self.parts).split())[:350]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise HubError('O provedor redirecionou a requisição. Tente novamente mais tarde.')


class ExternalCatalog:
    def __init__(self, store):
        self.store = store
        self.lock = threading.Lock()
        self.last_request = 0

    def status(self):
        return {'rawg': bool(os.environ.get('RAWG_API_KEY')), 'commons': True}

    def search(self, provider, query):
        self.store.require_admin()
        if provider not in {'rawg', 'commons'} or not isinstance(query, str) or not 2 <= len(query.strip()) <= 100:
            raise HubError('Escolha um provedor e pesquise de 2 a 100 caracteres.')
        query = query.strip()
        cache_key = provider + ':' + query.casefold()
        with self.store.connect() as db:
            cached = db.execute('SELECT payload FROM api_cache WHERE cache_key=? AND expires>?', (cache_key, time.time())).fetchone()
        if cached:
            return json.loads(cached['payload'])
        if not self.lock.acquire(blocking=False):
            raise HubError('Já existe uma busca externa em andamento.')
        try:
            if time.monotonic() - self.last_request < 2:
                raise HubError('Aguarde dois segundos entre buscas.')
            if provider == 'rawg':
                key = os.environ.get('RAWG_API_KEY', '').strip()
                if not key:
                    raise HubError('Configure RAWG_API_KEY no ambiente do launcher para pesquisar jogos.')
                url = 'https://api.rawg.io/api/games?' + urllib.parse.urlencode({'key': key, 'search': query, 'page_size': 8})
            else:
                url = 'https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode({
                    'action': 'query', 'format': 'json', 'generator': 'search', 'gsrsearch': query,
                    'gsrnamespace': 6, 'gsrlimit': 12, 'prop': 'imageinfo', 'iiprop': 'url|extmetadata|mime', 'iiurlwidth': 800})
            self.last_request = time.monotonic()
            request = urllib.request.Request(url, headers={'User-Agent': 'OrbitLocalHub/0.2 (educational desktop launcher)', 'Accept': 'application/json'})
            try:
                with urllib.request.build_opener(NoRedirect()).open(request, timeout=15) as response:
                    data = response.read(2_000_001)
                if len(data) > 2_000_000:
                    raise HubError('A resposta do provedor excedeu o limite permitido.')
                payload = json.loads(data)
            except (OSError, ValueError):
                # Não repassar URLs de erro: a URL RAWG contém a chave.
                raise HubError('A busca externa falhou. Verifique rede, configuração e limite do provedor.') from None
            results = self._rawg(payload) if provider == 'rawg' else self._commons(payload)
            with self.store.connect() as db:
                db.execute('DELETE FROM api_cache WHERE expires<?', (time.time(),))
                db.execute('INSERT OR REPLACE INTO api_cache VALUES(?,?,?)', (cache_key, json.dumps(results, ensure_ascii=False), time.time()+86400))
            return results
        finally:
            self.lock.release()

    def _rawg(self, payload):
        results = []
        for item in payload.get('results', [])[:8]:
            image = item.get('background_image')
            if not valid_image(image) or not isinstance(item.get('id'), int):
                continue
            slug = item.get('slug', '')
            if not re.fullmatch(r'[a-z0-9-]{1,200}', slug):
                continue
            results.append({'id': str(item['id']), 'title': str(item.get('name', 'Jogo'))[:100],
                            'image': image, 'source_url': 'https://rawg.io/games/' + slug,
                            'attribution': 'Dados e imagem: RAWG', 'license': 'Uso sujeito aos termos RAWG e aos direitos da imagem',
                            'details': 'Lançamento: ' + str(item.get('released') or 'não informado')})
        return results

    def _commons(self, payload):
        results = []
        for item in payload.get('query', {}).get('pages', {}).values():
            info = (item.get('imageinfo') or [{}])[0]
            meta = info.get('extmetadata', {})
            license_name = PlainText(meta.get('LicenseShortName', {}).get('value', '')).text()
            image = info.get('thumburl') or info.get('url')
            source = info.get('descriptionurl', '')
            if not valid_image(image) or not https_host(source, {'commons.wikimedia.org'}):
                continue
            if license_name not in {'CC0', 'Public domain'} and not re.fullmatch(r'CC BY(?:-SA)? [1-4]\.0', license_name):
                continue
            if info.get('mime') not in {'image/jpeg', 'image/png', 'image/webp'}:
                continue
            artist = PlainText(meta.get('Artist', {}).get('value', 'Autor indicado na página da imagem')).text()
            results.append({'id': str(item['pageid']), 'title': str(item.get('title', 'Imagem'))[:150],
                            'image': image, 'source_url': source, 'attribution': artist + ' / Wikimedia Commons',
                            'license': license_name, 'details': 'Confira a licença e os créditos na fonte.'})
        return results[:8]

    def apply_cover(self, game_id, provider, query, result_id):
        with self.store.lock:
            user = self.store.require_admin()
            self.store.game(game_id)
            if self.store.sessions:
                raise HubError('Encerre a partida antes de alterar capas.')
            if provider not in {'rawg', 'commons'} or not isinstance(query, str) or not isinstance(result_id, str):
                raise HubError('Seleção de capa inválida.')
            with self.store.connect() as db:
                row = db.execute('SELECT payload FROM api_cache WHERE cache_key=? AND expires>?', (provider+':'+query.strip().casefold(), time.time())).fetchone()
                result = next((r for r in json.loads(row['payload']) if r['id']==result_id), None) if row else None
                if not result or not valid_image(result['image']):
                    raise HubError('Refaça a busca e escolha uma imagem dos resultados.')
                db.execute('UPDATE games SET capa=? WHERE id=?', (result['image'], game_id))
                db.execute('INSERT OR REPLACE INTO game_assets VALUES(?,?,?,?,?)', (game_id, provider, result['source_url'], result['attribution'], result['license']))
                self.store._audit(db, user['id'], 'set_external_cover', game_id)
        return {'saved': True}
