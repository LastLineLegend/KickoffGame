import sys, os, subprocess, re, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import au, numpy as np
for p in sorted(glob.glob('assets-src/music/raw/*/*')):
    if not re.search(r'\.(mp3|ogg|wav|flac)$', p): continue
    t = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', p, '-af', 'ebur128=peak=true', '-f', 'null', '-'], stderr=subprocess.PIPE).stderr.decode('utf-8', 'replace')
    s = t[t.rfind('Summary:'):]
    I = re.search(r'I:\s+(-?[\d.]+)', s).group(1); LRA = re.search(r'LRA:\s+(-?[\d.]+)', s).group(1); TP = re.search(r'Peak:\s+(-?[\d.]+)', s).group(1)
    x = au.load(p, sr=11025)
    # tempo: autocorrelation of onset strength
    hop = 128; n = 1024
    fr = np.lib.stride_tricks.sliding_window_view(x, n)[::hop]
    S = np.abs(np.fft.rfft(fr * np.hanning(n), axis=1)); flux = np.maximum(S[1:] - S[:-1], 0).sum(axis=1); flux -= flux.mean()
    ac = np.correlate(flux[:6000], flux[:6000], 'full')[5999:] if len(flux) > 6000 else np.correlate(flux, flux, 'full')[len(flux) - 1:]
    fps = 11025 / hop
    lo, hi = int(fps * 60 / 200), int(fps * 60 / 70)
    k = lo + int(np.argmax(ac[lo:hi])); bpm = 60 * fps / k
    st = au.spectrum_stats(au.load(p, start=30, dur=4))
    env = [au.rms_db(x[i:i + 11025 * 5]) for i in range(0, len(x) - 11025 * 5, 11025 * 5)]
    print('%-22s %6.1fs I %6s LRA %4s TP %5s bpm~%5.1f (or %.0f) bands %s | 5s env %s' % (os.path.basename(os.path.dirname(p)), len(x) / 11025, I, LRA, TP, bpm, bpm * 2 if bpm < 100 else bpm / 2, ' '.join('%2.0f' % (100 * b) for b in st['bands']), ' '.join('%.0f' % e for e in env)))
