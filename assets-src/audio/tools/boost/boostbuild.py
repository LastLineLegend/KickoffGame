# Boost built in layers, to the structure measured in the reference (study.py), from our own recordings and synthesis.
# Ignition: pitched low thump (~125 -> 85 Hz) | broadband ignition burst at 60 ms | full roar with hiss and a churning
#           sub, the top falling away first, the lows holding to ~1.2 s.
# Loop:     churning low rumble + steady hiss ~15 dB under it, little in the mids.
# Release:  a click, a 65 Hz whump decaying ~0.5 s, a low rumble fading over ~1.8 s.
import sys
from cand import *
from scipy.signal import butter, sosfilt
P = 'work/snd/out/'
JET = '2019/Pole Position - RC Jet/RC_Jet_Viggen_AJ36_t1_Ext_Start_Ignition_Idle_Blast_Static_on_Ground_Off_Bursts_Right_DPA4062.wav'
BURN = '2017/Digital Rain Lab - Driving Forces/Gas Burner Stereo 4.wav'
SPURT = '2017/Fascinated Sound - Scene Shop Tool Box/Compressed Air 06 Hiss and Spurt.wav'
ROCKET = '2018/SoundMorph - STEAMPUNK WEAPONS/Steampunk Weapons - Rocket Launcher - Shot - 04.wav'
rng = np.random.default_rng(7)
t_ = lambda n: np.arange(n) / SR
def norm(y): return y / (np.max(np.abs(y)) + 1e-9)
def bp(y, lo, hi, order=2): return sosfilt(butter(order, [lo, hi], 'bandpass', fs=SR, output='sos'), y)
def lp(y, f, order=2): return sosfilt(butter(order, f, 'lp', fs=SR, output='sos'), y)
def hp(y, f, order=2): return sosfilt(butter(order, f, 'hp', fs=SR, output='sos'), y)
def churn(n, rate=11, depth=0.7, seed=1):
    # a slow random amplitude wobble (the measured sub swings by ~10 dB from one 60 ms step to the next)
    r = np.random.default_rng(seed).standard_normal(int(n / SR * rate) + 3)
    env = np.interp(np.arange(n) / SR * rate, np.arange(len(r)), r)
    return 1 + depth * np.tanh(env)
def sat(y, drive=2.0): return np.tanh(y * drive) / np.tanh(drive)

def roar_src(dur, which='jet', start=45.0):
    f = JET if which == 'jet' else BURN
    x = src(f)[int(start * SR):int((start + dur) * SR)]
    return norm(x)

def ignition(p):
    n = int(1.5 * SR); t = t_(n); y = np.zeros(n)
    # 1. pitched low thump, ~125 -> 85 Hz, 2nd harmonic, gone by ~0.35 s
    f = 85 + 40 * np.exp(-t / 0.05)
    ph = 2 * np.pi * np.cumsum(f) / SR
    th = (np.sin(ph) + 0.35 * np.sin(2 * ph)) * np.exp(-t / p['thump_tau'])
    th[:int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    y += th * p['thump']
    # 2. ignition burst at 60 ms: broadband, fast decay (the rocket shot's onset, our recording, and air from the spurt)
    a = int(0.06 * SR)
    ig = norm(hp(src(ROCKET)[int(0.02 * SR):int(0.02 * SR) + int(0.5 * SR)], 300))
    ig = ig * np.exp(-t_(len(ig)) / 0.12)
    y[a:a + len(ig)] += ig * p['burst']
    # 3. the roar: our jet blast, full from ~0.1 s; the top falls away first (a sweeping low-pass), lows hold to ~1.2 s
    r = roar_src(1.5, p['roar_src'], p['roar_start'])
    k = np.clip((t - 0.4) / 1.0, 0, 1)                  # 0 -> 1 from 0.4 s to 1.4 s
    top = hp(r, 1500) * (1 - k) ** 2.2
    mid = bp(r, 300, 1500) * (1 - k) ** 1.4
    low = lp(r, 300) * (1 - k ** 1.6)
    swell = np.clip((t - 0.04) / 0.08, 0, 1)
    roar = (top * p['roar_top'] + mid * p['roar_mid'] + low * p['roar_low']) * swell
    y += roar
    # 4. churning sub under it all
    sub = lp(rng.standard_normal(n), 90, 4) * churn(n, 12, 0.8, 3) * np.clip(1 - (t - 0.3) / 1.1, 0, 1)
    y += norm(sub) * p['sub']
    y[int(1.5 * SR):] *= 0
    fo = int(0.12 * SR); y[int(1.38 * SR):int(1.5 * SR)] *= np.linspace(1, 0, fo)
    return sat(norm(y) * 0.9, p['drive'])

def loop_(p, dur=3.0):
    n = int(dur * SR)
    r = roar_src(dur, p['roar_src'], p['roar_start'] + 2.0)
    rumble = lp(r, 260) * churn(n, 11, 0.6, 5)
    sub = lp(rng.standard_normal(n), 90, 4) * churn(n, 13, 0.8, 9)
    hiss = hp(r, 1200) * 10 ** (p['loop_hiss'] / 20)
    mids = bp(r, 300, 1200) * 10 ** (p['loop_mid'] / 20)
    y = norm(rumble) + 0.7 * norm(sub) + norm(hiss) * 10 ** (p['loop_hiss'] / 20) * 3 + norm(mids) * 10 ** (p['loop_mid'] / 20) * 3
    return sat(norm(y) * 0.9, p['drive'])

def release(p):
    n = int(2.0 * SR); t = t_(n); y = np.zeros(n)
    click = hp(rng.standard_normal(int(0.05 * SR)), 300) * np.exp(-t_(int(0.05 * SR)) / 0.015)
    y[:len(click)] += click * p['rel_click']
    f = 65 + 12 * np.exp(-t / 0.08)
    wh = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.42) * np.clip(t / 0.05, 0, 1)
    y += wh
    r = roar_src(2.0, p['roar_src'], p['roar_start'] + 6)
    rum = (lp(r, 300) + 0.5 * bp(r, 300, 1400)) * churn(n, 8, 0.5, 11) * np.exp(-t / 0.65) * np.clip(t / 0.15, 0, 1)
    y += norm(rum) * p['rel_rumble']
    return sat(norm(y) * 0.9, 1.4)

P0 = dict(thump=0.45, thump_tau=0.1, burst=0.7, roar_src='jet', roar_start=45.0, roar_top=1.2, roar_mid=2.4, roar_low=2.2, sub=1.0, drive=2.2,
          loop_hiss=-26, loop_mid=-19, rel_click=0.0, rel_rumble=1.0)
