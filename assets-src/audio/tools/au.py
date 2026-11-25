# Local audio helpers for the car-ball sound work. ffmpeg decodes; numpy measures. Nothing leaves this PC.
import subprocess, sys, json, os, wave
import numpy as np

FF = 'ffmpeg'
SR = 48000


def load(path, sr=SR, mono=True, chans=None, start=None, dur=None, pan=None):
    """Decode to float32. mono=True mixes down; chans picks a channel count; pan is an ffmpeg pan filter."""
    cmd = [FF, '-v', 'error']
    if start is not None:
        cmd += ['-ss', str(start)]
    if dur is not None:
        cmd += ['-t', str(dur)]
    cmd += ['-i', path]
    n = 1 if mono else (chans or 2)
    if pan:
        cmd += ['-af', pan]
    cmd += ['-ac', str(n), '-ar', str(sr), '-f', 'f32le', '-']
    raw = subprocess.run(cmd, stdout=subprocess.PIPE, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    if n > 1:
        x = x.reshape(-1, n)
    return x.astype(np.float64)


def db(v):
    return 20 * np.log10(np.maximum(np.abs(v), 1e-10))


def rms_db(x):
    return float(db(np.sqrt(np.mean(np.square(x))) if len(x) else 0.0))


def peak_db(x):
    return float(db(np.max(np.abs(x)) if len(x) else 0.0))


def frames_rms(x, sr=SR, win=0.02, hop=0.01):
    w, h = int(win * sr), int(hop * sr)
    if x.ndim > 1:
        x = x.mean(axis=1)
    n = max(0, (len(x) - w) // h + 1)
    if n == 0:
        return np.zeros(0)
    idx = np.arange(w)[None, :] + h * np.arange(n)[:, None]
    return np.sqrt(np.mean(np.square(x[idx]), axis=1))


def spectrum_stats(x, sr=SR):
    """centroid Hz, share of energy <120 Hz, 120-500, 500-2k, 2k-8k, >8k, flatness"""
    if x.ndim > 1:
        x = x.mean(axis=1)
    if len(x) < 256:
        return dict(centroid=0, bands=[0, 0, 0, 0, 0], flat=0)
    n = min(len(x), sr * 4)
    seg = x[:n] * np.hanning(n)
    S = np.abs(np.fft.rfft(seg)) ** 2
    f = np.fft.rfftfreq(n, 1 / sr)
    tot = S.sum() + 1e-20
    cen = float((S * f).sum() / tot)
    edges = [0, 120, 500, 2000, 8000, sr / 2 + 1]
    bands = [float(S[(f >= a) & (f < b)].sum() / tot) for a, b in zip(edges[:-1], edges[1:])]
    m = S[(f > 50) & (f < 12000)] + 1e-20
    flat = float(np.exp(np.mean(np.log(m))) / np.mean(m))
    return dict(centroid=cen, bands=bands, flat=flat)


def f0(x, sr=SR, lo=20, hi=400):
    """Strongest periodicity between lo and hi Hz (autocorrelation), with its strength 0..1."""
    if x.ndim > 1:
        x = x.mean(axis=1)
    n = min(len(x), sr)
    seg = x[:n] - np.mean(x[:n])
    # decimate to 4 kHz for speed
    d = sr // 4000
    seg = np.convolve(seg, np.ones(d) / d, mode='same')[::d]
    s = sr / d
    F = np.fft.rfft(seg, 2 * len(seg))
    ac = np.fft.irfft(np.abs(F) ** 2)[:len(seg)]
    if ac[0] <= 0:
        return 0.0, 0.0
    ac = ac / ac[0]
    a, b = int(s / hi), min(int(s / lo), len(ac) - 1)
    if b <= a:
        return 0.0, 0.0
    k = a + int(np.argmax(ac[a:b]))
    return float(s / k), float(ac[k])


def events(x, sr=SR, thresh_db=-40, min_gap=0.25, min_len=0.03, pad=0.0, rel=True):
    """Split into sounding regions. Threshold is relative to the file's loudest 20 ms frame when rel."""
    r = frames_rms(x, sr)
    if len(r) == 0:
        return []
    d = db(r)
    th = (d.max() + thresh_db) if rel else thresh_db
    on = d > th
    out, i, hop = [], 0, 0.01
    while i < len(on):
        if on[i]:
            j = i
            last = i
            while j < len(on) and (on[j] or (j - last) * hop < min_gap):
                if on[j]:
                    last = j
                j += 1
            a, b = i * hop, (last + 2) * hop
            if b - a >= min_len:
                out.append((max(0, a - pad), b + pad))
            i = j
        else:
            i += 1
    return out


def describe(x, sr=SR):
    st = spectrum_stats(x, sr)
    return 'pk %6.1f rms %6.1f cen %5.0f bands %s flat %.3f' % (
        peak_db(x), rms_db(x), st['centroid'], ' '.join('%2.0f' % (100 * b) for b in st['bands']), st['flat'])


def write_wav(path, x, sr=SR):
    """16-bit would lose headroom on quiet tails; write 24-bit PCM."""
    x = np.clip(x, -1.0, 1.0)
    if x.ndim == 1:
        x = x[:, None]
    ints = np.round(x * 8388607.0).astype('<i4')
    b = ints.astype('<i4').tobytes()
    a = np.frombuffer(b, dtype=np.uint8).reshape(-1, 4)[:, :3].tobytes()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, 'wb') as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(3)
        w.setframerate(sr)
        w.writeframes(a)


def fade(x, sr=SR, fin=0.002, fout=0.02, curve=2.0):
    x = x.copy()
    a, b = int(fin * sr), int(fout * sr)
    if a > 0:
        g = np.linspace(0, 1, a) ** 1.0
        x[:a] = x[:a] * (g if x.ndim == 1 else g[:, None])
    if b > 0:
        g = np.linspace(1, 0, b) ** curve
        x[-b:] = x[-b:] * (g if x.ndim == 1 else g[:, None])
    return x


def norm_peak(x, target_db=-3.0):
    p = np.max(np.abs(x))
    return x if p <= 0 else x * (10 ** (target_db / 20) / p)


def highpass(x, hz, sr=SR):
    from scipy.signal import butter, sosfiltfilt
    sos = butter(2, hz, 'hp', fs=sr, output='sos')
    return sosfiltfilt(sos, x, axis=0)


def lowpass(x, hz, sr=SR, order=4):
    from scipy.signal import butter, sosfiltfilt
    sos = butter(order, hz, 'lp', fs=sr, output='sos')
    return sosfiltfilt(sos, x, axis=0)


def make_loop(x, sr=SR, xf=0.5):
    """Seamless loop: the tail is crossfaded (equal power) into the head, so end -> start is continuous.
    Output length = len(x) - xf."""
    n = int(xf * sr)
    body = x[:len(x) - n].copy()
    tail = x[len(x) - n:]
    t = np.linspace(0, np.pi / 2, n)
    gi, go = np.sin(t), np.cos(t)
    if x.ndim > 1:
        gi, go = gi[:, None], go[:, None]
    body[:n] = body[:n] * gi + tail * go
    return body


def seam_report(x, sr=SR):
    """Measures the join when the loop is played twice. A click is a jump no bigger step exists for
    inside the loop, so the seam's sample step and its second difference are compared with the loop's
    own: against the 99.9th percentile of steps and against the largest second difference anywhere."""
    m = x if x.ndim == 1 else x.mean(axis=1)
    y = np.concatenate([m, m])
    n = len(m)
    step = abs(y[n] - y[n - 1])
    inner = np.abs(np.diff(m))
    p999 = float(np.percentile(inner, 99.9))
    d2 = np.abs(np.diff(y, 2))
    seam_d2 = float(d2[n - 2:n].max())
    inner_d2 = np.abs(np.diff(m, 2))
    w = int(0.05 * sr)
    return dict(seam_step=float(step), p999_inner_step=p999, max_inner_step=float(inner.max()),
                seam_step_percentile=float((inner < step).mean() * 100),
                seam_d2=seam_d2, p999_inner_d2=float(np.percentile(inner_d2, 99.9)), max_inner_d2=float(inner_d2.max()),
                rms_50ms_before_db=rms_db(y[n - w:n]), rms_50ms_after_db=rms_db(y[n:n + w]),
                ok=bool(step <= max(p999, 1e-4) and seam_d2 <= max(float(inner_d2.max()), 1e-4)))


if __name__ == '__main__':
    # python -I au.py events <file> [thresh_db] [min_gap]   |   python -I au.py profile <file> [step]
    mode, path = sys.argv[1], sys.argv[2]
    x = load(path)
    print('%s  dur %.2fs  %s' % (os.path.basename(path)[:90], len(x) / SR, describe(x)))
    if mode == 'events':
        th = float(sys.argv[3]) if len(sys.argv) > 3 else -35
        gap = float(sys.argv[4]) if len(sys.argv) > 4 else 0.3
        ev = events(x, thresh_db=th, min_gap=gap)
        for a, b in ev[:int(sys.argv[5]) if len(sys.argv) > 5 else 60]:
            s = x[int(a * SR):int(b * SR)]
            print('  %7.2f-%7.2f (%5.2fs) %s' % (a, b, b - a, describe(s)))
        print('  events:', len(ev))
    else:
        step = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
        n = int(step * SR)
        for i in range(0, len(x) - n + 1, n):
            s = x[i:i + n]
            f, c = f0(s)
            fr = db(frames_rms(s) + 1e-10)
            print('  %7.1f  rms %6.1f  var %4.1f  f0 %6.1f (%.2f)  %s' % (i / SR, rms_db(s), float(fr.std()), f, c, describe(s)[20:]))
