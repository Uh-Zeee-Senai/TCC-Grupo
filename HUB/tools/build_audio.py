"""Trilhas originais sintetizadas do ORBIT. Sem samples ou músicas de terceiros."""
from array import array
import math
from pathlib import Path
import sys
import wave


def build(name, chords, pulse=False):
    sample_rate, duration = 16000, 24
    samples = array('h')
    for i in range(sample_rate * duration):
        t = i / sample_rate
        chord = chords[int(t // 6) % 4]
        phase = t % 6
        envelope = min(1, phase / 1.0, (6-phase) / 1.0)
        pad = sum(math.sin(math.tau * frequency * t) for frequency in chord) / len(chord)
        value = pad * envelope * 0.18
        if pulse:
            step = int(t / .6)
            note = chord[step % len(chord)] * 2
            local = t % .6
            value += math.sin(math.tau*note*t) * math.exp(-local*9) * min(1, local/.008) * .08
        value *= min(1, t/.04, (duration-t)/.04)
        samples.append(int(max(-.8, min(.8, value))*32767))
    if sys.byteorder != 'little':
        samples.byteswap()
    target = Path(__file__).resolve().parents[1] / 'audio' / (name+'.wav')
    target.parent.mkdir(exist_ok=True)
    with wave.open(str(target), 'wb') as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)
        audio.writeframes(samples.tobytes())


if __name__ == '__main__':
    build('orbit', [(130.81,164.81,196), (110,130.81,164.81), (87.31,130.81,174.61), (98,146.83,196)])
    build('circuit', [(130.81,164.81,196), (146.83,174.61,220), (110,164.81,220), (98,146.83,196)], True)
    build('suspense', [(65.41,98,155.56), (73.42,110,164.81), (58.27,87.31,138.59), (65.41,98,146.83)])
    print('3 trilhas WAV originais, 24 segundos, mono / 16 kHz.')
