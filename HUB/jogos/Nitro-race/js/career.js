// A primeira passagem pela linha encerra o grid e inicia a volta 1.
export function finishResult(player, opponents, track, laps) {
  if (player.lap <= laps) return null;
  const finish = player.raceTime[laps + 1];
  const elapsed = Math.round(finish - player.raceTime[1]);
  if (!Number.isFinite(elapsed) || elapsed <= 0) return null;
  const ahead = opponents.filter(car => {
    const crossing = car.raceTime[laps + 1];
    return crossing !== undefined && (crossing < finish ||
      (crossing === finish && car.trackPosition > player.trackPosition));
  }).length;
  return { track, place: ahead + 1, elapsed, score: 1000 + (opponents.length - ahead) * 100 };
}

export function updateCareer(previous, result) {
  const records = { ...(previous?.records || {}) };
  const old = records[result.track];
  records[result.track] = {
    races: (old?.races || 0) + 1,
    bestTime: Math.min(old?.bestTime || Infinity, result.elapsed),
    bestPlace: Math.min(old?.bestPlace || Infinity, result.place),
  };
  return { version: 1, lastTrack: result.track, records };
}

export class RaceCareer {
  constructor(bridge) {
    this.bridge = bridge;
    this.profile = null;
    this.pending = null;
    this.loading = null;
  }

  async load() {
    if (this.profile) return this.profile;
    if (!this.loading) {
      this.loading = (async () => {
        const result = await this.bridge.load_progress();
        if (!result.ok) throw Error('Não foi possível abrir seu histórico.');
        const saved = result.data.progress;
        if (saved.version && saved.version !== 1) throw Error('O perfil pertence a outra versão do jogo.');
        this.profile = saved;
        return saved;
      })().finally(() => { this.loading = null; });
    }
    return this.loading;
  }

  async finish(result) {
    const previous = await this.load();
    if (!this.pending) this.pending = updateCareer(previous, result);
    const reply = await this.bridge.save_result(this.pending, result.score, 'solo');
    if (!reply.ok) throw Error('O MID Launcher não confirmou a gravação.');
    this.profile = this.pending;
    this.pending = null;
  }
}
