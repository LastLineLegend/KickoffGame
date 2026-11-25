# Builds every car-ball sound from its source recordings: cut, layer, loop, normalise, encode, measure.
# All local (ffmpeg + numpy). Sonniss files never leave this PC and are never sent to any AI tool.
#   python -I build.py            builds everything
#   python -I build.py name ...   builds only the named sounds (the manifest keeps the rest)
import sys, os, glob, json, subprocess, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.signal import resample_poly
from fractions import Fraction
import au
from spec import ITEMS

SR = au.SR
ROOT = 'assets-src/audio'
SONNISS = 'sonniss'
FREESOUND = ROOT + '/raw/freesound'
SON_FILES = {f['local']: f for f in json.load(open(SONNISS + '/files-carball.json', encoding='utf-8'))}
FS_META = json.load(open(FREESOUND + '/freesound.json', encoding='utf-8'))
SONNISS_LICENCE = 'Sonniss GDC Game Audio Bundle licence: royalty-free in games and media, no attribution needed; never redistributed as sound files; never used with AI tools'
SONNISS_LICENCE_URL = 'https://sonniss.com/gdc-bundle-license/'


def resolve(src):
    """'s:<glob under the Sonniss folder>' or 'f:<freesound id>'"""
    kind, pat = src.split(':', 1)
    if kind == 'f':
        m = FS_META[pat]
        return FREESOUND + '/' + m['file'], dict(
            library='Freesound', pack='', file=m['title'], author=m['creator'],
            licence='CC0 1.0' if 'zero' in m['licence_on_page'] else m['licence_on_page'],
            licence_proof_url=m['page'], url=m['page'],
            note='cut from the HQ MP3 preview (the original file needs a Freesound sign-in)',
            local='raw/freesound/' + m['file'])
    hits = glob.glob(SONNISS + '/' + pat)
    if len(hits) != 1:
        raise SystemExit('source %r matched %d files' % (pat, len(hits)))
    p = hits[0].replace('\\', '/')
    rel = p[len(SONNISS) + 1:]
    year, pack, fname = rel.split('/', 2)
    f = SON_FILES.get(p)
    return p, dict(library='Sonniss GDC Game Audio Bundle ' + ('2015' if year == '2015' else year), pack=pack, file=fname,
                   licence=SONNISS_LICENCE, licence_proof_url=SONNISS_LICENCE_URL,
                   url=f['url'] if f else 'https://ftpmirror.your.org/pub/misc/ (official mirror; file fetched earlier)',
                   local='sonniss/' + rel)


def resample(x, rate):
    """Play at `rate` times the speed (pitch and length both change), like a sampler."""
    if abs(rate - 1) < 1e-6:
        return x
    fr = Fraction(1 / rate).limit_denominator(200)
    return resample_poly(x, fr.numerator, fr.denominator, axis=0)


def to_ch(x, ch):
    if ch == 1:
        return x if x.ndim == 1 else x.mean(axis=1)
    return np.stack([x, x], axis=1) if x.ndim == 1 else x


def trim_onset(x, rel=0.05, pre=0.004):
    m = np.abs(x if x.ndim == 1 else x.mean(axis=1))
    if m.max() <= 0:
        return x
    i = int(np.argmax(m > rel * m.max()))
    return x[max(0, i - int(pre * SR)):]


def layer(l, ch):
    p, meta = resolve(l['src'])
    a, b = l['a'], l['b']
    x = au.load(p, start=a, dur=b - a, mono=(ch == 1), chans=ch)
    if l.get('onset'):
        x = trim_onset(x)
    if l.get('rate'):
        x = resample(x, l['rate'])
    if l.get('hp'):
        x = au.highpass(x, l['hp'])
    if l.get('lp'):
        x = au.lowpass(x, l['lp'])
    x = au.fade(x, fin=l.get('fin', 0.003), fout=l.get('fout', 0.03))
    if 'rms' in l:
        x = x * 10 ** ((l['rms'] - au.rms_db(x)) / 20)
    elif 'peak' in l:
        x = au.norm_peak(x, l['peak'])
    x = x * 10 ** (l.get('gain', 0) / 20)
    meta['region_s'] = [a, b]
    for k in ('rate', 'hp', 'lp', 'gain', 'rms', 'peak', 'at'):
        if k in l:
            meta[k] = l[k]
    return x, int(l.get('at', 0) * SR), meta


def loop_aligned(x, length, xf, search=0.03, win=0.12):
    """Cuts a loop of about `length` s whose end runs into its start: the stretch right after the loop
    point is crossfaded over the loop's head, with the loop point nudged (+-search) to where the two
    match best. Linear fade when they match (periodic sound), equal power when they don't (noise)."""
    n, L, s = int(xf * SR), int(length * SR), int(search * SR)
    m = x if x.ndim == 1 else x.mean(axis=1)
    if len(m) < L + s + n + 1:
        raise SystemExit('loop region too short: need %.2fs, have %.2fs' % ((L + s + n) / SR, len(m) / SR))
    k = min(n, int(win * SR))
    head = m[:k] - m[:k].mean()
    best, bd = -2, 0
    for d in range(-s, s + 1, 2):
        t = m[L + d:L + d + k]
        t = t - t.mean()
        c = float(np.dot(head, t) / (np.linalg.norm(head) * np.linalg.norm(t) + 1e-12))
        if c > best:
            best, bd = c, d
    E = L + bd
    out = x[:E].copy()
    r = np.linspace(0, 1, n)
    gi, go = (r, 1 - r) if best > 0.6 else (np.sin(r * np.pi / 2), np.cos(r * np.pi / 2))
    if x.ndim > 1:
        gi, go = gi[:, None], go[:, None]
    out[:n] = x[:n] * gi + x[E:E + n] * go
    return out, best


def ebur(x):
    """Integrated loudness and true peak from ffmpeg's ebur128. Clips under 3 s are measured repeated
    back to back until they are 3 s long, since the meter needs 400 ms blocks."""
    method = 'file'
    y = x
    if len(x) < 3 * SR:
        reps = int(np.ceil(3 * SR / max(len(x), 1)))
        y = np.concatenate([x] * reps)
        method = 'repeated x%d (clip under 3 s)' % reps
    ch = 1 if y.ndim == 1 else y.shape[1]
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-f', 'f32le', '-ar', str(SR), '-ac', str(ch), '-i', 'pipe:0',
                        '-af', 'ebur128=peak=true', '-f', 'null', '-'], input=y.astype('<f4').tobytes(), stderr=subprocess.PIPE, stdout=subprocess.PIPE)
    t = r.stderr.decode('utf-8', 'replace')
    summ = t[t.rfind('Summary:'):]
    I = re.search(r'I:\s+(-?[\d.]+) LUFS', summ)
    tp = re.search(r'Peak:\s+(-?[\d.]+|-inf) dBFS', summ)
    return (float(I.group(1)) if I else None), (float(tp.group(1)) if tp and tp.group(1) != '-inf' else None), method


def decode(path, ch):
    return au.load(path, mono=(ch == 1), chans=ch)


def build(item):
    ch = item.get('ch', 1)
    parts, srcs = [], []
    for l in item['layers']:
        x, at, meta = layer(l, ch)
        parts.append((to_ch(x, ch), at))
        srcs.append(meta)
    n = max(at + len(x) for x, at in parts)
    mix = np.zeros(n) if ch == 1 else np.zeros((n, 2))
    for x, at in parts:
        mix[at:at + len(x)] += x
    info = {}
    if item.get('loop'):
        mix, corr = loop_aligned(mix, item['length'], item.get('xf', 0.3), search=0.07 if item.get('pitched') else 0.03, win=0.12)
        info['loop_join_match'] = round(corr, 3)
    else:
        mix = au.fade(mix, fin=item.get('fin', 0.002), fout=item.get('fout', 0.05))
    if item.get('hp'):
        mix = au.highpass(mix, item['hp'])
        if not item.get('loop'):
            mix = au.fade(mix, fin=0.002, fout=0.01)
    mix = au.norm_peak(mix, item.get('norm', -3.0))
    wav = '%s/wav/%s.wav' % (ROOT, item['name'])
    opus = '%s/final/%s.opus' % (ROOT, item['name'])
    au.write_wav(wav, mix)
    os.makedirs(os.path.dirname(opus), exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-c:a', 'libopus', '-b:a', item.get('bitrate', '96k'), '-vbr', 'on', '-application', 'audio', opus], check=True)
    y = decode(opus, ch)
    I, tp, method = ebur(y)
    e = dict(name=item['name'], file='final/%s.opus' % item['name'], wav='wav/%s.wav' % item['name'], category=item['cat'],
             purpose=item['purpose'], loop=bool(item.get('loop')), duration_s=round(len(y) / SR, 3), channels=ch, sample_rate=SR,
             codec='Opus in Ogg, %s' % item.get('bitrate', '96k'),
             peak_dbfs=round(au.peak_db(y), 2), true_peak_dbtp=tp, rms_dbfs=round(au.rms_db(y), 2), lufs_i=I, lufs_method=method,
             wav_peak_dbfs=round(au.peak_db(mix), 2), bytes=os.path.getsize(opus))
    if item.get('loop'):
        e['decoded_samples_match_wav'] = bool(len(y) == len(mix))
        e['seam_wav'] = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in au.seam_report(mix).items()}
        e['seam_opus'] = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in au.seam_report(y).items()}
        e.update(info)
        m = y if y.ndim == 1 else y.mean(axis=1)
        if item.get('pitched'):
            f, c = au.f0(m, lo=15, hi=400)
            e['ref_hz'] = round(f, 1)
            e['ref_hz_strength'] = round(c, 2)
            e['ref_hz_first_second'] = round(au.f0(m[:SR], lo=15, hi=400)[0], 1)
            e['ref_hz_last_second'] = round(au.f0(m[-SR:], lo=15, hi=400)[0], 1)
            e['ref_hz_note'] = 'strongest repeat rate found by autocorrelation between 15 and 400 Hz (for engines this is the engine cycle or a low multiple of it); use the ratios between loops of one set to map RPM to playback rate'
    if item.get('notes'):
        e['notes'] = item['notes']
    e['real_recording'] = item.get('real', True)
    e['sources'] = srcs
    return e


if __name__ == '__main__':
    only = set(sys.argv[1:])
    mpath = ROOT + '/tools/built.json'
    built = json.load(open(mpath, encoding='utf-8')) if os.path.exists(mpath) else {}
    for it in ITEMS:
        if only and it['name'] not in only:
            continue
        e = build(it)
        built[it['name']] = e
        seam = ''
        if e['loop']:
            seam = ' loop wav %s opus %s match %.2f len=%s' % ('ok' if e['seam_wav']['ok'] else 'CLICK?', 'ok' if e['seam_opus']['ok'] else 'CLICK?', e['loop_join_match'], e['decoded_samples_match_wav'])
        print('%-26s %6.2fs ch%d pk %6.1f rms %6.1f I %s%s' % (e['name'], e['duration_s'], e['channels'], e['peak_dbfs'], e['rms_dbfs'], e['lufs_i'], seam))
    names = [i['name'] for i in ITEMS]
    built = {k: built[k] for k in names if k in built}
    open(mpath, 'w', encoding='utf-8', newline='').write(json.dumps(built, indent=1))
    print(len(built), 'built of', len(names))
