# Jump: a pneumatic piston firing (blendi's pick A of four, 2026-11-24, replacing a thump + air burst that sounded
# like a balloon letting go). Three takes from a nail gun's shot pitched down, with a low kick under it.
# Sonniss (games only, never passed on as files): Fascinated Sound - Scene Shop Tool Box; Shapeforms - Hit & Punch.
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(__file__))
from cand import *
NAIL = '2017/Fascinated Sound - Scene Shop Tool Box/Impact Nail Gun 01 Single Shot Compressed Air and Action.wav'
THUD = '2020/Shapeforms - Hit & Punch/IMPACT_LOW_THUD_10.wav'
WAV = 'assets-src/audio/wav/'
takes = [(0.80, -5, 130), (0.76, -4.5, 120), (0.84, -5.5, 140)]
new = []
for i, (rate, tdb, tlp) in enumerate(takes, 1):
    y = mix([lay(NAIL, .07, .3, 0, rate=rate, hp=80, fade=.12), lay(THUD, 0, .12, tdb, lp=tlp)])
    y = y / np.max(np.abs(y)) * 10 ** (-3 / 20)
    w = WAV + f'jump_piston_{i}.wav'; write(w, y); new.append(y)
    o = GAME + f'jump_piston_{i}.opus'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', w, '-c:a', 'libopus', '-b:a', '96k', '-vbr', 'on', '-application', 'audio', o], check=True)
    print(o, os.path.getsize(o), f'{len(y)/SR:.3f}s', bands(y))
if '--levels' in sys.argv:
    g = lambda n: load(GAME + n + '.opus')
    def at(x, d, n): z = np.zeros(n); z[int(d * SR):int(d * SR) + len(x)] += x[:n - int(d * SR)]; return z
    def rs(x, r): return resample_poly(x, 1000, int(round(1000 * r))) if r != 1 else x
    J = [(g('jump_1'), 0), (g('jump_2'), -1.5), (g('jump_3'), 0)]
    air = rs(g('flip_whoosh_2'), 1.35); air = filt(air[:int(.3 * SR)], hp=1500, order=2) * 10 ** ((-2.2 - 14) / 20)
    N = int(.6 * SR)
    oj = np.mean([loud(at(filt(x, hp=160, order=2) * 10 ** ((gg - 12) / 20), 0, N) + at(air, .04, N)) for x, gg in J])
    W = [(g('flip_whoosh_1'), 1.9), (g('flip_whoosh_3'), -4.5)]
    odj = np.mean([loud(at(filt(rs(x, 1.18), hp=120, order=2) * 10 ** ((gg - 11) / 20), 0, N) + at(rs(w, 1.15) * 10 ** ((wg - 16.5) / 20), 0, N)) for (x, gg) in J for (w, wg) in W])
    odt = np.mean([loud(filt(rs(x, .9), lp=900, order=2) * 10 ** ((gg - 14) / 20)) for x, gg in J])
    nj = np.mean([loud(filt(y, hp=80, order=2)) for y in new])
    ndj = np.mean([loud(filt(rs(y, .93), hp=80, order=2)) for y in new])
    ndt = np.mean([loud(filt(rs(y, .9), lp=900, order=2)) for y in new])
    print(f'jump db {oj - nj:.1f}  doubleJump db {odj - ndj:.1f}  dodgeThump db {odt - ndt:.1f}')
