# Candidate builder: layers of slices from Sonniss recordings -> one sound. Local only.
import sys, json, numpy as np, wave
from scipy.signal import butter, sosfilt, resample_poly
sys.path.insert(0, 'assets-src/audio/tools')
from au import load
SR = 48000
R = 'sonniss/'
GAME = 'game/public/audio/sfx/'
_cache = {}
def src(p):
    if p not in _cache: _cache[p] = load(p if ':' in p else R + p)
    return _cache[p]
def filt(x, hp=None, lp=None, order=4):
    if hp: x = sosfilt(butter(order, hp, 'hp', fs=SR, output='sos'), x)
    if lp: x = sosfilt(butter(order, lp, 'lp', fs=SR, output='sos'), x)
    return x
def lay(path, start, dur, db=0, at=0.0, hp=None, lp=None, rate=1.0, fade=0.03, attack=0.001, shelf=None):
    x = src(path)
    a = int(max(0, start - 0.002) * SR); b = a + int(dur * rate * SR) + int(0.002 * SR)
    x = x[a:b].copy()
    if rate != 1.0:
        up, dn = 1000, int(round(1000 * rate)); x = resample_poly(x, up, dn)
    x = filt(x, hp, lp)
    n = len(x); fa = max(1, int(attack * SR)); ff = max(1, int(min(fade, dur * 0.9) * SR))
    x[:fa] *= np.linspace(0, 1, fa); x[-ff:] *= np.cos(np.linspace(0, np.pi / 2, ff)) ** 2
    return (int(at * SR), x * 10 ** (db / 20))
def mix(layers, peak=-3.0):
    n = max(o + len(x) for o, x in layers); y = np.zeros(n)
    for o, x in layers: y[o:o + len(x)] += x
    y = np.tanh(y / (np.max(np.abs(y)) + 1e-9) * 1.2) # gentle glue
    return y / np.max(np.abs(y)) * 10 ** (peak / 20)
def loud(y):  # short-term loudness proxy: top 50 ms RMS, K-ish weighting (hp 60)
    z = filt(y, hp=60, order=2); w = int(0.05 * SR)
    return max(20 * np.log10(np.sqrt(np.mean(z[i:i + w] ** 2)) + 1e-9) for i in range(0, max(1, len(z) - w), w // 4))
def level(y, target=-14.0):
    return y * 10 ** ((target - loud(y)) / 20)
def bands(y):
    X = np.abs(np.fft.rfft(y)) ** 2; f = np.fft.rfftfreq(len(y), 1 / SR); t = X.sum()
    return ' '.join(f"{10*np.log10(X[(f>=a)&(f<b)].sum()/t+1e-12):5.1f}" for a, b in [(20,120),(120,400),(400,2000),(2000,6000),(6000,20000)])
def write(path, y):
    y = np.clip(y, -1, 1); s = (y * 32767).astype('<i2')
    with wave.open(path, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(s.tobytes())
def seq(parts, gap=0.7):
    out = []
    for p in parts: out += [p, np.zeros(int(gap * SR))]
    return np.concatenate(out)
