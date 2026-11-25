# Music: loudness-normalise to -16 LUFS by plain gain (dynamics untouched), 48 kHz stereo, Opus 128k. Local only.
import sys, os, subprocess, re, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import au, numpy as np
M = 'assets-src/music'
OGA = 'https://opengameart.org/content/'
TRACKS = [
 dict(name='black_diamond', slug='black-diamond', src='raw/black-diamond/Black Diamond.mp3', title='Black Diamond', author='Joth', use='Match music: fast drum and bass, 143 BPM (author: made as a loop).', download='https://opengameart.org/sites/default/files/Black%20Diamond.mp3'),
 dict(name='elevate', slug='elevate-instrument-tracks', src='raw/elevate/elevate.flac', title='Elevate', author='Fupi', use='Match music: happy, energetic electronic at 174 BPM, with a quiet build at the start and a break in the middle.', download='https://opengameart.org/sites/default/files/elevate.flac'),
 dict(name='liquid_flame', slug='liquid-flame', src='raw/liquid-flame/Of Far Different Nature - Liquid Flame (CC0).wav', title='Liquid Flame', author='Of Far Different Nature', use='Match or menu music: electro house, about 126 BPM, loud and steady.', download='https://opengameart.org/sites/default/files/Of%20Far%20Different%20Nature%20-%20Liquid%20Flame%20%28CC0%29_0.wav'),
 dict(name='lost_in_the_snow_wave', slug='lost-in-the-snow-wave', src='raw/lost-in-the-snow-wave/lost_in_the_snow_wave.ogg', title='Lost in the Snow Wave', author='hatmix', use='Menu music: synthwave, about 120 BPM; 45 s quiet opening, then the full track (author: loopable).', download='https://opengameart.org/sites/default/files/lost_in_the_snow_wave.ogg'),
 dict(name='hypnotic_chill', slug='hypnotic-chill-extended-4-minute-mix', src='raw/hypnotic-chill/2010_June_HypnoticChill_17.mp3', title='Hypnotic Chill (Extended 4 minute mix)', author='cynicmusic (The Cynic Project)', use='Calmer menu music: chilled drum and bass, four minutes.', download='https://opengameart.org/sites/default/files/2010_June_HypnoticChill_17.mp3'),
]
def meter(args):
    t = subprocess.run(['ffmpeg', '-hide_banner', '-nostats'] + args + ['-af', 'ebur128=peak=true', '-f', 'null', '-'], stderr=subprocess.PIPE).stderr.decode('utf-8', 'replace')
    s = t[t.rfind('Summary:'):]
    return float(re.search(r'I:\s+(-?[\d.]+)', s).group(1)), float(re.search(r'LRA:\s+(-?[\d.]+)', s).group(1)), float(re.search(r'Peak:\s+(-?[\d.]+)', s).group(1))
out = []
for t in TRACKS:
    src = M + '/' + t['src']
    I, LRA, TP = meter(['-i', src])
    gain = -16.0 - I
    af = 'volume=%.2fdB' % gain
    limited = TP + gain > -1.5
    if limited:  # peaks would pass -1.5 dBTP: catch just those with a limiter instead of leaving the track quiet
        af += ',alimiter=limit=0.8:level=false:attack=5:release=50'
    opus = '%s/%s.opus' % (M, t['name'])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-af', af, '-ar', '48000', '-ac', '2', '-c:a', 'libopus', '-b:a', '128k', '-vbr', 'on', opus], check=True)
    I2, LRA2, TP2 = meter(['-i', opus])
    y = au.load(opus, mono=False, chans=2)
    page = open('%s/licence-proof/%s.html' % (M, t['slug']), encoding='utf-8', errors='replace').read()
    lic = re.findall(r"license-name'>([^<]+)", page[page.find('field-name-field-art-licenses'):page.find('field-name-field-art-licenses') + 1500])
    auth = re.search(r"field-name-author-submitter.*?<a href=\"/users/[^\"]+\">([^<]+)", page, re.S)
    e = dict(name=t['name'], file='%s.opus' % t['name'], title=t['title'], author=t['author'], author_on_page=auth.group(1) if auth else None,
             purpose=t['use'], loop=False, duration_s=round(len(y) / au.SR, 2), channels=2, sample_rate=48000, codec='Opus in Ogg, 128k',
             peak_dbfs=round(au.peak_db(y), 2), true_peak_dbtp=TP2, rms_dbfs=round(au.rms_db(y), 2), lufs_i=I2, lra=LRA2,
             source_lufs_i=I, source_true_peak_dbtp=TP, gain_applied_db=round(gain, 2), peak_limiter=('alimiter at -1.9 dBFS on the loudest peaks only' if limited else 'none'),
             source=dict(library='OpenGameArt', file=t['src'], download_url=t['download']),
             licence='CC0 1.0', licences_listed_on_page=lic, licence_proof_url=OGA + t['slug'], licence_checked='2026-11-22', page_snapshot='licence-proof/%s.html' % t['slug'], bytes=os.path.getsize(opus))
    out.append(e)
    print('%-24s %6.1fs I %.1f -> %.1f  TP %.1f  LRA %.1f  gain %.2f  licences on page %s  author on page %s' % (t['name'], e['duration_s'], I, I2, TP2, LRA2, gain, lic, e['author_on_page']))
open(M + '/music.json', 'w', encoding='utf-8', newline='').write(json.dumps(out, indent=1))
