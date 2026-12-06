import array
import json
import math
import random
from turtle import color
import wave
from pathlib import Path

from panda3d.core import AntialiasAttrib, Filename, loadPrcFileData

loadPrcFileData('', 'framebuffer-multisample 1\nmultisamples 4\nsync-video 1\n')

from ursina import *                      # noqa: E402,F401,F403
from ursina.color import Color            # noqa: E402

try:
    from ursina.shaders import basic_lighting_shader as LIT_SHADER
except Exception:                         # very old ursina: falls back to flat colours
    LIT_SHADER = None

APP_DIR = Path(__file__).resolve().parent
SFX_DIR = APP_DIR / '_sfx_v1'
SETTINGS_FILE = APP_DIR / 'neon_arena_settings.json'

GRAVITY, JUMP_SPEED, STEP_H = 24.0, 8.0, 0.55
EYE_STAND, EYE_CROUCH = 1.7, 1.15
MAX_PARTICLES = 160
XRAY_MODE = False

# ====================================================================== helpers
def H(s):
    s = s.lstrip('#')
    return Color(int(s[0:2], 16) / 255, int(s[2:4], 16) / 255, int(s[4:6], 16) / 255, 1)


def mix(a, b, t):
    return Color(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, 1)


def angle_diff(a, b):
    return (b - a + 180) % 360 - 180


def lit(**kw):
    return Entity(shader=LIT_SHADER, **kw)


def glow(**kw):
    return Entity(unlit=True, **kw)


WHITE, BLACK = H('#ffffff'), H('#000000')
ACCENT, PANEL = H('#00e5ff'), H('#16213a')

# ====================================================================== settings
SETTINGS = dict(sensitivity=40, fov=90, volume=0.7, difficulty=1, show_fps=True)
DIFFICULTY = [('Easy', 0.65, 0.8), ('Normal', 1.0, 1.0), ('Hard', 1.5, 1.35)]   # name, dmg dealt to player, zombie hp


def load_settings():
    try:
        SETTINGS.update(json.loads(SETTINGS_FILE.read_text()))
    except Exception:
        pass

    def sane(key, typ, lo, hi, default):
        try:
            SETTINGS[key] = clamp(typ(SETTINGS[key]), lo, hi)
        except Exception:
            SETTINGS[key] = default

    sane('sensitivity', int, 5, 120, 40)
    sane('fov', int, 70, 110, 90)
    sane('volume', float, 0.0, 1.0, 0.7)
    sane('difficulty', int, 0, len(DIFFICULTY) - 1, 1)
    SETTINGS['show_fps'] = bool(SETTINGS.get('show_fps', False))


def save_settings():
    try:
        SETTINGS_FILE.write_text(json.dumps(SETTINGS))
    except Exception:
        pass


# ====================================================================== DATA: weapons
# parts: (position, scale, hex colour) in gun space (x right, y up, z forward)
WEAPONS = {
    'pistol': dict(
        name='M9 Pistol', damage=26, rate=0.24, mag=12, reserve=84, reload=1.0, spread=0.005, pellets=1,
        auto=False, kick=1.4, range=160, falloff=0, head=2.0, zoom=1.25, sound='pistol', muzzle=0.36,
        pos=(0.27, -0.27, 0.55),
        parts=[((0, 0, 0.16), (0.06, 0.07, 0.34), '#30343c'), ((0, -0.09, 0.03), (0.05, 0.12, 0.07), '#5a4332'),
               ((0, 0.045, 0.2), (0.02, 0.02, 0.05), '#aaaaaa')]),
    'smg': dict(
        name='Vector SMG', damage=13, rate=0.075, mag=30, reserve=180, reload=1.5, spread=0.012, pellets=1,
        auto=True, kick=0.7, range=120, falloff=0, head=1.8, zoom=1.2, sound='smg', muzzle=0.5,
        pos=(0.27, -0.27, 0.55),
        parts=[((0, 0, 0.22), (0.07, 0.09, 0.45), '#2a2e35'), ((0, -0.13, 0.15), (0.04, 0.15, 0.06), '#1d2025'),
               ((0, -0.1, 0.01), (0.05, 0.1, 0.06), '#3b3b3b'), ((0, 0.06, 0.2), (0.03, 0.03, 0.2), '#6b7280')]),
    'rifle': dict(
        name='AR-7 Rifle', damage=22, rate=0.11, mag=30, reserve=150, reload=1.8, spread=0.006, pellets=1,
        auto=True, kick=1.0, range=220, falloff=0, head=2.0, zoom=1.5, sound='rifle', muzzle=0.8,
        pos=(0.27, -0.28, 0.55),
        parts=[((0, 0, 0.25), (0.07, 0.09, 0.6), '#363d49'), ((0, -0.02, -0.12), (0.06, 0.12, 0.22), '#242830'),
               ((0, -0.13, 0.2), (0.05, 0.15, 0.08), '#1d2025'), ((0, 0.015, 0.65), (0.03, 0.03, 0.25), '#202328'),
               ((0, 0.075, 0.18), (0.03, 0.045, 0.1), '#d94f30')]),
    'shotgun': dict(
        name='Breaker Shotgun', damage=9, rate=0.85, mag=6, reserve=36, reload=2.2, spread=0.055, pellets=9,
        auto=False, kick=4.0, range=120, falloff=35, head=1.5, zoom=1.15, sound='shotgun', muzzle=0.75,
        pos=(0.28, -0.28, 0.55),
        parts=[((0, 0.02, 0.35), (0.07, 0.06, 0.8), '#2b2f36'), ((0, -0.04, 0.3), (0.09, 0.05, 0.24), '#6a4a2e'),
               ((0, -0.03, -0.1), (0.06, 0.1, 0.28), '#6a4a2e'), ((0, -0.02, 0.45), (0.06, 0.04, 0.6), '#444a55')]),
    'sniper': dict(
        name='Longshot Sniper', damage=95, rate=1.25, mag=5, reserve=30, reload=2.4, spread=0.03, pellets=1,
        auto=False, kick=5.0, range=320, falloff=0, head=2.6, zoom=4.0, sound='sniper', muzzle=1.0, scope=True,
        pos=(0.27, -0.28, 0.5),
        parts=[((0, 0, 0.32), (0.06, 0.08, 0.9), '#2a2f38'), ((0, 0.085, 0.25), (0.05, 0.05, 0.3), '#1b3a5c'),
               ((0, -0.02, -0.14), (0.06, 0.11, 0.25), '#3a3f4a'), ((0, 0.015, 0.9), (0.025, 0.025, 0.3), '#202328')]),
    'revolver': dict(
        name='Magnum Revolver', damage=52, rate=0.5, mag=6, reserve=42, reload=1.7, spread=0.008, pellets=1,
        auto=False, kick=2.8, range=200, falloff=0, head=2.3, zoom=1.35, sound='revolver', muzzle=0.45,
        pos=(0.27, -0.27, 0.55),
        parts=[((0, 0, 0.22), (0.06, 0.08, 0.44), '#3a3f4a'), ((0, -0.09, 0.04), (0.05, 0.13, 0.08), '#6a4a2e'),
               ((0, 0.075, 0.18), (0.025, 0.025, 0.24), '#8b939e'), ((0, 0, 0.0), (0.075, 0.06, 0.06), '#8b939e'),
               ((0, -0.005, 0.37), (0.028, 0.028, 0.2), '#202328')]),
}

# ====================================================================== DATA: enemies
# attack: 'melee' | 'projectile' | 'hitscan'   arms: 'forward' | 'swing' | 'aim'
ENEMY_TYPES = {
    'grunt': dict(name='Grunt', hp=60, speed=3.1, damage=10, attack='melee', range=1.5, cooldown=0.9, scale=1.0,
                  radius=0.42, color='#5f8f3a', skin='#8fb36a', eye='#ff3030', score=10, arms='forward', stagger=0.22),
    'runner': dict(name='Runner', hp=34, speed=5.8, damage=6, attack='melee', range=1.4, cooldown=0.5, scale=0.85,
                   radius=0.38, color='#c46a1e', skin='#e0a060', eye='#ffe030', score=15, arms='swing', stagger=0.3),
    'brute': dict(name='Brute', hp=260, speed=2.2, damage=28, attack='melee', range=2.1, cooldown=1.4, scale=1.45,
                  radius=0.42, color='#7a3f9c', skin='#b68ad0', eye='#ff40ff', score=40, arms='swing', stagger=0.06),
    'spitter': dict(name='Spitter', hp=48, speed=2.7, damage=12, attack='projectile', range=22, cooldown=2.0,
                    scale=0.95, radius=0.4, pref=11, color='#1f8f8a', skin='#6fd0c8', eye='#a0ff40', score=25,
                    arms='aim', stagger=0.25, proj_speed=12),
    'soldier': dict(name='Soldier', hp=100, speed=4.2, damage=7, attack='hitscan', range=45, cooldown=0.3,
                    scale=1.0, radius=0.4, pref=12, color='#3b82ff', skin='#d9b08c', eye='#ffffff', score=0,
                    arms='aim', stagger=0.1),
}

BOT_NAMES = ['Echo', 'Hawk', 'Lynx', 'Viper', 'Rook', 'Kilo', 'Zed', 'Nova', 'Vex', 'Jinx', 'Pike']


# ====================================================================== DATA: maps
def map_arena(w):
    w.perimeter()
    w.box(0, 0, 14, 14, 0.5, w.floor2)
    w.box(0, 0, 9, 9, 1.0, w.floor2)
    w.box(0, 0, 3, 3, 2.2, w.wall)
    w.glow(0, 2.25, 0, 3.1, 0.1, 3.1)
    for sx in (-1, 1):
        for sz in (-1, 1):
            w.box(sx * 15, sz * 15, 4, 4, 2.4, w.wall)
            w.glow(sx * 15, 2.45, sz * 15, 4.1, 0.1, 4.1)
            w.box(sx * 21, sz * 6, 1.6, 8, 3.2, w.wall)
            w.box(sx * 7, sz * 20, 8, 1.6, 2.6, w.wall)
            w.box(sx * 11, sz * 9, 1.8, 1.8, 1.0, w.crate)
            w.box(sx * 26, sz * 12, 2, 2, 2.0, w.crate)
    w.spawns = [(25, 25), (-25, 25), (25, -25), (-25, -25), (0, 26), (0, -26), (26, 0), (-26, 0)]


def map_warehouse(w):
    w.perimeter()
    for x in (-16, -8, 8, 16):
        for z in (-24, -12, 0, 12, 24):
            w.box(x, z, 1.4, 8, 3.0, w.wall)
            w.glow(x, 3.05, z, 1.5, 0.08, 8.1)
    for (x, z, s, h) in ((0, -18, 3, 1.6), (-3, -5, 2, 1.0), (3, 6, 2, 1.0), (0, 18, 3, 1.6),
                         (-4, 26, 2, 1.0), (4, -27, 2, 1.0), (0, 0, 2.4, 2.2)):
        w.box(x, z, s, s, h, w.crate)
    for z in (-6, 6):
        w.box(-19.5, z, 3, 3, 1.4, w.crate)
        w.box(19.5, -z, 3, 3, 1.4, w.crate)
    w.spawns = [(19, 30), (-19, 30), (19, -30), (-19, -30), (19, 0), (-19, 0), (0, 31), (0, -31)]


def map_courtyard(w):
    w.perimeter()
    w.box(0, 0, 10, 10, 1.0, w.floor2)
    w.box(0, 0, 4, 4, 2.4, w.wall)
    w.glow(0, 2.45, 0, 4.1, 0.1, 4.1)
    for i in range(8):
        a = math.radians(i * 45)
        x, z = round(math.cos(a) * 15, 1), round(math.sin(a) * 15, 1)
        w.box(x, z, 2, 2, 5.5, w.wall)
        w.glow(x, 5.55, z, 2.1, 0.12, 2.1)
    for s in (-1, 1):
        w.box(s * 9, 0, 1, 8, 1.3, w.crate)
        w.box(0, s * 9, 8, 1, 1.3, w.crate)
        for t in (-1, 1):
            w.box(s * 23, t * 23, 8, 8, 4.2, w.wall)
            w.box(s * 12, t * 5.5, 1.8, 1.8, 1.0, w.crate)
    w.spawns = [(28, 0), (-28, 0), (0, 28), (0, -28), (28, 28), (-28, 28), (28, -28), (-28, -28)]


MAPS = {
    'arena': dict(name='Neon Plaza', desc='Open plaza, raised centre, mid-range fights.', builder=map_arena,
                  half=(30, 30), sky='#0a1022', fog=(38, 110), floor='#17203a', wall='#2a3560', crate='#4a5c98',
                  accent='#00e5ff', sun='#bcd0ff', amb=0.42),
    'warehouse': dict(name='Cold Storage', desc='Long aisles and shelves. Close quarters.', builder=map_warehouse,
                      half=(22, 34), sky='#120d1c', fog=(30, 95), floor='#231c33', wall='#3a3354', crate='#7a5a3a',
                      accent='#ff2d95', sun='#ffd6c0', amb=0.40),
    'courtyard': dict(name='Sunken Courtyard', desc='Pillars, cover walls, corner houses.', builder=map_courtyard,
                      half=(32, 32), sky='#10201a', fog=(40, 120), floor='#1d3328', wall='#3b5446', crate='#6b7a4a',
                      accent='#7dff6a', sun='#e8ffd0', amb=0.44),
}

# ====================================================================== sound synthesis
TAU = math.tau


def _n():
    return random.random() * 2 - 1


def _shot(dur, base, decay, nz=0.8):
    return dur, lambda t, p: (_n() * nz * math.exp(-t * decay) +
                              math.sin(TAU * base * (1 - 0.5 * p) * t) * 0.8 * math.exp(-t * decay * 0.6)) * 0.9


SYNTH = {
    'pistol': _shot(0.20, 170, 26), 'smg': _shot(0.14, 210, 34), 'rifle': _shot(0.22, 130, 24),
    'shotgun': _shot(0.42, 85, 12, 1.1), 'sniper': _shot(0.75, 60, 8, 1.0), 'enemy_shot': _shot(0.16, 260, 30, 0.6),
    'revolver': _shot(0.34, 95, 18, 1.0),
    'reload1': (0.07, lambda t, p: (math.sin(TAU * 1100 * t) * 0.6 + _n() * 0.4) * math.exp(-t * 70)),
    'reload2': (0.10, lambda t, p: (math.sin(TAU * 420 * t) * 0.7 + _n() * 0.5) * math.exp(-t * 45)),
    'empty': (0.05, lambda t, p: math.sin(TAU * 1500 * t) * 0.5 * math.exp(-t * 90)),
    'swap': (0.06, lambda t, p: (math.sin(TAU * 600 * t) * 0.5 + _n() * 0.3) * math.exp(-t * 60)),
    'hit': (0.06, lambda t, p: math.sin(TAU * 1500 * t) * math.exp(-t * 60) * 0.7),
    'headshot': (0.10, lambda t, p: (math.sin(TAU * 2200 * t) + 0.5 * math.sin(TAU * 3300 * t)) * math.exp(-t * 45) * 0.6),
    'kill': (0.18, lambda t, p: math.sin(TAU * (800 + 900 * p) * t) * (1 - p) * 0.7),
    'hurt': (0.25, lambda t, p: (math.sin(TAU * 70 * t) + _n() * 0.4) * math.exp(-t * 14)),
    'thud': (0.10, lambda t, p: (math.sin(TAU * 150 * t) + _n() * 0.3 * math.exp(-t * 20)) * math.exp(-t * 40)),
    'die': (0.45, lambda t, p: math.sin(TAU * (260 - 200 * p) * t) * (1 - p) * 0.8 + _n() * 0.3 * (1 - p) ** 3),
    'pickup': (0.22, lambda t, p: math.sin(TAU * (500 + 700 * p) * t) * (1 - p) * 0.7),
    'spit': (0.30, lambda t, p: (_n() * 0.4 + math.sin(TAU * (300 + 500 * p) * t) * 0.4) * math.sin(math.pi * p)),
    'growl': (0.50, lambda t, p: (math.sin(TAU * (80 + 30 * math.sin(TAU * 6 * t)) * t) * 0.6 + _n() * 0.25) * math.sin(math.pi * p)),
    'wave': (1.00, lambda t, p: (math.sin(TAU * 220 * t) + math.sin(TAU * 277 * t) + math.sin(TAU * 330 * t)) * 0.25 * math.sin(math.pi * p) ** 0.5),
    'click': (0.04, lambda t, p: math.sin(TAU * 900 * t) * math.exp(-t * 90) * 0.6),
    'step': (0.07, lambda t, p: (_n() * 0.5 * math.exp(-t * 55) + math.sin(TAU * 90 * t) * 0.5 * math.exp(-t * 40))),
    'land': (0.12, lambda t, p: (math.sin(TAU * 70 * t) + _n() * 0.4 * math.exp(-t * 30)) * math.exp(-t * 28)),
}


def write_wav(path, dur, fn, rate=22050):
    n = int(rate * dur)
    data = array.array('h')
    for i in range(n):
        v = max(-1.0, min(1.0, fn(i / rate, i / n)))
        data.append(int(v * 30000))
    with wave.open(str(path), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(data.tobytes())


class Sound:
    VOICES = 3

    def __init__(self):
        self.banks, self.idx = {}, {}
        try:
            SFX_DIR.mkdir(exist_ok=True)
            for name, (dur, fn) in SYNTH.items():
                path = SFX_DIR / f'{name}.wav'
                if not path.exists():
                    write_wav(path, dur, fn)
                fn_ = Filename.fromOsSpecific(str(path))
                self.banks[name] = [app.loader.loadSfx(fn_) for _ in range(self.VOICES)]
                self.idx[name] = 0
        except Exception as e:                    # audio is optional
            print('[audio disabled]', e)

    def play(self, name, vol=1.0, pitch=1.0):
        bank = self.banks.get(name)
        v = vol * SETTINGS['volume']
        if not bank or v <= 0.01:
            return
        i = self.idx[name] = (self.idx[name] + 1) % self.VOICES
        s = bank[i]
        s.setVolume(min(1.0, v))
        s.setPlayRate(pitch)
        s.play()


# ====================================================================== geometry / collision
def slab(o, d, lo, hi, maxd):
    """Ray vs AABB. Returns (t, axis, sign) or None."""
    tmin, tmax, axis, sgn = 0.0, maxd, -1, 0
    for i in (0, 1, 2):
        oi, di = o[i], d[i]
        if -1e-9 < di < 1e-9:
            if oi < lo[i] or oi > hi[i]:
                return None
        else:
            inv = 1.0 / di
            t1, t2 = (lo[i] - oi) * inv, (hi[i] - oi) * inv
            if t1 > t2:
                t1, t2 = t2, t1
            if t1 > tmin:
                tmin, axis, sgn = t1, i, (-1 if di > 0 else 1)
            if t2 < tmax:
                tmax = t2
            if tmin > tmax:
                return None
    return tmin, axis, sgn


class World:
    def __init__(self, map_id):
        self.id, self.spec = map_id, MAPS[map_id]
        self.hx, self.hz = self.spec['half']
        self.root = Entity()
        self.boxes, self.spawns = [], []
        sp = self.spec
        self.c = {k: H(sp[k]) for k in ('floor', 'wall', 'crate', 'accent')}
        self.wall, self.crate, self.accent = self.c['wall'], self.c['crate'], self.c['accent']
        self.floor2 = mix(self.c['floor'], WHITE, 0.2)
        window.color = H(sp['sky'])
        scene.fog_color = H(sp['sky'])
        scene.fog_density = sp['fog']
        SUN.color = H(sp['sun'])
        a = sp['amb']
        AMB.color = Color(a, a, a * 1.1, 1)
        lit(parent=self.root, model='plane', scale=(self.hx * 2 + 8, 1, self.hz * 2 + 8), texture='white_cube',
            texture_scale=(self.hx + 4, self.hz + 4), color=self.c['floor'])
        sp['builder'](self)

    # ---- building
    def box(self, x, z, w, d, h, col=None):
        col = mix(col or self.wall, WHITE, random.uniform(0, 0.08))
        lit(parent=self.root, model='cube', position=(x, h / 2, z), scale=(w, h, d), color=col, texture='white_cube')
        self.boxes.append((x - w / 2, x + w / 2, z - d / 2, z + d / 2, h))

    def glow(self, x, y, z, sx, sy, sz):
        glow(parent=self.root, model='cube', position=(x, y, z), scale=(sx, sy, sz), color=self.accent)

    def perimeter(self):
        hx, hz, t, h = self.hx, self.hz, 1.5, 7
        self.box(0, hz + t / 2, hx * 2 + 2 * t, t, h)
        self.box(0, -hz - t / 2, hx * 2 + 2 * t, t, h)
        self.box(hx + t / 2, 0, t, hz * 2, h)
        self.box(-hx - t / 2, 0, t, hz * 2, h)
        self.glow(0, 4.5, hz - 0.06, hx * 2, 0.2, 0.1)
        self.glow(0, 4.5, -hz + 0.06, hx * 2, 0.2, 0.1)
        self.glow(hx - 0.06, 4.5, 0, 0.1, 0.2, hz * 2)
        self.glow(-hx + 0.06, 4.5, 0, 0.1, 0.2, hz * 2)

    def destroy(self):
        destroy(self.root)

    # ---- queries (pure python floats: fast)
    def push(self, x, z, r, feet):
        for _ in range(2):
            for (x0, x1, z0, z1, top) in self.boxes:
                if top <= feet + STEP_H:
                    continue
                cx = x0 if x < x0 else (x1 if x > x1 else x)
                cz = z0 if z < z0 else (z1 if z > z1 else z)
                dx, dz = x - cx, z - cz
                d2 = dx * dx + dz * dz
                if d2 < r * r:
                    if d2 > 1e-9:
                        k = (r - math.sqrt(d2)) / math.sqrt(d2)
                        x += dx * k
                        z += dz * k
                    else:
                        pens = (x - x0, x1 - x, z - z0, z1 - z)
                        i = pens.index(min(pens))
                        if i == 0:
                            x = x0 - r
                        elif i == 1:
                            x = x1 + r
                        elif i == 2:
                            z = z0 - r
                        else:
                            z = z1 + r
        return x, z

    def ground(self, x, z, r, feet):
        g, m = 0.0, r * 0.6
        for (x0, x1, z0, z1, top) in self.boxes:
            if top > g and top <= feet + STEP_H and x0 - m < x < x1 + m and z0 - m < z < z1 + m:
                g = top
        return g

    def ray(self, o, d, maxd):
        best, nrm = maxd, None
        if d[1] < -1e-6:
            t = -o[1] / d[1]
            if 0 < t < best:
                best, nrm = t, (0, 1, 0)
        for (x0, x1, z0, z1, top) in self.boxes:
            r = slab(o, d, (x0, 0.0, z0), (x1, top, z1), best)
            if r is not None and r[1] >= 0 and r[0] < best:
                best = r[0]
                n = [0, 0, 0]
                n[r[1]] = r[2]
                nrm = tuple(n)
        return best, nrm

    def clear(self, ax, ay, az, bx, by, bz):
        dx, dy, dz = bx - ax, by - ay, bz - az
        L = math.sqrt(dx * dx + dy * dy + dz * dz)
        if L < 0.01:
            return True
        return self.ray((ax, ay, az), (dx / L, dy / L, dz / L), L)[0] >= L - 1e-3

    def solid(self, x, y, z):
        if y < 0:
            return True
        for (x0, x1, z0, z1, top) in self.boxes:
            if x0 <= x <= x1 and z0 <= z <= z1 and y <= top:
                return True
        return False

    def is_free(self, x, z, r):
        for (x0, x1, z0, z1, top) in self.boxes:
            if top > 0.5 and x0 - r < x < x1 + r and z0 - r < z < z1 + r:
                return False
        return True

    def random_point(self, avoid=None, min_dist=0.0):
        for _ in range(40):
            x = random.uniform(-self.hx + 2, self.hx - 2)
            z = random.uniform(-self.hz + 2, self.hz - 2)
            if not self.is_free(x, z, 0.9):
                continue
            if avoid and math.hypot(x - avoid[0], z - avoid[1]) < min_dist:
                continue
            return x, z
        return self.spawns[0] if self.spawns else (0.0, 0.0)


# ====================================================================== effects (pooled)
class FX:
    def __init__(self):
        self.parts, self.pool = [], []
        self.tracers, self.tpool = [], []
        self.decals = [glow(model='quad', color=Color(0, 0, 0, .75), scale=0.14, enabled=False) for _ in range(40)]
        self.decal_i = 0

    def reset(self):
        for p in self.parts:
            p[0].enabled = False
            self.pool.append(p[0])
        for t in self.tracers:
            t[0].enabled = False
            self.tpool.append(t[0])
        self.parts, self.tracers = [], []
        for d in self.decals:
            d.enabled = False

    def burst(self, pos, col, n=8, speed=4.0, size=0.07, life=0.5, grav=14.0, up=1.0):
        n = min(n, MAX_PARTICLES - len(self.parts))
        for _ in range(max(0, n)):
            e = self.pool.pop() if self.pool else glow(model='cube')
            e.enabled = True
            e.position = Vec3(*pos)
            e.color = col
            sz = size * random.uniform(0.6, 1.3)
            e.scale = sz
            v = Vec3(random.uniform(-1, 1), random.uniform(0.2, 1.2) * up, random.uniform(-1, 1)).normalized()
            v *= speed * random.uniform(0.4, 1.0)
            self.parts.append([e, v, life * random.uniform(0.6, 1.1), life, grav, sz])

    def tracer(self, a, b, col=None, width=0.025, life=0.07):
        a, b = Vec3(*a), Vec3(*b)
        L = (b - a).length()
        if L < 0.5:
            return
        e = self.tpool.pop() if self.tpool else glow(model='cube')
        e.enabled = True
        e.color = col or Color(1, .9, .5, 1)
        e.position = (a + b) / 2
        e.look_at(b)
        e.scale = (width, width, L)
        self.tracers.append([e, life])

    def impact(self, pos, nrm, col=None):
        self.burst(pos, col or Color(1, .8, .3, 1), n=6, speed=3.5, size=0.05, life=0.3)
        d = self.decals[self.decal_i]
        self.decal_i = (self.decal_i + 1) % len(self.decals)
        n = Vec3(*nrm)
        d.enabled = True
        d.position = Vec3(*pos) + n * 0.02
        d.look_at(Vec3(*pos) - n)

    def tick(self, dt):
        for p in self.parts[:]:
            e, v = p[0], p[1]
            p[2] -= dt
            if p[2] <= 0:
                e.enabled = False
                self.pool.append(e)
                self.parts.remove(p)
                continue
            v.y -= p[4] * dt
            e.position = e.position + v * dt
            e.scale = p[5] * (p[2] / p[3])
        for t in self.tracers[:]:
            t[1] -= dt
            if t[1] <= 0:
                t[0].enabled = False
                self.tpool.append(t[0])
                self.tracers.remove(t)


# ====================================================================== fighters
class Projectile:
    def __init__(self, owner, pos, vel, dmg, col):
        self.owner, self.vel, self.dmg, self.life, self.dead, self.col = owner, vel, dmg, 4.0, False, col
        self.e = glow(model='sphere', color=col, scale=0.35, position=pos)

    def tick(self, dt):
        self.life -= dt
        p = self.e.position + self.vel * dt
        self.e.position = p
        hit = self.life <= 0 or G.world.solid(p.x, p.y, p.z)
        if not hit:
            for f in G.fighters:
                if f.alive and G.hostile(self.owner, f) and abs(p.x - f.x) < f.radius + 0.2 and \
                        abs(p.z - f.z) < f.radius + 0.2 and f.y - 0.1 < p.y < f.y + f.height + 0.1:
                    f.take_damage(self.dmg, self.owner, (p.x, p.y, p.z), False)
                    hit = True
                    break
        if random.random() < 0.5:
            G.fx.burst((p.x, p.y, p.z), self.col, n=1, speed=0.5, size=0.09, life=0.3, grav=0)
        if hit:
            G.fx.burst((p.x, p.y, p.z), self.col, n=10, speed=4, size=0.1, life=0.4)
            self.dead = True
            destroy(self.e)


class Enemy:
    def __init__(self, kind, x, z, team, name=None, color=None, info=None):
        sp = ENEMY_TYPES[kind]
        self.spec, self.kind, self.team, self.info = sp, kind, team, info
        self.name = name or sp['name']
        s = self.scale = sp['scale']
        self.radius, self.height = sp['radius'] * s, 1.75 * s
        self.max_hp = sp['hp'] * (DIFFICULTY[SETTINGS['difficulty']][2] if team == 'undead' else 1.0)
        self.hp = self.max_hp
        self.alive, self.gone = True, False
        self.x, self.y, self.z = x, 0.0, z
        self.yaw = random.uniform(0, 360)
        self.kx = self.kz = 0.0
        self.stagger = self.flash = 0.0
        self.flashing = False
        self.target, self.retarget = None, random.random() * 0.3
        self.cool, self.attack_t, self.hit_pending = random.uniform(0.3, 1.0), 0.0, False
        self.stuck, self.avoid_t, self.avoid_dir = 0.0, 0.0, 1
        self.walk, self.amp = 0.0, 0.0
        self.strafe, self.strafe_t = random.choice((-1, 1)), random.uniform(1, 3)
        self.vis, self.vis_t, self.burst = True, 0.0, 0
        self.age, self.dead_t = 0.0, 0.0
        self.speed_mult = random.uniform(0.92, 1.08)
        self.arm_pose = 0.0
        self._build(color if color is not None else H(sp['color']))

        if getattr(G, 'xray_mode', False):
            self.set_xray(True)

    def _build(self, body):
        sp = self.spec
        self.parts = []
        dark = mix(body, BLACK, 0.55)
        skin = H(sp['skin'])
        self.root = Entity(position=(self.x, 0, self.z), scale=0.01)

        def part(parent, pos, scl, col):
            e = lit(parent=parent, model='cube', position=pos, scale=scl, color=col)
            self.parts.append((e, col))
            return e

        self.legs = []
        for sx in (-1, 1):
            piv = Entity(parent=self.root, position=(sx * 0.13, 0.72, 0))
            part(piv, (0, -0.36, 0), (0.22, 0.72, 0.24), dark)
            self.legs.append(piv)
        part(self.root, (0, 1.08, 0), (0.52, 0.66, 0.3), body)
        part(self.root, (0, 1.58, 0), (0.32, 0.32, 0.32), skin)
        for sx in (-1, 1):
            glow(parent=self.root, model='cube', position=(sx * 0.08, 1.6, 0.165), scale=0.06, color=H(sp['eye']))
        self.arms = []
        for sx in (-1, 1):
            piv = Entity(parent=self.root, position=(sx * 0.34, 1.36, 0))
            part(piv, (0, -0.28, 0), (0.14, 0.62, 0.16), mix(body, BLACK, 0.25))
            self.arms.append(piv)
        if sp['attack'] == 'hitscan':
            part(self.arms[1], (0, -0.55, 0.22), (0.08, 0.1, 0.5), H('#22252b'))
        self.bar = Entity(parent=self.root, y=2.05, billboard=True, enabled=False)
        Entity(parent=self.bar, model='quad', scale=(0.9, 0.1), color=Color(0, 0, 0, .7))
        ally = bool(G.player and self.team == G.player.team)
        self.bar_fg = Entity(parent=self.bar, model='quad', origin_x=-.5, x=-.45, z=-0.01, scale=(0.9, 0.08),
                             color=H('#4a9dff') if ally else H('#ff4040'))

    def set_xray(self, enabled):
        for e, original_color in self.parts:
            if enabled:
                e.setColorScale(1, 0.05, 0.05, 1)
                e.setDepthTest(False)
                e.setDepthWrite(False)
            else:
                e.clearColorScale()
                e.setDepthTest(True)
                e.setDepthWrite(True)

    # ---- movement helper with stuck-detection
    def go(self, ux, uz, speed, dt):
        if self.avoid_t > 0:
            self.avoid_t -= dt
            a = math.radians(70 * self.avoid_dir)
            c, s = math.cos(a), math.sin(a)
            ux, uz = ux * c - uz * s, ux * s + uz * c
        ox, oz = self.x, self.z
        nx, nz = G.world.push(ox + ux * speed * dt, oz + uz * speed * dt, self.radius, self.y)
        moved = math.hypot(nx - ox, nz - oz)
        if moved < speed * dt * 0.35:
            self.stuck += dt
            if self.stuck > 0.35:
                self.avoid_t, self.avoid_dir, self.stuck = 0.8, random.choice((-1, 1)), 0.0
        else:
            self.stuck = max(0.0, self.stuck - dt)
        self.x, self.z = nx, nz
        self.walk += moved
        return moved

    def take_damage(self, amount, attacker=None, point=None, head=False):
        if not self.alive:
            return
        sp = self.spec
        self.hp -= amount
        self.flash = 0.12
        self.stagger = max(self.stagger, sp['stagger'] * (1.5 if head else 1.0))
        if attacker is not None:
            dx, dz = self.x - attacker.x, self.z - attacker.z
            d = math.hypot(dx, dz) + 1e-6
            k = min(7.0, 2.0 + amount * 0.08) / max(0.8, self.scale ** 2)
            self.kx += dx / d * k
            self.kz += dz / d * k
            if attacker.alive and G.hostile(self, attacker):
                self.target = attacker
        pos = point or (self.x, self.y + self.height * 0.7, self.z)
        blood = mix(H(sp['color']), WHITE, 0.2) if self.team == 'undead' else Color(1, .75, .3, 1)
        n = 12 if head else max(4, min(9, int(amount * 0.25) + 3))
        G.fx.burst(pos, blood, n=n, speed=4, size=0.08, life=0.45)
        G.sfx('thud', (self.x, self.y, self.z), 0.8 if head or amount >= 20 else 0.55,
              random.uniform(0.9, 1.2))
        self.bar.enabled = True
        self.bar_fg.scale_x = 0.9 * max(0.0, self.hp) / self.max_hp
        if self.hp <= 0:
            self.die(attacker)

    def die(self, killer):
        self.alive = False
        self.bar.enabled = False
        self.dead_t = 0.0
        for e, c in self.parts:
            e.color = c
        G.fx.burst((self.x, self.y + self.height * 0.5, self.z), mix(H(self.spec['color']), WHITE, 0.15), n=16,
                   speed=5, size=0.11, life=0.7)
        G.sfx('die', (self.x, self.y, self.z), 0.9, random.uniform(0.85, 1.15) / self.scale ** 0.5)
        G.on_kill(self, killer)

    def fire(self, tgt, dist):
        sp = self.spec
        self.cool = sp['cooldown']
        o = (self.x, self.y + self.height * 0.75, self.z)
        aim = (tgt.x, tgt.y + tgt.height * 0.65, tgt.z)
        if sp['attack'] == 'projectile':
            d = Vec3(aim[0] - o[0], aim[1] - o[1], aim[2] - o[2]).normalized()
            G.projectiles.append(Projectile(self, Vec3(*o) + d * 0.6, d * sp['proj_speed'], sp['damage'], H('#9dff40')))
            G.sfx('spit', o, 0.8, random.uniform(0.9, 1.2))
            return
        # hitscan bot: bursts of 4, then a short breather
        self.burst += 1
        if self.burst >= 4:
            self.burst, self.cool = 0, random.uniform(0.7, 1.3)
        spread = 0.012 + dist * 0.0028
        if self.team != 'undead':             # PvP bots get more accurate on higher difficulty
            spread *= 1.35 - 0.2 * SETTINGS['difficulty']
        d = Vec3(aim[0] - o[0], aim[1] - o[1], aim[2] - o[2]).normalized()
        d = (d + Vec3(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)) * spread).normalized()
        t, victim, point, nrm = G.hitscan(self, o, (d.x, d.y, d.z), sp['range'])
        if victim:
            victim.take_damage(sp['damage'], self, point, False)
        elif nrm:
            G.fx.impact(point, nrm)
        G.fx.tracer((o[0] + d.x * .6, o[1] + d.y * .6, o[2] + d.z * .6), point, Color(1, .6, .3, 1))
        G.sfx('enemy_shot', o, 0.6, random.uniform(0.9, 1.15))

    def tick(self, dt):
        root, sp = self.root, self.spec
        if not self.alive:
            self.dead_t += dt
            k = min(1.0, self.dead_t / 0.45)
            root.rotation_x = -88 * k * (2 - k)
            if self.dead_t > 2.0:
                root.y = self.y - (self.dead_t - 2.0) * 0.8
            if self.dead_t > 3.0:
                destroy(root)
                self.gone = True
            return
        self.age += dt
        if self.age < 0.4:
            root.scale = self.scale * max(0.01, self.age / 0.4)
        elif self.age - dt < 0.4:
            root.scale = self.scale
        # hit flash
        if self.flash > 0:
            self.flash -= dt
            if not self.flashing:
                self.flashing = True
                for e, c in self.parts:
                    e.color = mix(c, WHITE, 0.8)
        elif self.flashing:
            self.flashing = False
            for e, c in self.parts:
                e.color = c
        # knockback
        if abs(self.kx) + abs(self.kz) > 0.05:
            self.x, self.z = G.world.push(self.x + self.kx * dt, self.z + self.kz * dt, self.radius, self.y)
            f = max(0.0, 1 - dt * 8)
            self.kx *= f
            self.kz *= f
        moved = 0.0
        if self.stagger > 0:
            self.stagger -= dt
        elif self.age >= 0.4:
            self.cool -= dt
            self.retarget -= dt
            if self.retarget <= 0 or (self.target is not None and not self.target.alive):
                self.target = G.pick_target(self)
                self.retarget = 0.5 + random.random() * 0.4
            tgt = self.target
            if tgt is not None and tgt.alive:
                dx, dz = tgt.x - self.x, tgt.z - self.z
                dist = math.hypot(dx, dz) + 1e-6
                ux, uz = dx / dist, dz / dist
                want = math.degrees(math.atan2(dx, dz))
                self.yaw += clamp(angle_diff(self.yaw, want), -420 * dt, 420 * dt)
                spd = sp['speed'] * self.speed_mult
                if sp['attack'] == 'melee':
                    reach = sp['range'] + tgt.radius
                    if self.attack_t <= 0 and dist > reach * 0.85:
                        moved = self.go(ux, uz, spd, dt)
                    if self.attack_t <= 0 and dist < reach and self.cool <= 0 and abs(tgt.y - self.y) < 1.5:
                        self.attack_t, self.cool, self.hit_pending = 0.4, sp['cooldown'], True
                    if self.attack_t > 0:
                        self.attack_t -= dt
                        if self.hit_pending and self.attack_t < 0.18:
                            self.hit_pending = False
                            if dist < reach + 0.5:
                                tgt.take_damage(sp['damage'], self, None, False)
                else:
                    self.vis_t -= dt
                    if self.vis_t <= 0:
                        self.vis_t = 0.25
                        self.vis = G.los(self, tgt)
                    pref = sp['pref']
                    if not self.vis or dist > pref + 4:
                        moved = self.go(ux, uz, spd, dt)
                    elif dist < pref - 4:
                        moved = self.go(-ux, -uz, spd * 0.8, dt)
                    else:
                        self.strafe_t -= dt
                        if self.strafe_t <= 0:
                            self.strafe, self.strafe_t = -self.strafe, random.uniform(1.2, 3)
                        moved = self.go(-uz * self.strafe, ux * self.strafe, spd * 0.7, dt)
                    if self.vis and dist < sp['range'] and self.cool <= 0:
                        self.fire(tgt, dist)
                        self.attack_t = 0.2
                    self.attack_t = max(0.0, self.attack_t - dt)
        # separation from other fighters
        for o in G.fighters:
            if o is not self and o.alive:
                dx, dz = self.x - o.x, self.z - o.z
                m = self.radius + o.radius
                d2 = dx * dx + dz * dz
                if d2 < m * m and d2 > 1e-6:
                    d = math.sqrt(d2)
                    k = (m - d) * 0.5 / d
                    self.x, self.z = G.world.push(self.x + dx * k, self.z + dz * k, self.radius, self.y)
        self.y = G.world.ground(self.x, self.z, self.radius, self.y)
        # animation
        self.amp += ((1.0 if moved > 0.001 else 0.0) - self.amp) * min(1.0, dt * 10)
        ph = self.walk * 2.4
        sw = math.sin(ph) * 38 * self.amp
        self.legs[0].rotation_x, self.legs[1].rotation_x = sw, -sw
        pose = sp['arms']
        if pose == 'forward':
            a = -78 + math.sin(self.age * 3) * 5 - (35 if self.attack_t > 0 else 0)
            self.arms[0].rotation_x = self.arms[1].rotation_x = a
        elif pose == 'aim':
            self.arms[0].rotation_x = -40 * min(1, self.attack_t * 5)
            self.arms[1].rotation_x = -85 if (self.vis and self.target is not None) else -20
        else:
            base = -85 if self.attack_t > 0 else 0
            self.arms[0].rotation_x = base - sw * 0.8
            self.arms[1].rotation_x = base + sw * 0.8
        root.position = Vec3(self.x, self.y + abs(math.sin(ph)) * 0.04 * self.amp, self.z)
        root.rotation_y = self.yaw


class Player:
    radius = 0.4

    def __init__(self, x, z, team):
        self.team, self.name = team, 'You'
        self.max_hp, self.hp, self.alive = 100.0, 100.0, True
        self.x, self.y, self.z = x, 0.0, z
        self.vx = self.vz = self.vy = 0.0
        self.grounded = True
        self.yaw, self.pitch = random.uniform(0, 360), 0.0
        self.height, self.eye = 1.8, EYE_STAND
        self.kick = self.shake = self.roll = 0.0
        self.jump_buf = self.coyote = 0.0
        self.invuln, self.since_hit, self.respawn_t, self.look_grace = 2.0, 99.0, 0.0, 2
        self.ent = Entity(position=(x, 0, z), rotation_y=self.yaw)
        self.head = Entity(parent=self.ent, y=EYE_STAND)
        camera.parent = self.head
        camera.position, camera.rotation = Vec3(0, 0, 0), Vec3(0, 0, 0)
        camera.clip_plane_near = 0.05
        self.ids = list(WEAPONS)
        self.ammo = {k: [v['mag'], v['reserve']] for k, v in WEAPONS.items()}
        self.cur = min(2, len(self.ids) - 1)
        self.cool = self.buf = self.reload_t = self.swap_t = 0.0
        self.reloading = self.clack = False
        self.gun = None
        self.gun_kick = self.ads = self.bob = self.sx = self.flash_t = self.land_dip = 0.0
        self.scoped = False
        self.build_gun()

    # ---- weapon handling
    @property
    def w(self):
        return WEAPONS[self.ids[self.cur]]

    def build_gun(self):
        if self.gun:
            destroy(self.gun)
        w = self.w
        self.gun = Entity(parent=camera, position=Vec3(*w['pos']))
        for pos, scl, col in w['parts']:
            lit(parent=self.gun, model='cube', position=pos, scale=scl, color=H(col))
        self.muzzle = Entity(parent=self.gun, position=(0, 0.01, w['muzzle']))
        self.flash = glow(parent=self.muzzle, model='quad', color=Color(1, .75, .25, 1), scale=0.25, enabled=False)
        self.flash2 = glow(parent=self.muzzle, model='quad', color=Color(1, 1, .8, 1), scale=0.12, enabled=False)

    def switch(self, idx):
        idx %= len(self.ids)
        if idx == self.cur or not self.alive:
            return
        self.cur, self.reloading, self.swap_t = idx, False, 0.35
        self.build_gun()
        G.sfx('swap')

    def start_reload(self):
        st, w = self.ammo[self.ids[self.cur]], self.w
        if self.reloading or st[0] >= w['mag'] or st[1] <= 0 or self.swap_t > 0:
            return
        self.reloading, self.reload_t, self.clack = True, w['reload'], False
        G.sfx('reload1')

    def shoot(self):
        w = self.w
        st = self.ammo[self.ids[self.cur]]
        if st[0] <= 0:
            self.cool, self.buf = 0.3, 0.0
            G.sfx('empty')
            self.start_reload()
            return
        st[0] -= 1
        self.cool, self.buf = w['rate'], 0.0
        o, f, r, u = camera.world_position, camera.forward, camera.right, camera.up
        org = (o.x, o.y, o.z)
        mv = min(1.0, math.hypot(self.vx, self.vz) / 6)
        sp = w['spread'] * (1 + mv * 1.5 + (0 if self.grounded else 1.5)) * (1 - 0.65 * self.ads)
        mz = self.muzzle.world_position
        tracer_from = org if self.scoped else (mz.x, mz.y, mz.z)
        hits, head_hit, killed = 0, False, False
        for i in range(w['pellets']):
            a, rr = random.uniform(0, TAU), math.sqrt(random.random()) * sp
            d = (f + r * (math.cos(a) * rr) + u * (math.sin(a) * rr)).normalized()
            t, victim, point, nrm = G.hitscan(self, org, (d.x, d.y, d.z), w['range'])
            if victim:
                dmg = w['damage'] * (max(0.35, 1 - t / w['falloff']) if w['falloff'] else 1.0)
                head = point[1] > victim.y + victim.height * 0.78
                if head:
                    dmg *= w['head']
                victim.take_damage(dmg, self, point, head)
                hits += 1
                head_hit = head_hit or head
                killed = killed or not victim.alive
            elif nrm:
                G.fx.impact(point, nrm)
            if i < 4:
                G.fx.tracer(tracer_from, point)
        if hits:                              # one marker/sound per trigger pull, not per pellet
            G.hud.hitmarker(head_hit, killed)
        # feedback
        G.sfx(w['sound'], vol=1.0, pitch=random.uniform(0.96, 1.05))
        self.kick += w['kick']
        self.yaw += random.uniform(-0.25, 0.25) * w['kick'] * 0.3
        self.gun_kick = 1.0
        self.shake = max(self.shake, 0.04 * w['kick'])
        self.flash_t = 0.05
        for fl, s in ((self.flash, random.uniform(0.2, 0.32)), (self.flash2, random.uniform(0.1, 0.16))):
            fl.enabled = True
            fl.scale = s
            fl.rotation_z = random.uniform(0, 90)
        if st[0] <= 0:
            self.start_reload()

    def give_ammo(self):
        for k, st in self.ammo.items():
            base = WEAPONS[k]['reserve']
            st[1] = min(base * 2, st[1] + math.ceil(base * 0.5))

    def needs_ammo(self):
        return any(st[1] < WEAPONS[k]['reserve'] * 2 for k, st in self.ammo.items())

    def take_damage(self, amount, attacker=None, point=None, head=False):
        if not self.alive or self.invuln > 0:
            return
        amount *= DIFFICULTY[SETTINGS['difficulty']][1]
        self.hp -= amount
        self.since_hit = 0.0
        G.hud.hurt(min(1.0, amount / 25), attacker)
        self.shake = max(self.shake, 0.25)
        G.sfx('hurt', vol=0.8)
        if self.hp <= 0:
            self.hp = 0
            self.alive = False
            self.respawn_t = 3.0
            self.reloading = False
            self.ads = 0.0
            self.scoped = False
            self.flash_t = 0.0
            self.flash.enabled = self.flash2.enabled = False
            self.gun.enabled = False
            G.hud.scope(False)
            G.on_kill(self, attacker)
            G.mode.player_died()

    def respawn(self, x, z):
        self.alive, self.hp, self.invuln = True, self.max_hp, 2.5
        self.x, self.z, self.y, self.vx, self.vz, self.vy = x, z, 0.0, 0.0, 0.0, 0.0
        self.head.rotation_z = 0
        self.ads, self.scoped = 0.0, False
        self.gun.enabled = True
        G.hud.scope(False)
        for k, st in self.ammo.items():
            st[0] = WEAPONS[k]['mag']
            st[1] = max(st[1], WEAPONS[k]['reserve'] // 2)
        G.hud.message('RESPAWNED', 1.0)

    # ---- per frame
    def tick(self, dt):
        if not self.alive:
            self.respawn_t -= dt
            self.head.y += (0.35 - self.head.y) * min(1, dt * 6)
            self.head.rotation_z += (55 - self.head.rotation_z) * min(1, dt * 3)
            return
        W, w = G.world, self.w
        self.invuln = max(0.0, self.invuln - dt)
        self.since_hit += dt
        if G.mode.regen and self.since_hit > 5 and self.hp < self.max_hp:
            self.hp = min(self.max_hp, self.hp + 12 * dt)
        # --- look
        zf = camera.fov / SETTINGS['fov']
        if self.look_grace > 0:
            self.look_grace -= 1
        else:
            s = SETTINGS['sensitivity'] * zf
            self.yaw += mouse.velocity[0] * s
            self.pitch = clamp(self.pitch - mouse.velocity[1] * s, -89, 89)
        # --- move
        crouch = bool(held_keys['left control'] or held_keys['control'])
        self.eye += ((EYE_CROUCH if crouch else EYE_STAND) - self.eye) * min(1, dt * 12)
        self.height = self.eye + 0.1
        fw = held_keys['w'] - held_keys['s']
        st = held_keys['d'] - held_keys['a']
        yr = math.radians(self.yaw)
        fx, fz, rx, rz = math.sin(yr), math.cos(yr), math.cos(yr), -math.sin(yr)
        wx, wz = fx * fw + rx * st, fz * fw + rz * st
        m = math.hypot(wx, wz)
        if m > 0:
            wx, wz = wx / m, wz / m
        sprint = bool((held_keys['left shift'] or held_keys['shift']) and fw > 0 and not crouch and self.ads < 0.3)
        speed = 8.0 if sprint else (2.6 if crouch else 5.2)
        speed *= 1 - 0.35 * self.ads
        if self.grounded or m > 0:
            k = min(1.0, (14 if self.grounded else 3) * dt)
            self.vx += (wx * speed - self.vx) * k
            self.vz += (wz * speed - self.vz) * k
        # jump with a small input buffer + coyote time (feels less rigid than frame-perfect jumps)
        self.coyote = 0.1 if self.grounded else max(0.0, self.coyote - dt)
        self.jump_buf = 0.12 if held_keys['space'] else max(0.0, self.jump_buf - dt)
        if self.jump_buf > 0 and self.coyote > 0 and not crouch:
            self.vy, self.grounded, self.jump_buf, self.coyote = JUMP_SPEED, False, 0.0, 0.0
        self.x, self.z = W.push(self.x + self.vx * dt, self.z + self.vz * dt, self.radius, self.y)
        # soft collision so the player cannot stand inside an enemy
        for e in G.enemies:
            if not e.alive or self.y > e.y + e.height - 0.15:
                continue
            dx, dz = self.x - e.x, self.z - e.z
            rad = self.radius + e.radius
            d2 = dx * dx + dz * dz
            if 1e-6 < d2 < rad * rad:
                k = (rad - math.sqrt(d2)) / math.sqrt(d2) * 0.5
                self.x += dx * k
                self.z += dz * k
        self.x, self.z = W.push(self.x, self.z, self.radius, self.y)
        self.vy -= GRAVITY * dt
        ny = self.y + self.vy * dt
        g = W.ground(self.x, self.z, self.radius, self.y)
        if ny <= g and self.vy <= 0:
            if not self.grounded and self.vy < -7:
                self.land_dip = min(0.25, -self.vy * 0.015)
                G.sfx('land', vol=0.6)
            ny, self.vy, self.grounded = g, 0.0, True
        else:
            self.grounded = False
        self.y = ny
        spd = math.hypot(self.vx, self.vz)
        mv = min(1.0, spd / 5.2) if self.grounded else 0.0
        prev = self.bob
        self.bob += spd * dt * (1.5 if sprint else 1.25) * (1 if self.grounded else 0)
        if self.grounded and spd > 1.5 and int(self.bob / math.pi) != int(prev / math.pi):
            G.sfx('step', vol=0.3 if not crouch else 0.1, pitch=random.uniform(0.9, 1.1))
        # --- weapon logic
        self.cool -= dt
        self.buf -= dt
        self.swap_t -= dt
        ads_t = 1.0 if (held_keys['right mouse'] and not sprint and not self.reloading and self.swap_t <= 0) else 0.0
        self.ads += (ads_t - self.ads) * min(1, dt * 12)
        if self.reloading:
            self.reload_t -= dt
            if self.reload_t <= w['reload'] * 0.3 and not self.clack:
                self.clack = True
                G.sfx('reload2')
            if self.reload_t <= 0:
                stt = self.ammo[self.ids[self.cur]]
                take = min(w['mag'] - stt[0], stt[1])
                stt[0] += take
                stt[1] -= take
                self.reloading = False
        want = (w['auto'] and held_keys['left mouse']) or self.buf > 0
        if want and self.cool <= 0 and self.swap_t <= 0 and not self.reloading and not (sprint and spd > 6):
            self.shoot()
        if self.flash_t > 0:
            self.flash_t -= dt
            if self.flash_t <= 0:
                self.flash.enabled = self.flash2.enabled = False
        # --- camera
        self.kick = max(0.0, self.kick - (self.kick * 9 + 2) * dt)
        self.shake = max(0.0, self.shake - dt * 1.2)
        self.land_dip = max(0.0, self.land_dip - dt * 1.2)
        self.roll += (-st * 1.8 - self.roll) * min(1, dt * 8)
        sh = self.shake
        self.head.position = Vec3(math.cos(self.bob) * 0.02 * mv + random.uniform(-sh, sh) * 0.1,
                                  self.eye + math.sin(self.bob * 2) * 0.03 * mv - self.land_dip +
                                  random.uniform(-sh, sh) * 0.1, 0)
        self.head.rotation_x = self.pitch - self.kick
        self.head.rotation_z = self.roll + random.uniform(-sh, sh) * 4
        self.ent.position = Vec3(self.x, self.y, self.z)
        self.ent.rotation_y = self.yaw
        zoom = 1 + (w['zoom'] - 1) * self.ads
        camera.fov += (SETTINGS['fov'] / zoom + (7 if sprint else 0) - camera.fov) * min(1, dt * 10)
        scoped = bool(w.get('scope') and self.ads > 0.7)
        if scoped != self.scoped:
            self.scoped = scoped
            self.gun.enabled = not scoped
            G.hud.scope(scoped)
        self.animate_gun(dt, w, mv, sprint)

    def animate_gun(self, dt, w, mv, sprint):
        a, k = self.ads, self.gun_kick
        self.gun_kick = max(0.0, k - dt * 9)
        self.sx += (clamp(-mouse.velocity[0] * 0.6, -0.04, 0.04) - self.sx) * min(1, dt * 8)
        bx, by, bz = w['pos']
        px = bx * (1 - a) + self.sx
        py = by * (1 - a) + (-0.2) * a + abs(math.sin(self.bob)) * -0.014 * mv
        pz = bz * (1 - a) + 0.5 * a - 0.07 * k
        rx, ry, rz = -6 * k, 0.0, 0.0
        px += math.cos(self.bob) * 0.012 * mv
        if self.swap_t > 0:
            py -= 0.35 * math.sin(min(1, self.swap_t / 0.35) * math.pi / 2)
        if self.reloading:
            p = 1 - self.reload_t / w['reload']
            dip = math.sin(p * math.pi)
            py -= 0.18 * dip
            rx += 35 * dip
            rz += 20 * dip
        if sprint:
            px -= 0.05
            py -= 0.05
            ry -= 18
        self.gun.position = Vec3(px, py, pz)
        self.gun.rotation = Vec3(rx, ry, rz)


class Pickup:
    COLORS = {'health': '#ff3b4a', 'ammo': '#ffc93b'}

    def __init__(self, kind, x, z):
        self.kind, self.x, self.z, self.life, self.t, self.dead = kind, x, z, 25.0, random.uniform(0, 6), False
        self.ground_y = G.world.ground(x, z, 0.2, 99.0)
        self.base_y = self.ground_y + 0.7
        col = H(self.COLORS[kind])
        self.root = Entity(position=(x, self.base_y, z))
        glow(parent=self.root, model='cube', color=col, scale=0.5)
        glow(parent=self.root, model='cube', color=WHITE, scale=(0.56, 0.12, 0.12) if kind == 'health' else (0.12, 0.56, 0.12))
        if kind == 'health':
            glow(parent=self.root, model='cube', color=WHITE, scale=(0.12, 0.12, 0.56))
        G.fx.burst((x, self.base_y, z), col, n=8, speed=3, size=0.08, life=0.5)

    def remove(self):
        self.dead = True
        destroy(self.root)

    def tick(self, dt):
        self.t += dt
        self.life -= dt
        self.root.rotation_y += 110 * dt
        self.root.y = self.base_y + math.sin(self.t * 3) * 0.12
        self.root.enabled = self.life > 4 or int(self.life * 6) % 2 == 0
        if self.life <= 0:
            return self.remove()
        p = G.player
        if p and p.alive and abs(p.x - self.x) < 1.3 and abs(p.z - self.z) < 1.3 and \
                abs(p.y - self.ground_y) < 1.8:
            if self.kind == 'health':
                if p.hp >= p.max_hp:
                    return
                p.hp = min(p.max_hp, p.hp + 35)
                G.hud.toast('+35 HEALTH')
            else:
                if not p.needs_ammo():
                    return
                p.give_ammo()
                G.hud.toast('AMMO REFILLED')
            G.sfx('pickup')
            G.fx.burst((self.x, self.base_y, self.z), H(self.COLORS[self.kind]), n=12, speed=4, size=0.08, life=0.5)
            self.remove()


# ====================================================================== game modes
class Mode:
    title, desc = 'Mode', ''
    respawn, regen, feed = True, True, True

    def start(self): pass
    def tick(self, dt): pass
    def on_kill(self, victim, killer): pass
    def hud_text(self): return ''
    def player_died(self): pass

    def scoreboard(self):
        rows = sorted(G.stats.items(), key=lambda kv: (-kv[1]['k'], kv[1]['d']))
        return 'SCOREBOARD\n' + '\n'.join(f"{n}    K {s['k']}   D {s['d']}" for n, s in rows)


class Survival(Mode):
    title, desc = 'Survival', 'Endless zombie waves. Scavenge pickups, stay alive.'
    respawn, regen, feed = False, False, False
    max_alive = 14

    def start(self):
        G.add_player('player')
        self.wave, self.left, self.break_t, self.spawn_t, self.score = 0, 0, 3.0, 0.0, 0
        self.chain, self.chain_t, self.best_chain = 0, 0.0, 0
        G.hud.message('GET READY', 2.0)

    def combo_mult(self):
        return 1 + min(3, max(0, self.chain - 1) // 3)

    def alive_count(self):
        return sum(1 for e in G.enemies if e.alive)

    def tick(self, dt):
        if self.chain_t > 0:
            self.chain_t -= dt
            if self.chain_t <= 0:
                self.chain = 0
        if self.break_t > 0:
            self.break_t -= dt
            if self.break_t <= 0:
                self.next_wave()
            return
        if self.left > 0:
            self.spawn_t -= dt
            if self.spawn_t <= 0 and self.alive_count() < self.max_alive:
                self.spawn_one()
                self.left -= 1
                self.spawn_t = max(0.3, 1.2 - self.wave * 0.06)
        elif self.alive_count() == 0:
            self.break_t = 6.0
            p = G.player
            if p.alive:
                p.hp = min(p.max_hp, p.hp + 30)
                p.give_ammo()
            G.hud.message(f'WAVE {self.wave} CLEARED', 2.5, H('#7dff6a'))
            G.hud.toast('+30 HEALTH   AMMO REFILLED')
            G.sfx('pickup')

    def next_wave(self):
        self.wave += 1
        self.left = 4 + 3 * self.wave
        G.hud.message(f'WAVE {self.wave}', 2.0, H('#ff5a36'))
        G.sfx('wave')

    def spawn_one(self):
        w = self.wave
        kinds = [('grunt', 10), ('runner', 3 + w if w >= 2 else 0), ('spitter', 2 * (w - 2) if w >= 3 else 0),
                 ('brute', (w - 3) * 1.2 if w >= 4 else 0)]
        kind = random.choices([k for k, _ in kinds], [max(0, wt) for _, wt in kinds])[0]
        if w % 5 == 0 and self.left == 1:
            kind = 'brute'
        G.spawn_enemy(kind, 'undead')

    def on_kill(self, victim, killer):
        if killer is G.player and victim is not G.player:
            if self.chain_t <= 0:
                self.chain = 0
            prev = self.combo_mult()
            self.chain += 1
            self.chain_t = 4.0
            self.best_chain = max(self.best_chain, self.chain)
            mult = self.combo_mult()
            self.score += victim.spec['score'] * max(1, self.wave) * mult
            if mult > prev and mult > 1:
                G.hud.toast(f'x{mult} COMBO')
            if random.random() < 0.22:
                G.spawn_pickup(random.choice(('health', 'ammo')), victim.x, victim.z)

    def hud_text(self):
        combo = f'   |   x{self.combo_mult()} COMBO' if self.chain >= 4 else ''
        if self.break_t > 0 and self.wave > 0:
            return f'NEXT WAVE IN {int(self.break_t) + 1}   |   SCORE {self.score}{combo}'
        return f'WAVE {self.wave}   |   ZOMBIES {self.left + self.alive_count()}   |   SCORE {self.score}{combo}'

    def player_died(self):
        k = G.stats['You']['k']
        G.end_game('YOU DIED', f'Reached wave {self.wave}\nKills: {k}     Score: {self.score}\n'
                               f'Best streak: {self.best_chain}')

    def scoreboard(self):
        return (f"SURVIVAL\nWave {self.wave}   Kills {G.stats['You']['k']}   Score {self.score}\n"
                f"Best streak: {self.best_chain}")


class TeamDeathmatch(Mode):
    title, desc = 'Team Deathmatch', 'You and 3 allies vs 4 enemies. First to 20 kills.'
    limit, time_limit = 20, 300.0

    def start(self):
        G.add_player('blue')
        self.score, self.t = {'blue': 0, 'red': 0}, self.time_limit
        names = random.sample(BOT_NAMES, 7)
        for i in range(3):
            G.spawn_bot(dict(kind='soldier', team='blue', name=names[i], color=H('#3b82ff')))
        for i in range(4):
            G.spawn_bot(dict(kind='soldier', team='red', name=names[3 + i], color=H('#ff4a3d')))
        G.hud.message('TEAM DEATHMATCH', 2.0)

    def tick(self, dt):
        self.t -= dt
        if self.t <= 0:
            self.finish()

    def on_kill(self, victim, killer):
        if killer and killer.team != victim.team:
            self.score[killer.team] += 1
            if self.score[killer.team] >= self.limit:
                self.finish()
        if victim is not G.player:
            G.later(3.5, lambda i=victim.info: G.spawn_bot(i))

    def finish(self):
        b, r = self.score['blue'], self.score['red']
        title = 'VICTORY' if b > r else ('DEFEAT' if r > b else 'DRAW')
        s = G.stats['You']
        G.end_game(title, f'Blue {b}  -  {r} Red\nYour K/D: {s["k"]} / {s["d"]}')

    def hud_text(self):
        return f"BLUE {self.score['blue']}   -   {self.score['red']} RED     |     {int(self.t // 60)}:{int(self.t % 60):02d}"


class FreeForAll(Mode):
    title, desc = 'Free-for-All', 'Everyone for themselves. First to 15 kills.'
    limit, time_limit = 15, 300.0
    cols = ['#ff4a3d', '#ffb02e', '#7dff6a', '#c05bff', '#ff5ac8']

    def start(self):
        G.add_player('You')
        self.t = self.time_limit
        for i, n in enumerate(random.sample(BOT_NAMES, 5)):
            G.spawn_bot(dict(kind='soldier', team=n, name=n, color=H(self.cols[i])))
        G.hud.message('FREE-FOR-ALL', 2.0)

    def tick(self, dt):
        self.t -= dt
        if self.t <= 0:
            self.finish()

    def on_kill(self, victim, killer):
        if killer and killer is not victim and G.stats[killer.name]['k'] >= self.limit:
            self.finish()
        if victim is not G.player:
            G.later(3.0, lambda i=victim.info: G.spawn_bot(i))

    def finish(self):
        rows = sorted(G.stats.items(), key=lambda kv: (-kv[1]['k'], kv[1]['d']))
        win = rows[0][0]
        G.end_game('VICTORY' if win == 'You' else 'DEFEAT', 'Winner: ' + win + '\n' +
                   '\n'.join(f"{n}: {s['k']} kills" for n, s in rows[:4]))

    def hud_text(self):
        rows = sorted(G.stats.items(), key=lambda kv: -kv[1]['k'])
        return f"LEADER {rows[0][0]} {rows[0][1]['k']}/{self.limit}     |     {int(self.t // 60)}:{int(self.t % 60):02d}"


MODES = {'survival': Survival, 'tdm': TeamDeathmatch, 'ffa': FreeForAll}


# ====================================================================== HUD
class HUD:
    def __init__(self):
        A = self.A = window.aspect_ratio
        L, R = -A / 2 + 0.03, A / 2 - 0.03
        self.root = Entity(parent=camera.ui)
        T = lambda s='', **k: Text(s, parent=self.root, **k)
        self.cache = {}
        self.vig = Entity(parent=self.root, model='quad', scale=(A * 1.3, 1.3), color=Color(.9, 0, 0, 0), z=2)
        self.cross = [Entity(parent=self.root, model='quad', color=Color(1, 1, 1, .9), scale=s)
                      for s in ((0.012, 0.003), (0.012, 0.003), (0.003, 0.012), (0.003, 0.012))]
        self.hm = []
        for sx, sy, rot in ((1, 1, 45), (-1, -1, 45), (1, -1, -45), (-1, 1, -45)):
            self.hm.append(Entity(parent=self.root, model='quad', scale=(0.014, 0.003), rotation_z=rot,
                                  position=(sx * 0.016, sy * 0.016), enabled=False))
        self.hm_t = 0.0
        # damage direction indicator (dash placed around the crosshair)
        self.dmg_arrows = []
        for _ in range(8):
            a = Entity(parent=self.root, model='quad', color=Color(1, .25, .2, 0), scale=(0.055, 0.008),
                       z=0.5, enabled=False)
            self.dmg_arrows.append([a, 0.0])
        self.dmg_i = 0
        # health
        Entity(parent=self.root, model='quad', color=Color(0, 0, 0, .5), scale=(0.32, 0.034), position=(L + 0.16, -0.43))
        self.hp_fg = Entity(parent=self.root, model='quad', color=H('#ff4a5a'), origin_x=-.5, position=(L, -0.43),
                            scale=(0.32, 0.03))
        self.hp_txt = T('100', origin=(-.5, 0), position=(L + 0.005, -0.385), scale=1.6)
        # ammo
        self.ammo_txt = T('', origin=(.5, 0), position=(R, -0.4), scale=3)
        self.wname = T('', origin=(.5, 0), position=(R, -0.45), scale=1.3, color=Color(.8, .85, 1, 1))
        # slots
        n_slots, slot_gap = len(WEAPONS), 0.105
        x0 = -(n_slots - 1) * slot_gap / 2
        self.slots = [T(f'{i + 1}', origin=(0, 0), position=(x0 + i * slot_gap, -0.485), scale=1.05)
                      for i in range(n_slots)]
        self.sel = -1
        # top
        self.mode_txt = T('', origin=(0, 0), position=(0, 0.46), scale=1.5)
        self.kills_txt = T('', origin=(-.5, .5), position=(L, 0.48), scale=1.5)
        self.feed_txt = T('', origin=(.5, .5), position=(R, 0.44), scale=1.1)
        self.feed = []
        self.msg = T('', origin=(0, 0), position=(0, 0.2), scale=3.2)
        self.msg_t, self.msg_col = 0.0, WHITE
        self.toast_txt = T('', origin=(0, 0), position=(0, -0.25), scale=1.5, color=H('#ffe680'))
        self.toast_t = 0.0
        self.reload_bg = Entity(parent=self.root, model='quad', color=Color(0, 0, 0, .5), scale=(0.12, 0.01), y=-0.06, enabled=False)
        self.reload_fg = Entity(parent=self.root, model='quad', color=ACCENT, origin_x=-.5, x=-0.06, y=-0.06, scale=(0.12, 0.008), enabled=False)
        self.score_txt = T('', origin=(0, 0), position=(0, 0.1), scale=1.7, enabled=False)
        # sniper scope
        bw = max(0.05, (A - 0.95) / 2)
        self.scope_e = Entity(parent=self.root, enabled=False, z=1)
        for sx in (-1, 1):
            Entity(parent=self.scope_e, model='quad', color=BLACK, scale=(bw, 1.2), x=sx * (0.475 + bw / 2))
        Entity(parent=self.scope_e, model='quad', color=BLACK, scale=(0.95, 0.002))
        Entity(parent=self.scope_e, model='quad', color=BLACK, scale=(0.002, 0.95))

    def set(self, key, widget, value):
        if self.cache.get(key) != value:
            self.cache[key] = value
            widget.text = value

    def hurt(self, k, attacker=None):
        self.vig_k = max(getattr(self, 'vig_k', 0), 0.25 + k * 0.5)
        if attacker is not None and G.player:
            p = G.player
            ang = math.degrees(math.atan2(attacker.x - p.x, attacker.z - p.z))
            rel = angle_diff(p.yaw, ang)
            slot = self.dmg_arrows[self.dmg_i]
            self.dmg_i = (self.dmg_i + 1) % len(self.dmg_arrows)
            a = slot[0]
            a.enabled = True
            a.position = (math.sin(math.radians(rel)) * 0.16, math.cos(math.radians(rel)) * 0.16)
            a.rotation_z = -rel
            slot[1] = 1.1

    def hitmarker(self, head, kill):
        col = H('#ffd23b') if head else (H('#ff4040') if kill else WHITE)
        for h in self.hm:
            h.enabled, h.color = True, col
        self.hm_t = 0.18
        G.sfx('headshot' if head else 'hit', vol=0.7)
        if kill:
            G.sfx('kill', vol=0.7)

    def message(self, text, dur=2.0, col=WHITE):
        self.msg.text, self.msg_t, self.msg_col = text, dur, col

    def toast(self, text, dur=1.5):
        self.toast_txt.text, self.toast_t = text, dur

    def add_feed(self, text):
        self.feed.append([text, 5.0])
        self.feed = self.feed[-5:]

    def scope(self, on):
        self.scope_e.enabled = on

    def update(self, dt):
        p = G.player
        # damage vignette
        vk = getattr(self, 'vig_k', 0.0)
        low = max(0.0, (35 - p.hp) / 35) * (0.25 + 0.1 * math.sin(G.clock * 6)) if p.alive else 0.45
        self.vig.color = Color(.9, 0, 0, min(.8, vk + low))
        self.vig_k = max(0.0, vk - dt * 1.6)
        # crosshair spread
        w = p.w
        sp = w['spread'] * (1 + min(1, math.hypot(p.vx, p.vz) / 6) * 1.5) * (1 - 0.6 * p.ads) * 3.2 + 0.006 + p.gun_kick * 0.008
        for i, (dx, dy) in enumerate(((-1, 0), (1, 0), (0, 1), (0, -1))):
            self.cross[i].position = (dx * (sp + 0.008), dy * (sp + 0.008))
            self.cross[i].enabled = p.alive and not p.scoped
        if self.hm_t > 0:
            self.hm_t -= dt
            if self.hm_t <= 0:
                for h in self.hm:
                    h.enabled = False
        # damage direction dashes fade out
        for slot in self.dmg_arrows:
            arrow, t = slot
            if t > 0:
                t -= dt
                slot[1] = t
                arrow.color = Color(1, .25, .2, max(0.0, min(1.0, t / 0.55)) * 0.95)
                if t <= 0:
                    arrow.enabled = False
        # health
        self.hp_fg.scale_x = 0.32 * p.hp / p.max_hp
        self.set('hp', self.hp_txt, f'{int(math.ceil(p.hp))}')
        # ammo
        st = p.ammo[p.ids[p.cur]]
        self.set('ammo', self.ammo_txt, 'RELOADING' if p.reloading else f'{st[0]} / {st[1]}')
        self.ammo_txt.color = H('#ff5a36') if (st[0] <= max(2, w['mag'] // 4) or p.reloading) else WHITE
        self.set('wn', self.wname, w['name'])
        if p.cur != self.sel:
            self.sel = p.cur
            for i, s in enumerate(self.slots):
                s.text = f'{i + 1}  {WEAPONS[p.ids[i]]["name"].split()[0]}'
                s.color = ACCENT if i == p.cur else Color(1, 1, 1, .45)
        # reload bar
        self.reload_bg.enabled = self.reload_fg.enabled = p.reloading
        if p.reloading:
            self.reload_fg.scale_x = 0.12 * (1 - p.reload_t / w['reload'])
        # info
        s = G.stats['You']
        self.set('kills', self.kills_txt, f"KILLS {s['k']}    DEATHS {s['d']}")
        self.set('mode', self.mode_txt, G.mode.hud_text())
        # feed
        for f in self.feed:
            f[1] -= dt
        self.feed = [f for f in self.feed if f[1] > 0]
        self.set('feed', self.feed_txt, '\n'.join(f[0] for f in self.feed))
        # messages
        if self.msg_t > 0:
            self.msg_t -= dt
            self.msg.color = Color(self.msg_col[0], self.msg_col[1], self.msg_col[2], min(1, self.msg_t * 2))
        else:
            self.msg.text = ''
        if not p.alive and self.msg_t <= 0 and G.mode.respawn:
            self.msg.text, self.msg.color = f'YOU DIED   -   respawn in {max(0, int(p.respawn_t) + 1)}', H('#ff5a5a')
            self.msg.scale = 2.4
        else:
            self.msg.scale = 3.2
        if self.toast_t > 0:
            self.toast_t -= dt
            if self.toast_t <= 0:
                self.toast_txt.text = ''
        # scoreboard
        show = bool(held_keys['tab'])
        self.score_txt.enabled = show
        if show:
            self.score_txt.text = G.mode.scoreboard()

    def destroy(self):
        destroy(self.root)


# ====================================================================== menus
class Menu:
    def __init__(self):
        self.screens, self.cur, self.settings_back, self.mode_choice = {}, None, 'main', 'survival'
        self._main()
        self._modes()
        self._maps()
        self._settings()
        self._pause()
        self._over()

    def _screen(self, name, title, h=0.95, w=0.66):
        e = Entity(parent=camera.ui, enabled=False)
        Entity(parent=e, model='quad', color=Color(.02, .04, .09, .85), scale=(w, h), z=1)
        Entity(parent=e, model='quad', color=ACCENT, scale=(w, 0.004), y=h / 2)
        Text(title, parent=e, origin=(0, 0), y=0.37, scale=3.4, color=ACCENT)
        self.screens[name] = e
        return e

    def _button(self, parent, label, y, fn, w=0.42, h=0.062):
        b = Button(text=label, parent=parent, y=y, scale=(w, h), color=PANEL, highlight_color=H('#ff5a36'),
                   pressed_color=H('#c43a1c'))
        b.on_click = lambda: (G.sfx('click'), fn())
        return b

    def show(self, name):
        self.cur = name
        for k, s in self.screens.items():
            s.enabled = (k == name)

    def hide(self):
        self.cur = None
        for s in self.screens.values():
            s.enabled = False

    def back(self):
        if self.cur in ('mode', 'map'):
            self.show('main' if self.cur == 'mode' else 'mode')
        elif self.cur == 'settings':
            save_settings()
            self.show(self.settings_back)

    def _main(self):
        s = self._screen('main', 'NEON ARENA')
        Text('a tiny python shooter', parent=s, origin=(0, 0), y=0.3, scale=1.2, color=Color(1, 1, 1, .5))
        self._button(s, 'PLAY', 0.12, lambda: self.show('mode'))
        self._button(s, 'SETTINGS', 0.03, lambda: (setattr(self, 'settings_back', 'main'), self.show('settings')))
        self._button(s, 'QUIT', -0.06, application.quit)
        Text(f'WASD move   Mouse aim   LMB shoot   RMB aim   R reload\n1-{len(WEAPONS)} / wheel weapons   '
             'Shift sprint   Ctrl crouch   Space jump\nTab scoreboard   Esc pause', parent=s, origin=(0, 0), y=-0.27,
             scale=0.95, color=Color(1, 1, 1, .55))

    def _modes(self):
        s = self._screen('mode', 'GAME MODE')
        y = 0.2
        for mid, cls in MODES.items():
            self._button(s, cls.title.upper(), y, lambda m=mid: (setattr(self, 'mode_choice', m), self.show('map')))
            Text(cls.desc, parent=s, origin=(0, 0), y=y - 0.047, scale=0.9, color=Color(1, 1, 1, .55))
            y -= 0.15
        self._button(s, 'BACK', -0.3, lambda: self.show('main'), w=0.25)

    def _maps(self):
        s = self._screen('map', 'SELECT MAP')
        y = 0.2
        for mid, spec in MAPS.items():
            self._button(s, spec['name'].upper(), y, lambda m=mid: G.start_game(self.mode_choice, m))
            Text(spec['desc'], parent=s, origin=(0, 0), y=y - 0.047, scale=0.9, color=Color(1, 1, 1, .55))
            y -= 0.15
        self._button(s, 'BACK', -0.3, lambda: self.show('mode'), w=0.25)

    def _settings(self):
        s = self._screen('settings', 'SETTINGS')

        def step(key, lo, hi, st):
            return lambda d: SETTINGS.update({key: clamp(round(SETTINGS[key] + st * d, 2), lo, hi)})

        def toggle_fps(d):
            SETTINGS['show_fps'] = not SETTINGS['show_fps']
            window.fps_counter.enabled = SETTINGS['show_fps']

        def toggle_fs(d):
            window.fullscreen = not window.fullscreen

        rows = [
            ('Mouse sensitivity', lambda: f"{int(SETTINGS['sensitivity'])}", step('sensitivity', 5, 120, 5)),
            ('Field of view', lambda: f"{int(SETTINGS['fov'])}", step('fov', 70, 110, 5)),
            ('Master volume', lambda: f"{int(SETTINGS['volume'] * 100)}%", step('volume', 0, 1, 0.1)),
            ('Difficulty', lambda: DIFFICULTY[SETTINGS['difficulty']][0],
             lambda d: SETTINGS.update(difficulty=(SETTINGS['difficulty'] + d) % len(DIFFICULTY))),
            ('Show FPS (dev only)', lambda: 'On' if SETTINGS['show_fps'] else 'Off', toggle_fps),
            ('Fullscreen', lambda: 'On' if window.fullscreen else 'Off', toggle_fs),
        ]
        vals = []

        def refresh():
            for (lbl, get, _), t in zip(rows, vals):
                t.text = str(get())

        y = 0.24
        for lbl, get, fn in rows:
            Text(lbl, parent=s, origin=(-.5, 0), x=-0.28, y=y, scale=1.3)
            for sx, ch, d in ((0.09, '-', -1), (0.28, '+', 1)):
                b = Button(text=ch, parent=s, x=sx, y=y, scale=(0.045, 0.045), color=PANEL, highlight_color=H('#ff5a36'))
                b.on_click = lambda f=fn, d=d: (G.sfx('click'), f(d), refresh())
            vals.append(Text('', parent=s, origin=(0, 0), x=0.185, y=y, scale=1.3, color=ACCENT))
            y -= 0.095
        self._settings_refresh = refresh
        refresh()
        self._button(s, 'BACK', -0.36, lambda: (save_settings(), self.show(self.settings_back)), w=0.25)

    def _pause(self):
        s = self._screen('pause', 'PAUSED', h=0.62)
        self._button(s, 'RESUME', 0.1, lambda: G.resume())
        self._button(s, 'SETTINGS', 0.01, lambda: (setattr(self, 'settings_back', 'pause'), self.show('settings')))
        self._button(s, 'QUIT TO MENU', -0.08, lambda: G.to_menu())

    def _over(self):
        s = self._screen('over', '', h=0.8)
        self.over_title = Text('', parent=s, origin=(0, 0), y=0.28, scale=4, color=H('#ff5a36'))
        self.over_text = Text('', parent=s, origin=(0, 0), y=0.1, scale=1.6)
        self._button(s, 'PLAY AGAIN', -0.14, lambda: G.start_game(*G.last))
        self._button(s, 'MAIN MENU', -0.23, lambda: G.to_menu())

    def set_over(self, title, text):
        self.over_title.text, self.over_text.text = title, text


# ====================================================================== game controller
class Game:
    def __init__(self):
        self.state, self.world, self.player, self.mode, self.hud = 'menu', None, None, None, None
        self.enemies, self.pickups, self.projectiles, self.fighters = [], [], [], []
        self.timers, self.stats, self.last = [], {}, ('survival', 'arena')
        self.orbit, self.clock, self.pick_t = 0.0, 0.0, 10.0
        self.sound, self.fx, self.menu = Sound(), FX(), None
        self.xray_mode = False

    # ---- helpers
    def sfx(self, name, pos=None, vol=1.0, pitch=1.0):
        if pos is not None:
            c = camera.world_position
            d = math.hypot(pos[0] - c.x, pos[2] - c.z)
            vol *= max(0.0, 1 - d / 45)
        self.sound.play(name, vol, pitch)

    def later(self, t, fn):
        self.timers.append([t, fn])

    def hostile(self, a, b):
        return a.team != b.team

    def refresh(self):
        self.fighters = [e for e in self.enemies if e.alive]
        if self.player and self.player.alive:
            self.fighters.append(self.player)

    def pick_target(self, f):
        best, bd = None, 1e9
        for o in self.fighters:
            if o is not f and o.alive and o.team != f.team:
                d = (o.x - f.x) ** 2 + (o.z - f.z) ** 2
                if d < bd:
                    best, bd = o, d
        return best

    def los(self, a, b):
        return self.world.clear(a.x, a.y + a.height * 0.8, a.z, b.x, b.y + b.height * 0.7, b.z)

    def hitscan(self, shooter, o, d, maxd):
        t, nrm = self.world.ray(o, d, maxd)
        victim = None
        for f in self.fighters:
            if f is shooter or not f.alive or f.team == shooter.team:
                continue
            r = slab(o, d, (f.x - f.radius, f.y, f.z - f.radius), (f.x + f.radius, f.y + f.height, f.z + f.radius), t)
            if r is not None and r[0] < t:
                t, victim = r[0], f
        return t, victim, (o[0] + d[0] * t, o[1] + d[1] * t, o[2] + d[2] * t), (None if victim else nrm)

    def reg(self, name):
        self.stats.setdefault(name, {'k': 0, 'd': 0})

    def on_kill(self, victim, killer):
        self.reg(victim.name)
        self.stats[victim.name]['d'] += 1
        if killer is not None and killer is not victim:
            self.reg(killer.name)
            self.stats[killer.name]['k'] += 1
        if self.mode.feed and self.hud:
            self.hud.add_feed(f"{killer.name if killer else 'World'} killed {victim.name}")
        self.mode.on_kill(victim, killer)

    # ---- spawning
    def safe_spawn(self, team):
        foes = [f for f in self.fighters if f.alive and f.team != team]
        cands = list(self.world.spawns) + [self.world.random_point() for _ in range(4)]
        random.shuffle(cands)
        best, bs = None, -1.0
        for (x, z) in cands:
            if not self.world.is_free(x, z, 0.7):
                continue
            s = min((math.hypot(x - f.x, z - f.z) for f in foes), default=50.0) + random.random() * 4
            if s > bs:
                best, bs = (x, z), s
        return best or (self.world.spawns[0] if self.world.spawns else (0.0, 0.0))

    def add_player(self, team):
        self.reg('You')
        x, z = self.safe_spawn(team)
        self.player = Player(x, z, team)
        self.refresh()

    def spawn_bot(self, info):
        if self.state != 'playing':
            return
        self.reg(info['name'])
        x, z = self.safe_spawn(info['team'])
        e = Enemy(info['kind'], x, z, info['team'], info['name'], info['color'], info)
        self.enemies.append(e)
        self.fx.burst((x, 1, z), info['color'], n=12, speed=4, size=0.1, life=0.5)
        self.refresh()

    def spawn_enemy(self, kind, team):
        p = self.player
        x, z = self.world.random_point((p.x, p.z), 18)
        e = Enemy(kind, x, z, team)
        self.enemies.append(e)
        self.fx.burst((x, 1, z), H(e.spec['color']), n=10, speed=4, size=0.1, life=0.5)
        self.sfx('growl', (x, 0, z), 0.7, random.uniform(0.7, 1.3) / e.scale ** 0.4)
        self.refresh()

    def spawn_pickup(self, kind, x, z):
        self.pickups.append(Pickup(kind, x, z))

    # ---- state transitions
    def build_world(self, map_id):
        if self.world:
            self.world.destroy()
        self.world = World(map_id)

    def clear_game(self):
        camera.parent = scene
        camera.position, camera.rotation = Vec3(0, 5, 0), Vec3(0, 0, 0)
        for e in self.enemies:
            destroy(e.root)
        for p in self.projectiles:
            destroy(p.e)
        for p in self.pickups:
            destroy(p.root)
        if self.player:
            if self.player.gun:
                destroy(self.player.gun)
            destroy(self.player.ent)
        if self.hud:
            self.hud.destroy()
        self.enemies, self.pickups, self.projectiles, self.fighters = [], [], [], []
        self.player, self.hud, self.mode, self.timers, self.stats = None, None, None, [], {}
        self.fx.reset()

    def start_game(self, mode_id, map_id):
        self.clear_game()
        self.last = (mode_id, map_id)
        self.build_world(map_id)
        self.menu.hide()
        self.hud = HUD()
        self.mode = MODES[mode_id]()
        self.state, self.clock, self.pick_t = 'playing', 0.0, 8.0
        camera.fov = SETTINGS['fov']
        self.mode.start()
        self.refresh()
        mouse.locked = True

    def end_game(self, title, detail):
        if self.state != 'playing':
            return
        self.state = 'over'
        mouse.locked = False
        self.hud.root.enabled = False
        self.menu.set_over(title, detail)
        self.menu.show('over')

    def pause(self):
        self.state = 'paused'
        mouse.locked = False
        self.menu.show('pause')

    def resume(self):
        self.state = 'playing'
        mouse.locked = True
        self.menu.hide()
        if self.hud and abs(self.hud.A - window.aspect_ratio) > 0.01:
            self.hud.destroy()                 # fullscreen / window resize while paused
            self.hud = HUD()
        if self.player:
            self.player.look_grace = 3

    def to_menu(self):
        self.clear_game()
        if not self.world or self.world.id != 'arena':
            self.build_world('arena')
        camera.fov = SETTINGS['fov']
        self.state = 'menu'
        mouse.locked = False
        self.menu.show('main')

    # ---- main loop
    def update(self, dt):
        dt = min(dt, 0.05)
        if self.state == 'menu':
            self.orbit += dt * 7
            a, r = math.radians(self.orbit), max(self.world.hx, self.world.hz) * 0.55
            camera.position = Vec3(math.cos(a) * r, 9, math.sin(a) * r)
            camera.look_at(Vec3(0, 1.5, 0))
            return
        if self.state != 'playing':
            return
        self.clock += dt
        self.refresh()
        self.player.tick(dt)
        for e in self.enemies:
            e.tick(dt)
        self.enemies = [e for e in self.enemies if not e.gone]
        for p in self.projectiles:
            p.tick(dt)
        self.projectiles = [p for p in self.projectiles if not p.dead]
        for p in self.pickups:
            p.tick(dt)
        self.pickups = [p for p in self.pickups if not p.dead]
        self.fx.tick(dt)
        for t in self.timers[:]:
            t[0] -= dt
            if t[0] <= 0:
                self.timers.remove(t)
                t[1]()
        if self.state != 'playing':
            return
        self.mode.tick(dt)
        if self.state != 'playing':
            return
        p = self.player
        if not p.alive and p.respawn_t <= 0 and self.mode.respawn:
            p.respawn(*self.safe_spawn(p.team))
        self.pick_t -= dt
        if self.pick_t <= 0:
            self.pick_t = random.uniform(9, 15)
            if len(self.pickups) < 5:
                x, z = self.world.random_point()
                self.spawn_pickup(random.choice(('health', 'ammo', 'ammo')), x, z)
        self.hud.update(dt)

    def input(self, key):
        if key == 'escape':
            if self.state == 'playing':
                self.pause()
            elif self.state == 'paused':
                if self.menu.cur in (None, 'pause'):
                    self.resume()
                else:
                    self.menu.back()       # e.g. leave the settings sub-screen first
            elif self.state == 'menu':
                self.menu.back()
            return
        if self.state != 'playing' or not self.player.alive:
            return
        
        if key == 'd' and held_keys['control'] and held_keys['shift']:
            self.xray_mode = not getattr(self, 'xray_mode', False)

            for enemy in G.fighters:
                if isinstance(enemy, Enemy):
                    enemy.set_xray(self.xray_mode)

            notification = Text(
                text='X-Ray mode activated' if self.xray_mode else 'X-Ray mode deactivated',
                origin=(0, 0),
                position=(0, 0.4),
                scale=2,
                color=color.red if self.xray_mode else color.white
            )

            notification.fade_out(duration=0.6, delay=1.0)
            destroy(notification, delay=1.9)

            print("X-RAY MODE:", "ON" if self.xray_mode else "OFF")
            return
        
        p = self.player

        if key == 'left mouse down':
            p.buf = 0.15
        elif key == 'r':
            p.start_reload()
        elif key.isdigit() and 1 <= int(key) <= len(p.ids):
            p.switch(int(key) - 1)
        elif key == 'scroll up':
            p.switch(p.cur - 1)
        elif key == 'scroll down':
            p.switch(p.cur + 1)


class Driver(Entity):
    def update(self):
        G.update(time.dt)

    def input(self, key):
        G.input(key)


# ====================================================================== entry point
G = app = SUN = AMB = None


def main():
    global G, app, SUN, AMB
    load_settings()
    app = Ursina(title='Neon Arena', borderless=False, development_mode=False)
    application.development_mode = True
    window.exit_button.visible = False
    window.fps_counter.enabled = SETTINGS['show_fps']
    window.cog_menu.enabled = False
    Text.default_resolution = 1080 * Text.size
    try:
        app.render.setAntialias(AntialiasAttrib.MAuto)
    except Exception:
        pass
    SUN = DirectionalLight(shadows=False)
    SUN.look_at(Vec3(0.5, -1, 0.4))
    AMB = AmbientLight()
    G = Game()
    G.menu = Menu()
    Driver()
    G.to_menu()
    app.run()


if __name__ == '__main__':
    main()
