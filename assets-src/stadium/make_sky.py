# Rolls the Poly Haven sky so its sun sits at the game's sun azimuth, then writes
#   game/public/stadium/sky.jpg      4096x2048, display-ready sRGB (for scene.background)
#   game/public/stadium/sky_1k.hdr   1024x512 Radiance HDR (for environment lighting)
# Run: blender -b --factory-startup --python make_sky.py
import bpy, os, math, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC4 = os.path.join(HERE, 'sky_dl', 'kloofendal_48d_partly_cloudy_puresky_4k.hdr')
SRC1 = os.path.join(HERE, 'sky_dl', 'kloofendal_48d_partly_cloudy_puresky_1k.hdr')
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'game', 'public', 'stadium'))
os.makedirs(OUT, exist_ok=True)

# The game's sun, three.js axes (from scene.ts: sun.position (-60, 110, -40)).
GAME_SUN = np.array([-60.0, 110.0, -40.0])
GAME_SUN /= np.linalg.norm(GAME_SUN)


def load(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)  # row 0 = bottom
    bpy.data.images.remove(img)
    return a


def sun_uv(a):
    lum = a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722
    h, w = lum.shape
    thr = lum.max() * 0.25
    ys, xs = np.nonzero(lum >= thr)
    wts = lum[ys, xs]
    # circular mean in x
    ang = xs / w * 2 * math.pi
    cx = math.atan2((np.sin(ang) * wts).sum(), (np.cos(ang) * wts).sum()) / (2 * math.pi) % 1.0
    cy = (ys * wts).sum() / wts.sum()
    return cx + 0.5 / w, (cy + 0.5) / h, float(lum.max())


def save_hdr(a, path):
    h, w, _ = a.shape
    img = bpy.data.images.new('out_hdr', w, h, alpha=False, float_buffer=True)
    img.colorspace_settings.name = 'Linear Rec.709'
    img.pixels.foreach_set(a.reshape(-1).astype(np.float32))
    img.filepath_raw = path
    img.file_format = 'HDR'
    img.save()
    bpy.data.images.remove(img)


def tonemap(lin, exposure):
    # A gentle filmic shoulder that keeps the blue of the sky: per-channel x/(x+k) blended with luminance mapping.
    x = np.maximum(lin * exposure, 0.0)
    lum = (x[..., 0] * 0.2126 + x[..., 1] * 0.7152 + x[..., 2] * 0.0722)[..., None]
    def curve(v):
        a_, b_, c_, d_, e_ = 2.51, 0.03, 2.43, 0.59, 0.14  # the usual fitted filmic curve
        return np.clip((v * (a_ * v + b_)) / (v * (c_ * v + d_) + e_), 0, 1)
    per = curve(x)
    lm = curve(lum)
    byl = x * (lm / np.maximum(lum, 1e-6))
    out = np.clip(per * 0.55 + np.clip(byl, 0, 1) * 0.45, 0, 1)
    srgb = np.where(out <= 0.0031308, out * 12.92, 1.055 * np.power(out, 1 / 2.4) - 0.055)
    return srgb


def save_jpg(srgb, path, quality=96):
    h, w, _ = srgb.shape
    # a little dither before going to 8 bits, so the smooth blue does not band
    rs = np.random.default_rng(3)
    srgb = np.clip(srgb + (rs.random(srgb.shape, dtype=np.float32) - rs.random(srgb.shape, dtype=np.float32)) * (0.6 / 255.0), 0, 1)
    img = bpy.data.images.new('out_jpg', w, h, alpha=False, float_buffer=False)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = srgb
    img.pixels.foreach_set(rgba.reshape(-1))
    sc = bpy.context.scene
    sc.view_settings.view_transform = 'Standard'
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.quality = quality
    img.save_render(path, scene=sc)
    bpy.data.images.remove(img)


a4 = load(SRC4)
a1 = load(SRC1)
u, v, peak = sun_uv(a4)
elev = (v - 0.5) * math.pi
# three.js equirect lookup: u = atan2(dir.z, dir.x) / 2pi + 0.5
want_u = (math.atan2(GAME_SUN[2], GAME_SUN[0]) / (2 * math.pi) + 0.5) % 1.0
shift = (want_u - u) % 1.0
print('SUN src u,v', u, v, 'elev deg', math.degrees(elev), 'peak', peak, 'want_u', want_u, 'shift', shift)

a4r = np.roll(a4, int(round(shift * a4.shape[1])), axis=1)
a1r = np.roll(a1, int(round(shift * a1.shape[1])), axis=1)
u2, v2, _ = sun_uv(a4r)
az = (u2 - 0.5) * 2 * math.pi
el = (v2 - 0.5) * math.pi
sun_three = [math.cos(el) * math.cos(az), math.sin(el), math.cos(el) * math.sin(az)]
print('SUN after roll, three axes', sun_three, 'elev', math.degrees(el))

# The game has its own sun lamp, so the environment copy keeps the sky and clouds but caps the sun disc:
# an uncapped disc (about 60,000) double-lights shiny things and sparkles in three.js' prefiltered reflections.
SUN_CAP = 32.0
a1c = a1r.copy()
lum1c = a1c[..., 0] * 0.2126 + a1c[..., 1] * 0.7152 + a1c[..., 2] * 0.0722
k = np.minimum(1.0, SUN_CAP / np.maximum(lum1c, 1e-6))
a1c[..., :3] *= k[..., None]
save_hdr(a1c, os.path.join(OUT, 'sky_1k.hdr'))
os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
save_hdr(a1r, os.path.join(HERE, 'out', 'sky_1k_uncapped.hdr'))
srgb = tonemap(a4r[..., :3], exposure=float(os.environ.get('SKY_EXPOSURE', '0.9')))
save_jpg(srgb, os.path.join(OUT, 'sky.jpg'))
# small look-at copy
small = srgb[::4, ::4]
save_jpg(small, os.path.join(HERE, 'previews', 'sky_small.jpg'), 85)

# stats for the notes
lum1 = a1r[..., 0] * 0.2126 + a1r[..., 1] * 0.7152 + a1r[..., 2] * 0.0722
info = {
    'asset': 'kloofendal_48d_partly_cloudy_puresky',
    'roll_fraction': shift,
    'sun_dir_three': sun_three,
    'sun_elevation_deg': math.degrees(el),
    'game_sun_three': GAME_SUN.tolist(),
    'hdr_1k_peak_luminance_uncapped': float(lum1.max()),
    'hdr_1k_sun_cap': SUN_CAP,
    'hdr_1k_mean_luminance': float(lum1.mean()),
    'upper_hemisphere_mean_rgb': a1r[256:, :, :3].mean(axis=(0, 1)).tolist(),
}
with open(os.path.join(HERE, 'sky_info.json'), 'w', encoding='utf-8', newline='') as f:
    json.dump(info, f, indent=1)
print(info)
