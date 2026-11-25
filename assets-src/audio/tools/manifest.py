# Writes audio/manifest.json from what build.py and music.py measured, plus the pointers to the raw files.
import sys, os, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import au
from spec import ITEMS

ROOT = 'assets-src'
built = json.load(open(ROOT + '/audio/tools/built.json', encoding='utf-8'))
music = json.load(open(ROOT + '/music/music.json', encoding='utf-8'))
order = [i['name'] for i in ITEMS]
missing = [n for n in order if n not in built]
assert not missing, missing


def logspec(name):
    x = au.load('%s/audio/wav/%s.wav' % (ROOT, name))
    n = len(x)
    X = np.abs(np.fft.rfft(x * np.hanning(n))) ** 2
    f = np.fft.rfftfreq(n, 1 / au.SR)
    g = np.exp(np.linspace(np.log(20), np.log(3000), 6000))
    k = max(1, int(1.0 / (f[1] - f[0])))
    v = np.log(np.interp(g, f, np.convolve(X, np.ones(k) / k, mode='same')) + 1e-12)
    return v - np.convolve(v, np.ones(400) / 400, mode='same')


STEP = (np.log(3000) - np.log(20)) / 5999


def spectrum_ratio(a, b):
    """How much higher loop b is than loop a: the slide (on a log frequency axis) that best lays a's
    harmonics on b's."""
    A, B = logspec(a), logspec(b)
    c = np.correlate(B, A, mode='full')
    lags = np.arange(-len(A) + 1, len(A))
    m = (lags * STEP > np.log(0.8)) & (lags * STEP < np.log(4.0))
    return float(np.exp(lags[m][np.argmax(c[m])] * STEP))


SETS = {
    'A (engine bay, neutral)': ['engine_low', 'engine_mid', 'engine_high'],
    'B (intake, under load)': ['engine_load_low', 'engine_load_mid', 'engine_load_high'],
    'C (exhaust, under load)': ['engine_exhaust_low', 'engine_exhaust_mid', 'engine_exhaust_high'],
}
for label, names in SETS.items():
    acc = 1.0
    built[names[0]]['engine_set'] = label
    built[names[0]]['pitch_ratio_in_set'] = 1.0
    for a, b in zip(names[:-1], names[1:]):
        r1 = spectrum_ratio(a, b)
        r2 = built[b]['ref_hz'] / built[a]['ref_hz']
        agree = abs(r1 / r2 - 1) < 0.06
        acc *= (r1 + r2) / 2 if agree else r2
        built[b]['engine_set'] = label
        built[b]['pitch_ratio_in_set'] = round(acc, 3)
        built[b]['pitch_ratio_step'] = dict(from_loop=a, by_spectrum_slide=round(r1, 3), by_ref_hz=round(r2, 3), two_methods_agree=bool(agree))
    for n in names:
        built[n]['pitch_ratio_note'] = 'RPM of this loop relative to the lowest loop of its set (measured two ways; see pitch_ratio_step). To play a target RPM ratio r from this loop, set playbackRate = r / pitch_ratio_in_set. Absolute RPM is not known.'
built['engine_idle']['engine_set'] = 'A (engine bay, neutral)'
built['engine_idle']['pitch_ratio_note'] = 'Idle. Its RPM relative to engine_low could not be measured reliably (the two methods disagree); crossfade it out as the car moves off rather than pitching it up far.'

sounds = [built[n] for n in order]
cats = {}
for s in sounds:
    cats[s['category']] = cats.get(s['category'], 0) + 1

# pointers to the untouched Sonniss files
ptr = {}
for s in sounds:
    for src in s['sources']:
        if src['library'].startswith('Sonniss'):
            ptr.setdefault(src['local'], dict(local=src['local'], mirror_url=src['url'], pack=src['pack'], used_in=[]))['used_in'].append(s['name'])
os.makedirs(ROOT + '/audio/raw', exist_ok=True)
open(ROOT + '/audio/raw/sonniss-pointers.json', 'w', encoding='utf-8', newline='').write(json.dumps(dict(
    note='The untouched Sonniss downloads stay in sonniss (fetched by fetch-carball.mjs, listed in files-carball.json). They are not copied here: the licence forbids passing the files on.',
    files=sorted(ptr.values(), key=lambda p: p['local'])), indent=1))

man = dict(
    game='car-ball',
    made='2026-11-22',
    how='Every sound was picked and cut by measuring (levels, envelopes, spectra, pitch), not by ear: nobody has listened to these yet. Processing was local only (ffmpeg, numpy).',
    format=dict(final='Opus in an Ogg container (.opus), 48 kHz; 96 kbit/s for sounds, 128 kbit/s for music', wav='24-bit PCM, 48 kHz, the same cut before encoding',
                levels='Sounds: peak-normalised to -3 dBFS in the WAV (the Opus decode can land up to about 1 dB either side; both are listed). Music: -16 LUFS integrated, by plain gain.',
                measured='peak_dbfs, rms_dbfs, lufs_i and true_peak_dbtp are measured on the decoded final .opus. Integrated loudness needs 400 ms blocks, so clips under 3 s were measured repeated back to back (lufs_method says so).',
                loops='Loops are cut so the end runs into the start; seam_wav and seam_opus hold the measured join (file played twice). Play them with a Web Audio buffer source with loop = true: an <audio> element leaves a gap.'),
    rebuild='From audio/tools: python -I build.py (cuts and encodes every sound from spec.py), python -I music.py, then python -I manifest.py. The Sonniss files come back with: node sonniss/fetch-carball.mjs',
    licence_notes=[
        'Sonniss GDC bundle sounds: royalty-free in the game, no credit needed, but never passed on as sound files and never sent to an AI tool. A game that uses them cannot call its art CC0 or CC BY: set art_license to LicenseRef-Proprietary, or say in CREDITS.md that the Sonniss-derived sounds are outside the open licence. Do not put audio/wav or audio/final in a public repo as loose files.',
        'Freesound sounds here are all CC0 1.0 (checked on each sound\'s own page on 2026-11-22).',
        'Music is all CC0 1.0 from OpenGameArt (checked on each track\'s own page on 2026-11-22; a copy of each page is in music/licence-proof). Credit is not required; the authors would like it.',
    ],
    counts=dict(sounds=len(sounds), by_category=cats, loops=sum(1 for s in sounds if s['loop']), music=len(music),
                not_field_recordings=[s['name'] for s in sounds if not s['real_recording']]),
    sounds=sounds,
    music=music,
)
open(ROOT + '/audio/manifest.json', 'w', encoding='utf-8', newline='').write(json.dumps(man, indent=1, ensure_ascii=False))
print(json.dumps(man['counts'], indent=1))
for n in order:
    if 'pitch_ratio_in_set' in built[n]:
        print(n, built[n]['pitch_ratio_in_set'], built[n].get('pitch_ratio_step'))
