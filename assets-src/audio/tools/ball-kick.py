from cand import *
import subprocess, os
KICK = '2016/Stuart Duffield - Soccer SFX/Ball_Pass_03.wav'
DEEP = '2018/The Chris Alan - Hand-to-Hand Combat - Body Hits & Vocal Excursions/Hand-to-Hand Combat - Body Hits - Deep Punch 02.wav'
# four takes of candidate A (blendi's pick, 2026-11-24): pitch and weight vary a little
takes = [(1.00, .015, -5, 350), (0.95, .014, -4, 320), (1.05, .016, -6, 380), (0.91, .015, -4.5, 300)]
WAV = 'assets-src/audio/wav/'
os.makedirs(WAV, exist_ok=True)
new = []
for i, (rate, st, ddb, dlp) in enumerate(takes, 1):
    y = mix([lay(KICK, st, .12, 0, rate=rate, fade=.05), lay(DEEP, .015, .09, ddb, lp=dlp, rate=rate, fade=.05)])
    y = filt(y, hp=35, order=2)
    y = y / np.max(np.abs(y)) * 10 ** (-3 / 20)
    w = WAV + f'ball_kick_{i}.wav'; write(w, y); new.append(y)
    o = GAME + f'ball_kick_{i}.opus'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', w, '-c:a', 'libopus', '-b:a', '96k', '-vbr', 'on', '-application', 'audio', o], check=True)
    print(o, os.path.getsize(o), f'{len(y)/SR:.3f}s', bands(y))
def avg(fs, f=lambda x: x): return np.mean([loud(f(x)) for x in fs])
old = lambda n, k: [load(GAME + f'ball_hit_{n}_{i}.opus') for i in range(1, k + 1)]
H, M, L = old('heavy', 3), old('medium', 4), old('light', 4)
TH = [load(GAME + f'ball_bounce_{i}.opus') for i in range(1, 5)]
# old: heavy db -12 (gains 0, +1.5, +2), medium -13 hp150, light -13 hp400 cut .12 + thump -7 lp140 cut .12
oh = np.mean([loud(x) + g for x, g in zip(H, [0, 1.5, 2])]) - 12
om = avg(M, lambda x: filt(x, hp=150, order=2)) - 13
ol_parts = [filt(x[:int(.12 * SR)], hp=400, order=2) * 10 ** (-13 / 20) for x in L]
ot_parts = [filt(x[:int(.12 * SR)], lp=140, order=2) * 10 ** (-7 / 20) for x in TH]
olight = np.mean([loud(np.pad(a, (0, max(0, len(b) - len(a)))) + np.pad(b, (0, max(0, len(a) - len(b))))) for a, b in zip(ol_parts, ot_parts)])
nh = avg(new); nm = avg(new, lambda x: filt(x, hp=150, order=2)); nl = avg(new, lambda x: filt(x, lp=2000, order=2))
print(f'heavy db {oh - nh:.1f}  medium db {om - nm:.1f}  light db {olight - nl:.1f}')
