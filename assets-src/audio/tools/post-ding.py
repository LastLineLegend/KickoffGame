# Ball on a goal post or the crossbar: a metal pole struck, with our ball hit under it (blendi's pick A of four,
# 2026-11-24). Three takes, a little apart in pitch. Freesound 336000 "Metal Pole Hit" by Ev-Dawg, CC0.
import sys, os, glob, subprocess
sys.path.insert(0, os.path.dirname(__file__))
from cand import *
POLE = glob.glob('assets-src/audio/raw/freesound/336000/*.mp3')[0]
KICK = GAME + 'ball_kick_1.opus'
WAV = 'assets-src/audio/wav/'
new = []
for i, rate in enumerate([1.0, 0.94, 1.06], 1):
    y = mix([lay(POLE, .04, .45, 0, hp=150, fade=.25, rate=rate), lay(KICK, 0, .12, -7, fade=.05)])
    y = y / np.max(np.abs(y)) * 10 ** (-3 / 20)
    w = WAV + f'post_ding_{i}.wav'; write(w, y); new.append(y)
    o = GAME + f'post_ding_{i}.opus'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', w, '-c:a', 'libopus', '-b:a', '96k', '-vbr', 'on', '-application', 'audio', o], check=True)
    print(o, os.path.getsize(o), f'{len(y)/SR:.2f}s')
old = load(GAME + 'ball_wall_metal_1.opus')
print(f'db to match the old knock (at -12): {-12 + loud(old) - np.mean([loud(y) for y in new]):.1f}')
