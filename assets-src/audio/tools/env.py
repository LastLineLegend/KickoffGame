import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import au, numpy as np
step = float(sys.argv[1])
for p in sys.argv[2:]:
    x = au.load(p); n = int(step * au.SR)
    v = [au.rms_db(x[i:i + n]) for i in range(0, len(x) - n + 1, n)]
    print(os.path.basename(p)[:70], '| %.1fs | step %.2g |' % (len(x) / au.SR, step), ' '.join('%.0f' % a for a in v))
