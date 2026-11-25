import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import au, subprocess
files = json.load(open('sonniss/files-carball.json'))
skip = ('Alfa Romeo', 'Skoda', 'Mazda', 'Aston', 'Ferrari', 'BMW', 'Porsche', 'RC Jet', 'Pulse Jet', 'Driving Forces', 'Kpow', 'Modular UI')
out = open(sys.argv[1], 'w', encoding='utf-8')
for f in files:
    if any(s in f['rel'] for s in skip): continue
    p = f['local']
    try:
        info = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=sample_rate,channels', '-of', 'csv=p=0', p], stdout=subprocess.PIPE).stdout.decode().strip().split('\n')[0]
        x = au.load(p)
    except Exception as e:
        out.write('ERR %s %s\n' % (f['rel'], e)); continue
    dur = len(x) / au.SR
    out.write('\n## %s | %.1fs | %s | %s\n' % (f['rel'], dur, info, au.describe(x)))
    ev = au.events(x, thresh_db=-32, min_gap=0.35)
    out.write('   events %d\n' % len(ev))
    if dur > 40 and len(ev) < 4:
        n = int(5 * au.SR)
        for i in range(0, len(x) - n + 1, n):
            s = x[i:i + n]
            out.write('   %6.0f rms %6.1f var %4.1f cen %5.0f\n' % (i / au.SR, au.rms_db(s), float(au.db(au.frames_rms(s) + 1e-10).std()), au.spectrum_stats(s)['centroid']))
    else:
        for a, b in ev[:14]:
            s = x[int(a * au.SR):int(b * au.SR)]
            out.write('   %7.2f-%7.2f (%5.2fs) %s\n' % (a, b, b - a, au.describe(s)))
out.close()
