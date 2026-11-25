# how far each reference take is from the average of the other takes (the reference's own spread), in the same measure
import numpy as np, json
import jd3m as M
from cand import load
R = M.R
for kind, files, dur in (('jump', ['jump_0.ogg', 'jump_1.ogg', 'jump_2.ogg', 'jump_3.ogg'], 1.3), ('dodge', ['flip_0.ogg', 'flip_1.ogg', 'flip_2.ogg', 'flip_3.ogg'], 1.9)):
    for f in files:
        others = [g for g in files if g != f]
        avg = M.average(others, dur); n = len(avg)
        x = load(R + f); o = M.onset_frame(x); b = M.bands(x)[o:o + n]
        if len(b) < n: b = np.vstack([b, np.full((n - len(b), b.shape[1]), -120.0)])
        fl = avg.max() - 60
        gap = np.mean(np.abs(np.maximum(b, fl) - np.maximum(avg, fl)), axis=0)
        print(f'{f}: {gap.mean():.1f} dB from the others (worst {M.CENT[np.argmax(gap)]:.0f} Hz {gap.max():.1f})')
