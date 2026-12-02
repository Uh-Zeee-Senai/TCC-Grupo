"""Perfil dos dois arcades. A fase é retomada com os pontos que havia na entrada."""
import os


class ArcadeProfile:
    def __init__(self):
        self.sdk = None
        self.name = os.environ.get('HUB_PLAYER', '')
        self.data = {'version': 1, 'stages': {}, 'records': {}}
        self.message = ''
        self.writable = False
        if os.environ.get('HUB_SESSION_TOKEN'):
            import hub_sdk
            self.sdk = hub_sdk
            response = self.sdk.load_progress()
            saved = response.get('data', {}).get('progress', {})
            if response['ok'] and isinstance(saved, dict) and saved.get('version', 1) == 1:
                self.writable = True
                for key in ('stages', 'records'):
                    if isinstance(saved.get(key), dict):
                        self.data[key] = saved[key]
            else:
                self.message = 'Perfil indisponível. Esta partida não será gravada.'

    @property
    def records(self):
        return self.data['records']

    def resume(self, coop, players):
        mode = 'coop' if coop else 'solo'
        checkpoint = self.data['stages'].get(mode, {})
        for player, values in zip(players, checkpoint.get('players', [])):
            for key in ('score', 'hp', 'ammo', 'weapon'):
                if key in player and type(values.get(key)) is int:
                    player[key] = values[key]
        return checkpoint.get('stage', 1)

    def record(self, coop, stage, players, *, checkpoint=False, finished=False):
        if not self.writable:
            return
        mode = 'coop' if coop else 'solo'
        if checkpoint:
            snapshot = [{k: p[k] for k in ('score', 'hp', 'ammo', 'weapon') if k in p} for p in players]
            self.data['stages'][mode] = {'stage': stage, 'players': snapshot}
        if finished:
            self.data['stages'].pop(mode, None)
        score = sum(p['score'] for p in players)
        stored = self.records.get(mode, [])
        if score and (not stored or stored[0]['score'] < score):
            self.records[mode] = [{'name': self.name, 'score': score, 'round': stage}]
        # Repete também um envio anterior que possa ter falhado.
        best = self.records.get(mode)
        result = (self.sdk.save_result(self.data, best[0]['score'], mode) if best
                  else self.sdk.save_progress(self.data))
        self.message = '' if result['ok'] else 'Falha ao salvar no MID Launcher. Confira a conexão com o launcher.'


def window_presets(pygame, logical_size):
    desktop = pygame.display.get_desktop_sizes()[0]
    limit = min(1, desktop[0] * .92 / logical_size[0], desktop[1] * .86 / logical_size[1])
    return [tuple(max(1, round(v * limit * factor)) for v in logical_size) for factor in (1, .85, .72)]


class ArcadeScreen:
    def __init__(self):
        self.buffer = None

    def present(self, pygame, canvas, screen, angle):
        source = pygame.transform.rotate(canvas, angle) if angle else canvas
        area = source.get_rect().fit(screen.get_rect())
        screen.fill((7, 10, 17))
        if area.size == source.get_size():
            screen.blit(source, area)
        else:
            if self.buffer is None or self.buffer.get_size() != area.size:
                self.buffer = pygame.Surface(area.size, depth=source)
            pygame.transform.scale(source, area.size, self.buffer)
            screen.blit(self.buffer, area)
        pygame.display.flip()
