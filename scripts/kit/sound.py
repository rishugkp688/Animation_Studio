"""Sound department: ambience, foley, score and mix, all generated locally.

Run with the audio venv after a build has written plan.json:
    .audio-tools/venv/bin/python scripts/kit/sound.py EPISODE_DIR RENDER_DIR

Inputs: RENDER_DIR/plan.json (shots, lines, animation events, music cues) and the
voice takes. Outputs in RENDER_DIR/sound/: stems (dialogue, ambience, fx, music),
premix.wav and mix.wav (-14 LUFS, -1.5 dBTP), plus cues.json listing every sound
with its frame so a reviewer can check sync.

Foley is spotted from the animation's own events (footfalls, hug cloth, counter
ticks, the invisible-wall ripple), so contact sounds land on the frame by construction.
"""

import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

RATE = 48000
rng = np.random.default_rng(7)


# ------------------------------------------------------------------ dsp helpers
def t_axis(n):
    return np.arange(n) / RATE


def onepole_lp(x, fc):
    a = math.exp(-2 * math.pi * fc / RATE)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):  # short buffers only
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def fft_filter(x, lo=None, hi=None):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    g = np.ones_like(f)
    if lo:
        g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** 4)
    if hi:
        g *= 1 / np.sqrt(1 + (f / hi) ** 4)
    return np.fft.irfft(X * g, len(x))


def noise(n, color="white"):
    w = rng.standard_normal(n)
    if color == "pink":
        X = np.fft.rfft(w)
        f = np.fft.rfftfreq(n, 1 / RATE)
        X /= np.sqrt(np.maximum(f, 20))
        w = np.fft.irfft(X, n)
    elif color == "brown":
        w = np.cumsum(w)
        w -= np.convolve(w, np.ones(4801) / 4801, mode="same")
    return w / (np.abs(w).max() + 1e-9)


def env_adsr(n, a=0.005, d=0.1, s=0.0, r=0.05):
    t = t_axis(n)
    e = np.minimum(1, t / max(a, 1e-4))
    dec = np.exp(-np.maximum(0, t - a) / max(d, 1e-4))
    return e * (s + (1 - s) * dec)


def reverb_ir(seconds=1.8, damp=6000, pre=0.012):
    n = int(seconds * RATE)
    t = t_axis(n)
    ir = rng.standard_normal((2, n)) * np.exp(-t * 6.9 / seconds)
    for c in range(2):
        ir[c] = fft_filter(ir[c], hi=damp)
    pad = int(pre * RATE)
    ir = np.concatenate([np.zeros((2, pad)), ir], axis=1)
    return ir / np.sqrt(np.sum(ir ** 2) / 2)


def convolve_stereo(x, ir, wet=0.25):
    """x: (2, n). FFT convolution with a stereo IR."""
    n = x.shape[1] + ir.shape[1]
    N = 1 << (n - 1).bit_length()
    out = np.zeros((2, x.shape[1]))
    for c in range(2):
        y = np.fft.irfft(np.fft.rfft(x[c], N) * np.fft.rfft(ir[c], N), N)[: x.shape[1]]
        out[c] = x[c] * (1 - wet) + y * wet
    return out


def place(buf, sig, t, gain=1.0, pan=0.0):
    """Add mono or stereo signal into a (2, n) buffer at time t (seconds)."""
    i = int(round(t * RATE))
    if i >= buf.shape[1]:
        return
    if sig.ndim == 1:
        l = math.cos((pan + 1) * math.pi / 4)
        r = math.sin((pan + 1) * math.pi / 4)
        sig = np.vstack([sig * l * 1.414, sig * r * 1.414])
    j = min(buf.shape[1], i + sig.shape[1])
    if i < 0:
        sig = sig[:, -i:]
        i = 0
    buf[:, i:j] += sig[:, : j - i] * gain


def db(x):
    return 10 ** (x / 20)


def decode(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                       check=True, capture_output=True)
    return np.frombuffer(r.stdout, "<f4").copy()


def write(path, x):
    x = np.clip(x, -1, 1)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", str(x.shape[0]), "-i", "-",
                    "-c:a", "pcm_s24le", str(path)], input=x.T.astype("<f4").tobytes(), check=True)


# ------------------------------------------------------------------ foley
def step(surface, run=False, scale=1.0):
    n = int(0.16 * RATE)
    t = t_axis(n)
    body = {"concrete": (95, 0.02), "wood": (120, 0.05), "vinyl": (140, 0.025), "grass": (70, 0.03)}.get(surface, (110, 0.03))
    thump = np.sin(2 * math.pi * body[0] / max(scale, 0.6) * t) * np.exp(-t / body[1])
    grit = fft_filter(noise(n), lo=900 if surface != "vinyl" else 1500, hi=6000 if surface == "concrete" else 4000) * np.exp(-t / 0.018)
    x = thump * 0.7 + grit * (0.55 if surface == "concrete" else 0.3)
    if surface == "grass":
        # soft: a muffled thump and a brush of blades, no grit
        x = thump * 0.45 + fft_filter(noise(n, "pink"), lo=400, hi=2500) * np.exp(-t / 0.05) * 0.18
    if surface == "vinyl":
        x += 0.12 * np.sin(2 * math.pi * 2400 * t) * np.exp(-t / 0.01) * rng.uniform(0.3, 1)
    x *= (1.5 if run else 1.0) * rng.uniform(0.75, 1.0) * (0.6 + 0.4 * scale)
    return x


def cloth(dur=0.6):
    n = int(dur * RATE)
    t = t_axis(n)
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    return fft_filter(noise(n, "pink"), lo=300, hi=3500) * e * 0.5


def chime(kind="tick"):
    n = int(1.6 * RATE)
    t = t_axis(n)
    if kind == "reveal":
        freqs = [1046.5, 1318.5, 1568.0, 2093.0]
        x = sum(np.sin(2 * math.pi * f * t + i) * np.exp(-t / (0.9 - 0.12 * i)) * (0.5 ** i) for i, f in enumerate(freqs))
        sweep = np.sin(2 * math.pi * (600 * t + 900 * t * t)) * np.exp(-t / 0.25) * 0.15
        return (x * 0.35 + sweep) * np.minimum(1, t / 0.01)
    freqs = [1567.98, 2349.3]
    x = sum(np.sin(2 * math.pi * f * t) * np.exp(-t / 0.35) * (0.6 ** i) for i, f in enumerate(freqs))
    return x * 0.3 * np.minimum(1, t / 0.004)


def ripple():
    n = int(1.2 * RATE)
    t = t_axis(n)
    f = 220 + 520 * np.exp(-t / 0.18)
    ph = np.cumsum(2 * math.pi * f / RATE)
    x = np.sin(ph) * np.exp(-t / 0.35) * 0.45
    x += sum(np.sin(2 * math.pi * fr * t) * np.exp(-t / 0.6) * 0.08 for fr in (1760, 2217, 2637))
    thud = np.sin(2 * math.pi * 70 * t) * np.exp(-t / 0.08) * 0.5
    return x + thud


def sit_sound():
    n = int(0.4 * RATE)
    t = t_axis(n)
    return (np.sin(2 * math.pi * 85 * t) * np.exp(-t / 0.06) * 0.5 + fft_filter(noise(n, "pink"), lo=200, hi=2500) * np.exp(-t / 0.12) * 0.3)


def creak():
    """A floorboard: a slow, pitch-wandering wooden groan."""
    n = int(0.75 * RATE)
    t = t_axis(n)
    f = 140 + 55 * np.sin(2 * math.pi * 1.6 * t) + 30 * t
    ph = np.cumsum(2 * math.pi * f / RATE)
    saw = sum(np.sin(k * ph) / k for k in range(1, 9))
    grain = (np.abs(np.sin(2 * math.pi * 31 * t)) > 0.7).astype(float) * 0.6 + 0.4
    env = np.sin(np.pi * np.clip(t / 0.75, 0, 1)) ** 1.5
    return fft_filter(saw * grain, lo=120, hi=2200) * env * 0.5


def click():
    """A wall light switch."""
    n = int(0.12 * RATE)
    t = t_axis(n)
    return (fft_filter(noise(n), lo=1800, hi=9000) * np.exp(-t / 0.006) * 0.8
            + np.sin(2 * math.pi * 900 * t) * np.exp(-t / 0.01) * 0.3)


def door():
    """An interior door opening: latch, then a short hinge creak."""
    n = int(0.9 * RATE)
    t = t_axis(n)
    latch = fft_filter(noise(n), lo=900, hi=5000) * np.exp(-t / 0.02) * 0.6
    f = 520 + 180 * np.sin(2 * math.pi * 2.2 * t)
    hinge = np.sin(np.cumsum(2 * math.pi * f / RATE)) * np.clip((t - 0.12) / 0.1, 0, 1) * np.exp(-np.clip(t - 0.12, 0, None) / 0.35) * 0.25
    return latch + hinge


def thunder():
    """A close crack, then a long rolling rumble."""
    n = int(3.2 * RATE)
    t = t_axis(n)
    crack = fft_filter(noise(n), lo=600, hi=7000) * np.exp(-t / 0.08) * 0.5
    roll = fft_filter(noise(n, "brown"), hi=180) * (np.clip(t / 0.15, 0, 1) * np.exp(-t / 1.1)) * 3.0
    flutter = 1 + 0.5 * np.sin(2 * math.pi * 3.1 * t) * np.sin(2 * math.pi * 0.7 * t)
    return (crack + roll * flutter) * 0.6


def lever():
    """A heavy iron lever: a ratchet, then a clank."""
    n = int(0.7 * RATE)
    t = t_axis(n)
    out = np.zeros(n)
    for k, t0 in enumerate((0.0, 0.07, 0.14, 0.21)):
        m = int(0.03 * RATE)
        i = int(t0 * RATE)
        out[i:i + m] += fft_filter(noise(m), lo=1500, hi=6000) * np.exp(-t_axis(m) / 0.006) * 0.4
    i = int(0.32 * RATE)
    tt = t[: n - i]
    clank = sum(np.sin(2 * math.pi * f * tt) * a for f, a in ((420, 0.5), (1130, 0.3), (2310, 0.15))) * np.exp(-tt / 0.18)
    out[i:] += clank * 0.6 + fft_filter(noise(n - i), lo=800, hi=5000) * np.exp(-tt / 0.02) * 0.4
    return out


def match():
    """A match struck on the box, then the flare."""
    n = int(0.9 * RATE)
    t = t_axis(n)
    scratch = fft_filter(noise(n), lo=2000, hi=9000) * np.clip(1 - t / 0.12, 0, 1) * 0.5
    flare = fft_filter(noise(n, "pink"), lo=200, hi=3000) * np.clip((t - 0.1) / 0.05, 0, 1) * np.exp(-np.clip(t - 0.1, 0, None) / 0.3) * 0.5
    return scratch + flare


def set_down():
    """Something solid set on a table or worktop: a soft tap and a low, short body knock."""
    n = int(0.3 * RATE)
    t = t_axis(n)
    tap = fft_filter(noise(n), lo=400, hi=3000) * np.exp(-t / 0.012) * 0.5
    body = np.sin(2 * math.pi * 130 * t) * np.exp(-t / 0.05) * 0.6
    return tap + body


def whoosh():
    """A bat or a fist cutting the air: band-passed noise that sweeps up and fades."""
    n = int(0.35 * RATE)
    t = t_axis(n)
    env = np.sin(np.pi * np.clip(t / 0.3, 0, 1)) ** 2
    return fft_filter(noise(n, "pink"), lo=300, hi=2500) * env * 0.6


def hit_crack():
    """Wood on a ball: a sharp crack with a short hollow ring."""
    n = int(0.4 * RATE)
    t = t_axis(n)
    crack = fft_filter(noise(n), lo=1500, hi=9000) * np.exp(-t / 0.006) * 0.9
    ring = np.sin(2 * math.pi * 820 * t) * np.exp(-t / 0.04) * 0.35
    return crack + ring


def hit_thud():
    """A fist on padding: a low, dull thump."""
    n = int(0.35 * RATE)
    t = t_axis(n)
    body = np.sin(2 * math.pi * 85 * t) * np.exp(-t / 0.06) * 0.9
    slap = fft_filter(noise(n), lo=300, hi=2500) * np.exp(-t / 0.01) * 0.4
    return body + slap


def bounce():
    """A rubber ball hitting grass or a fence: a soft, short pock."""
    n = int(0.2 * RATE)
    t = t_axis(n)
    return np.sin(2 * math.pi * 240 * t) * np.exp(-t / 0.025) * 0.5 + fft_filter(noise(n), lo=500, hi=3000) * np.exp(-t / 0.008) * 0.2


def bell():
    """A bicycle bell: two bright rings of a struck metal dome."""
    n = int(0.9 * RATE)
    t = t_axis(n)
    out = np.zeros(n)
    for t0 in (0.0, 0.16):
        i = int(t0 * RATE)
        tt = t[: n - i]
        ring = sum(np.sin(2 * math.pi * f * tt) * a for f, a in ((2350, 0.5), (3610, 0.3), (5120, 0.12))) * np.exp(-tt / 0.22)
        out[i:] += ring * np.minimum(1, tt / 0.002)
    return out * 0.35


def brake():
    """Bicycle brakes: a rubber squeal over the tyre skidding on the road."""
    n = int(0.7 * RATE)
    t = t_axis(n)
    f = 1900 + 250 * np.sin(2 * math.pi * 9 * t)
    squeal = np.sin(np.cumsum(2 * math.pi * f / RATE)) * np.sin(np.pi * np.clip(t / 0.62, 0, 1)) ** 0.7 * 0.18
    skid = fft_filter(noise(n), lo=700, hi=4500) * np.sin(np.pi * np.clip(t / 0.66, 0, 1)) * 0.35
    return squeal + skid


def bike_roll(dur=2.0):
    """Tyres on tarmac and the freewheel ticking while a bicycle rolls (fades in and out)."""
    dur = max(0.3, min(dur, 20.0))
    n = int(dur * RATE)
    t = t_axis(n)
    env = np.minimum(1, t / 0.3) * np.minimum(1, (dur - t) / 0.3)
    hiss = fft_filter(noise(n, "pink"), lo=250, hi=2200) * 0.12
    ticks = np.zeros(n)
    k = 0
    while k * 0.045 < dur:
        i = int(k * 0.045 * RATE)
        m = min(int(0.006 * RATE), n - i)
        if m > 0:
            ticks[i:i + m] += np.sin(2 * math.pi * 5200 * t_axis(m)) * np.exp(-t_axis(m) / 0.0015) * 0.05
        k += 1
    return (hiss + ticks) * env


def meow():
    """A startled cat: a short rising-then-falling miaow."""
    n = int(0.55 * RATE)
    t = t_axis(n)
    f = 520 + 380 * np.sin(np.pi * np.clip(t / 0.5, 0, 1)) ** 1.5
    ph = np.cumsum(2 * math.pi * f / RATE)
    voice = sum(np.sin(k * ph) / k ** 1.4 for k in range(1, 7))
    env = np.sin(np.pi * np.clip(t / 0.52, 0, 1)) ** 0.8
    return fft_filter(voice, lo=350, hi=4500) * env * 0.4


def truck(dur=4.0):
    """A garbage truck pulling away: a low diesel rumble with an air-brake hiss at the start."""
    dur = max(0.5, min(dur, 20.0))
    n = int(dur * RATE)
    t = t_axis(n)
    rpm = 32 + 10 * np.clip(t / max(dur * 0.6, 0.1), 0, 1)
    ph = np.cumsum(2 * math.pi * rpm / RATE)
    engine = sum(np.sin(k * ph + k) / k for k in range(1, 9))
    engine = fft_filter(engine + fft_filter(noise(n, "brown"), hi=200) * 2, hi=600) * 0.5
    hiss = fft_filter(noise(n), lo=2500, hi=9000) * np.exp(-t / 0.25) * 0.25
    env = np.minimum(1, t / 0.2) * np.minimum(1, (dur - t) / 0.4)
    return (engine + hiss) * env


def ding():
    """A phone notification: two quick bright notes."""
    n = int(0.8 * RATE)
    t = t_axis(n)
    out = np.zeros(n)
    for t0, f in ((0.0, 1318.5), (0.12, 1975.5)):
        i = int(t0 * RATE)
        tt = t[: n - i]
        out[i:] += (np.sin(2 * math.pi * f * tt) + 0.3 * np.sin(4 * math.pi * f * tt)) * np.exp(-tt / 0.18) * np.minimum(1, tt / 0.003)
    return out * 0.3


def thump():
    """A parcel landing in a metal hopper: a dull boom with a tinny ring."""
    n = int(0.5 * RATE)
    t = t_axis(n)
    return (np.sin(2 * math.pi * 95 * t) * np.exp(-t / 0.08) * 0.7
            + sum(np.sin(2 * math.pi * f * t) * a for f, a in ((610, 0.12), (1430, 0.06))) * np.exp(-t / 0.15))


# ---- time and dread (rewinds, the watch motif, horror beats)
def tick(gain=1.0, tone=3200.0):
    """One watch tick: a tiny bright click with a metallic ring."""
    m = int(0.05 * RATE)
    tt = t_axis(m)
    x = fft_filter(noise(m), lo=2500) * np.exp(-tt / 0.0035) * 0.6
    x += np.sin(2 * math.pi * tone * tt) * np.exp(-tt / 0.012) * 0.25
    return x * gain


def ticking(dur=2.0, rate=2.0, grow=1.0):
    """A watch ticking for `dur` s, `rate` ticks a second; `grow` > 1 gets louder and quicker."""
    n = int(dur * RATE)
    out = np.zeros(n)
    t = 0.0
    k = 0
    while t < dur - 0.06:
        u = t / max(dur, 1e-3)
        g = 0.6 + 0.4 * (k % 2) + (grow - 1.0) * u
        x = tick(g, 3200 if k % 2 else 2700)
        i = int(t * RATE)
        out[i:i + len(x)] += x[:n - i]
        t += 1.0 / (rate * (1 + (grow - 1.0) * u))
        k += 1
    return out


def ticking_fast(dur=2.0):
    return ticking(dur, rate=5.0, grow=2.2) * 0.8


def heartbeat(dur=3.0, bpm=62):
    """A deep heartbeat: lub-dub, felt more than heard."""
    n = int(dur * RATE)
    out = np.zeros(n)
    beat = 60.0 / bpm
    t = 0.05
    while t < dur - 0.4:
        for off, g in ((0.0, 1.0), (0.28, 0.7)):
            m = int(0.25 * RATE)
            tt = t_axis(m)
            x = np.sin(2 * math.pi * (48 - 14 * tt / 0.25) * tt) * np.exp(-tt / 0.07) * g
            i = int((t + off) * RATE)
            out[i:i + m] += x[:max(0, min(m, n - i))]
        t += beat
    return out * 0.9


def whisper():
    """A breathy whisper under the ticking: band-passed noise in word-like puffs."""
    m = int(1.6 * RATE)
    tt = t_axis(m)
    x = fft_filter(noise(m), lo=1400, hi=5200)
    env = np.zeros(m)
    for c, w in ((0.15, 0.18), (0.45, 0.12), (0.7, 0.22), (1.05, 0.16), (1.3, 0.2)):
        env += np.exp(-((tt - c) / w) ** 2 * 3)
    return x * env * 0.35


def rewind_click():
    """The watch's crown pressed: a firm mechanical click and a short spring."""
    m = int(0.12 * RATE)
    tt = t_axis(m)
    x = fft_filter(noise(m), lo=1200) * np.exp(-tt / 0.004) * 0.9
    x += np.sin(2 * math.pi * 1900 * tt) * np.exp(-tt / 0.03) * 0.3
    return x


def rewind_sweep(dur=1.6):
    """The world pulled backwards: a falling-then-rising swept tone, a reversed swell into a thud."""
    n = int(dur * RATE)
    tt = t_axis(n)
    u = tt / dur
    f = 220 * (1 + 3 * u ** 2)
    ph = 2 * math.pi * np.cumsum(f) / RATE
    x = np.sin(ph) * 0.18 + fft_filter(noise(n, "pink"), lo=300, hi=6000) * 0.25
    x *= (u ** 1.5) * (1 - np.clip((u - 0.96) / 0.04, 0, 1))
    m = int(0.35 * RATE)
    th = np.sin(2 * math.pi * 55 * t_axis(m)) * np.exp(-t_axis(m) / 0.09) * 0.9
    out = np.zeros(n + m)
    out[:n] += x
    out[n - int(0.01 * RATE):n - int(0.01 * RATE) + m] += th
    return out


def clang():
    """Brass hitting stone: the watch dropped."""
    m = int(1.4 * RATE)
    tt = t_axis(m)
    x = sum(np.sin(2 * math.pi * f * tt) * a * np.exp(-tt / d) for f, a, d in
            ((1180, 0.35, 0.5), (2730, 0.22, 0.3), (4410, 0.12, 0.2), (690, 0.18, 0.7)))
    x += fft_filter(noise(m), lo=2000) * np.exp(-tt / 0.01) * 0.6
    return x


def lamp_off():
    """A street lamp dying: a relay clunk and the hum cut."""
    m = int(0.5 * RATE)
    tt = t_axis(m)
    hum = np.sin(2 * math.pi * 100 * tt) * 0.15 * (tt < 0.08)
    x = np.sin(2 * math.pi * 80 * tt) * np.exp(-tt / 0.05) * 0.8 + fft_filter(noise(m), lo=600, hi=3000) * np.exp(-tt / 0.01) * 0.5
    return x + hum


def sting():
    """A low horror hit: a boom with a dissonant shimmer."""
    m = int(2.5 * RATE)
    tt = t_axis(m)
    x = np.sin(2 * math.pi * (45 - 10 * tt / 2.5) * tt) * np.exp(-tt / 0.6) * 0.9
    x += sum(np.sin(2 * math.pi * f * tt) for f in (622, 659, 698)) * 0.04 * np.exp(-tt / 1.2)
    return x


def footsteps_heavy():
    """One slow, heavy footfall on stone (the figure's step)."""
    m = int(0.6 * RATE)
    tt = t_axis(m)
    return np.sin(2 * math.pi * 60 * tt) * np.exp(-tt / 0.08) * 0.9 + fft_filter(noise(m, "brown"), hi=500) * np.exp(-tt / 0.05) * 0.5


SFX = {"creak": (creak, 0.9), "click": (click, 0.8), "door": (door, 0.6),
       "thunder": (thunder, 1.0), "lever": (lever, 0.8), "match": (match, 0.7),
       # prop handling events from kit/layout.py
       "pickup": (lambda: cloth(0.5), 0.4), "handover": (lambda: cloth(0.6), 0.45), "putdown": (set_down, 0.6),
       # strikes (kit/layout._strike): the swing, the impact on its frame, a struck ball's bounces
       "whoosh": (whoosh, 0.5), "hit_crack": (hit_crack, 0.9), "hit_thud": (hit_thud, 0.9), "bounce": (bounce, 0.5),
       # throws (kit/layout._throw): the ball smacking into the catcher's hands
       "catch": (set_down, 0.55),
       # the town: bicycles, cats, trucks, phones (sfx actions, ride events, prop moves with "sfx")
       "bell": (bell, 0.6), "brake": (brake, 0.7), "meow": (meow, 0.7), "ding": (ding, 0.8), "thump": (thump, 0.8),
       # time and dread (rewinds, the watch, horror)
       "tick": (tick, 0.5), "whisper": (whisper, 0.5), "rewind_click": (rewind_click, 0.9), "clang": (clang, 0.8),
       "lamp_off": (lamp_off, 0.7), "sting": (sting, 0.9), "heavy_step": (footsteps_heavy, 0.9)}   # kind -> (generator, gain)
# sounds that last as long as the event that makes them ({"dur": seconds} in the plan's event)
LONG_SFX = {"ride": (bike_roll, 0.55), "truck": (truck, 0.6), "ticking": (ticking, 0.55), "ticking_fast": (ticking_fast, 0.6),
            "heartbeat": (heartbeat, 0.9)}
# library effects that make a sound when they start (the rest are silent)
FX_SOUNDS = {"ripple": (ripple, 0.7), "lightning_flash": (thunder, 0.9), "lightning_bolt": (thunder, 0.9), "explosion": (thunder, 1.0)}


def _waves(n, r, period=5.5, gain=0.06, crash=False):
    """Sea against stone: slow swells of filtered noise, each with a wash; `crash` makes them break."""
    t = t_axis(n)
    out = np.zeros((2, n))
    swell = 0.5 + 0.5 * np.sin(2 * math.pi * t / period + r.uniform(0, 6)) ** 2
    for c in range(2):
        wash = fft_filter(noise(n, "pink"), lo=150, hi=2500 if crash else 1400)
        out[c] += wash * swell ** (3 if crash else 2) * gain
        out[c] += fft_filter(noise(n, "brown"), hi=120) * gain * 0.8
    return out


def _wind(n, r, gain=0.04, howl=False):
    gust = np.clip(fft_filter(r.random(n), hi=0.4) * 6 - 2.4, 0.15, 1.6)
    out = np.zeros((2, n))
    for c in range(2):
        w = fft_filter(noise(n, "pink"), lo=200, hi=1200)
        out[c] += w * gust * gain
        if howl:
            f = 340 + 90 * fft_filter(r.random(n), hi=0.3) * 4
            tone = np.sin(np.cumsum(2 * math.pi * f / RATE)) * fft_filter(noise(n), lo=300, hi=600) * 4
            out[c] += tone * gust * gain * 0.5
    return out


def _rain(n, r, gain=0.05, lo=900, hi=9000, drops=0):
    out = np.zeros((2, n))
    for c in range(2):
        out[c] += fft_filter(noise(n), lo=lo, hi=hi) * gain
    for k in range(int(n / RATE * drops)):
        m = int(0.02 * RATE)
        drop = fft_filter(noise(m), lo=2500, hi=8000) * np.exp(-t_axis(m) / 0.003) * r.uniform(0.02, 0.06)
        place(out, drop, r.uniform(0, max(0.05, n / RATE - 0.05)), pan=r.uniform(-0.9, 0.9))
    return out


# ------------------------------------------------------------------ ambience
def ambience(kind, n, seed=0):
    r = np.random.default_rng(seed)
    t = t_axis(n)
    out = np.zeros((2, n))
    if kind == "schoolyard":
        for c in range(2):
            out[c] += fft_filter(noise(n, "pink"), lo=120, hi=1800) * 0.05
            chatter = fft_filter(noise(n), lo=300, hi=2600)
            mod = fft_filter(r.random(n) ** 6, hi=6) * 40
            out[c] += chatter * np.clip(mod, 0, 1) * 0.06
        for k in range(int(n / RATE * 0.7)):
            t0 = r.uniform(0, n / RATE - 0.5)
            m = int(0.25 * RATE)
            tt = t_axis(m)
            f0 = r.uniform(2800, 4200)
            chirp = np.sin(2 * math.pi * (f0 * tt + r.uniform(-3000, 3000) * tt * tt)) * np.sin(np.pi * tt / 0.25) ** 2 * 0.05
            place(out, chirp, t0, pan=r.uniform(-0.8, 0.8))
    elif kind == "living_room":
        tone = fft_filter(noise(n, "brown"), hi=400) * 0.05
        out += tone
        for k in range(int(n / RATE)):
            m = int(0.03 * RATE)
            tick = fft_filter(noise(m), lo=2000) * np.exp(-t_axis(m) / 0.004) * (0.05 if k % 2 else 0.035)
            place(out, tick, k + 0.37, pan=-0.4)
        for c in range(2):
            out[c] += fft_filter(noise(n, "pink"), lo=1500, hi=5000) * 0.006
    elif kind == "hospital_room":
        hum = sum(np.sin(2 * math.pi * f * t) * a for f, a in ((60, 0.02), (120, 0.012), (180, 0.006)))
        out += hum
        for c in range(2):
            out[c] += fft_filter(noise(n, "pink"), lo=80, hi=900) * 0.035
        period = 0.92
        k = 0
        while k * period < n / RATE:
            m = int(0.11 * RATE)
            tt = t_axis(m)
            beep = np.sin(2 * math.pi * 987.8 * tt) * np.minimum(1, tt / 0.004) * np.clip((0.11 - tt) / 0.02, 0, 1) * 0.06
            place(out, beep, k * period + 0.2, pan=0.5)
            k += 1
    elif kind == "house_night":
        # A sleeping house: low fridge hum, a slow clock, crickets beyond the window.
        hum = sum(np.sin(2 * math.pi * f * t) * a for f, a in ((50, 0.012), (100, 0.008), (150, 0.003)))
        out += hum
        for c in range(2):
            out[c] += fft_filter(noise(n, "brown"), hi=300) * 0.03
        for k in range(int(n / RATE)):
            m = int(0.03 * RATE)
            tick = fft_filter(noise(m), lo=2500) * np.exp(-t_axis(m) / 0.004) * 0.025
            place(out, tick, k + 0.5, pan=0.5)
        for k in range(int(n / RATE * 1.4)):
            t0 = r.uniform(0, max(0.1, n / RATE - 0.4))
            m = int(0.22 * RATE)
            tt = t_axis(m)
            chirp = np.sin(2 * math.pi * 4400 * tt) * (np.sin(2 * math.pi * 30 * tt) > 0) * np.sin(np.pi * tt / 0.22) * 0.006
            place(out, chirp, t0, pan=r.uniform(-0.9, -0.3))
    elif kind == "harbour":
        # Water lapping at the quay wall, a light sea wind, gulls, a halyard ticking on a mast.
        out += _waves(n, r, period=5.0, gain=0.05)
        out += _wind(n, r, gain=0.015)
        for k in range(int(n / RATE * 0.25)):
            t0 = r.uniform(0, max(0.1, n / RATE - 1.0))
            m = int(0.6 * RATE)
            tt = t_axis(m)
            f = r.uniform(1300, 1700) * (1 - 0.35 * tt / 0.6)
            cry = np.sin(np.cumsum(2 * math.pi * f / RATE)) * np.sin(np.pi * np.clip(tt / 0.6, 0, 1)) ** 2 * 0.025
            for j in range(int(r.integers(2, 4))):
                place(out, cry, t0 + j * 0.45, pan=r.uniform(-0.8, 0.8), gain=0.8 ** j)
        for k in range(int(n / RATE / 2.3)):
            m = int(0.04 * RATE)
            tick = np.sin(2 * math.pi * 2100 * t_axis(m)) * np.exp(-t_axis(m) / 0.008) * 0.01
            place(out, tick, k * 2.3 + r.uniform(0, 0.4), pan=0.6)
    elif kind == "storm":
        # Outdoors in the storm: hard rain, gusting wind, waves breaking on rock, distant rumbles.
        out += _rain(n, r, gain=0.04, drops=20)
        out += _wind(n, r, gain=0.035)
        out += _waves(n, r, period=4.0, gain=0.05, crash=True)
        for k in range(int(n / RATE / 7)):
            m = int(2.5 * RATE)
            tt = t_axis(m)
            rum = fft_filter(noise(m, "brown"), hi=90) * np.sin(np.pi * tt / 2.5) ** 2 * 0.6
            place(out, rum, r.uniform(0, max(0.1, n / RATE - 2.5)), pan=r.uniform(-0.5, 0.5))
    elif kind == "storm_inside":
        # A stone cottage in the storm: muffled rain on the roof, wind at the window, the stove ticking.
        out += _rain(n, r, gain=0.025, lo=150, hi=1800)
        out += _wind(n, r, gain=0.018, howl=True)
        for k in range(int(n / RATE * 3)):
            m = int(0.015 * RATE)
            pop = fft_filter(noise(m), lo=1000, hi=6000) * np.exp(-t_axis(m) / 0.003) * r.uniform(0.01, 0.04)
            place(out, pop, r.uniform(0, max(0.05, n / RATE - 0.05)), pan=0.4)
    elif kind == "tower":
        # The bottom of the lighthouse: wind howling in the slit window, drips, a hollow stone room.
        out += _wind(n, r, gain=0.025, howl=True)
        out += _rain(n, r, gain=0.01, lo=200, hi=1500)
        for k in range(int(n / RATE * 0.8)):
            m = int(0.25 * RATE)
            tt = t_axis(m)
            drip = np.sin(2 * math.pi * (1800 - 900 * tt / 0.25) * tt) * np.exp(-tt / 0.03) * 0.03
            place(out, drip, r.uniform(0, max(0.1, n / RATE - 0.3)), pan=r.uniform(-0.6, 0.6))
    elif kind == "lamp_room":
        # The glass room at the top: rain rattling the panes, the wind all round.
        out += _rain(n, r, gain=0.02, lo=1200, hi=7000, drops=60)
        out += _wind(n, r, gain=0.025, howl=True)
    elif kind == "town":
        # A small town at sunset: a far traffic wash, birds settling, a dog, distant voices.
        for c in range(2):
            out[c] += fft_filter(noise(n, "brown"), hi=260) * 0.05
            out[c] += fft_filter(noise(n, "pink"), lo=200, hi=1400) * 0.012
        for k in range(int(n / RATE * 0.5)):
            t0 = r.uniform(0, max(0.1, n / RATE - 0.4))
            m = int(0.18 * RATE)
            tt = t_axis(m)
            f0 = r.uniform(3000, 4800)
            chirp = np.sin(2 * math.pi * (f0 * tt - r.uniform(2000, 6000) * tt * tt)) * np.sin(np.pi * tt / 0.18) ** 2 * 0.02
            place(out, chirp, t0, pan=r.uniform(-0.9, 0.9))
        for k in range(int(n / RATE / 6) + 1):
            m = int(2.2 * RATE)
            tt = t_axis(m)
            car = fft_filter(noise(m, "pink"), lo=80, hi=900) * np.sin(np.pi * tt / 2.2) ** 2 * 0.05
            place(out, car, r.uniform(0, max(0.1, n / RATE - 2.2)), pan=r.uniform(-0.8, 0.8))
        chatter = fft_filter(noise(n), lo=300, hi=2400)
        mod = np.clip(fft_filter(r.random(n) ** 6, hi=5) * 30, 0, 1)
        out += chatter * mod * 0.012
    elif kind == "town_dread":
        # The same town, wrong: the traffic gone far away, a thin wind, no birds, one far dog.
        for c in range(2):
            out[c] += fft_filter(noise(n, "brown"), hi=180) * 0.035
            out[c] += _wind(n, r, gain=0.02)[c]
        for k in range(int(n / RATE / 9) + 1):
            m = int(3.0 * RATE)
            tt = t_axis(m)
            car = fft_filter(noise(m, "pink"), lo=60, hi=500) * np.sin(np.pi * tt / 3.0) ** 2 * 0.025
            place(out, car, r.uniform(0, max(0.1, n / RATE - 3.0)), pan=r.uniform(-0.9, 0.9))
    elif kind == "alley":
        # A narrow alley at night: a buzzing lamp, wind through the gap, a drip.
        out += (np.sin(2 * math.pi * 100 * t) * 0.006 + np.sign(np.sin(2 * math.pi * 100 * t)) * 0.002)[None, :]
        for c in range(2):
            out[c] += _wind(n, r, gain=0.03, howl=True)[c]
            out[c] += fft_filter(noise(n, "brown"), hi=200) * 0.02
        for k in range(int(n / RATE * 0.7)):
            m = int(0.2 * RATE)
            tt = t_axis(m)
            drip = np.sin(2 * math.pi * (1500 - 700 * tt / 0.2) * tt) * np.exp(-tt / 0.025) * 0.025
            place(out, drip, r.uniform(0, max(0.1, n / RATE - 0.3)), pan=r.uniform(-0.6, 0.6))
    elif kind == "silence":
        # Unnatural silence: only the faintest room tone, so the absence is heard.
        for c in range(2):
            out[c] += fft_filter(noise(n, "pink"), lo=40, hi=400) * 0.004
    elif kind == "corridor":
        buzz = np.sign(np.sin(2 * math.pi * 120 * t)) * 0.004 + np.sin(2 * math.pi * 120 * t) * 0.008
        out += buzz
        for c in range(2):
            out[c] += fft_filter(noise(n, "pink"), lo=60, hi=1200) * 0.045
            out[c] += fft_filter(noise(n), lo=400, hi=1800) * np.clip(fft_filter(r.random(n) ** 8, hi=3) * 30, 0, 1) * 0.02
    return out


# ------------------------------------------------------------------ score
NOTE = {n: i for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}


def midi(name):
    pitch, octv = name[:-1], int(name[-1])
    return 12 * (octv + 1) + NOTE[pitch]


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def piano(m, dur, vel=0.6):
    f = hz(m)
    n = int((dur + 1.8) * RATE)
    t = t_axis(n)
    x = np.zeros(n)
    B = 0.0004
    for k in range(1, 9):
        fk = f * k * math.sqrt(1 + B * k * k)
        if fk > 12000:
            break
        decay = (2.8 - 0.18 * k) * (220 / f) ** 0.35
        x += np.sin(2 * math.pi * fk * t + k) * np.exp(-t / max(decay, 0.15)) * (0.55 ** (k - 1)) * (1 + 0.6 * vel * (k > 2))
    x *= np.minimum(1, t / 0.003)
    rel = np.clip((dur + 0.25 - t) / 0.25, 0, 1)
    x *= np.maximum(rel, 0) ** 1.5 + (1 - np.maximum(rel, 0)) * 0
    hammer = fft_filter(noise(int(0.02 * RATE)), lo=1500) * np.exp(-t_axis(int(0.02 * RATE)) / 0.004) * 0.05
    x[: len(hammer)] += hammer
    return x * vel * 0.22


def pad(m_list, dur, gain=0.1, attack=1.2):
    n = int((dur + 1.5) * RATE)
    t = t_axis(n)
    x = np.zeros((2, n))
    for m in m_list:
        f = hz(m)
        for c, det in enumerate((-0.07, 0.07)):
            for d2 in (-0.04, 0.0, 0.05):
                ph = 2 * math.pi * f * (1 + (det + d2) / 100) * t
                saw = sum(np.sin(ph * k) / k for k in range(1, 7))
                x[c] += saw
    for c in range(2):
        x[c] = fft_filter(x[c], hi=1400)
    e = np.minimum(1, t / attack) * np.clip((dur + 1.2 - t) / 1.2, 0, 1)
    x *= e
    return x / (np.abs(x).max() + 1e-9) * gain


PROG = {
    "warm": [["C3", "G3", "E4", "C5"], ["G2", "D3", "B3", "D5"], ["A2", "E3", "C4", "E5"], ["F2", "C3", "A3", "C5"]],
    "pensive": [["A2", "E3", "C4", "A4"], ["F2", "C3", "A3", "F4"], ["C3", "G3", "E4", "G4"], ["G2", "D3", "B3", "G4"]],
    "sparse": [["A2", "E4"], ["F2", "C4"], ["C3", "G4"], ["E2", "B3"]],
    "swell": [["F2", "C3", "A3", "C5"], ["G2", "D3", "B3", "D5"], ["A2", "E3", "C4", "E5"], ["C3", "G3", "E4", "G5"]],
    "hush": [["A2", "E3", "C4"], ["F2", "C3", "A3"]],
    "rise": [["F2", "C3", "A3", "F4"], ["G2", "D3", "B3", "G4"], ["A2", "E3", "C4", "A4"], ["B2", "D3", "G3", "B4"]],
    "drive": [["A2", "E3", "A3", "C5"], ["F2", "C3", "F3", "A4"], ["C3", "G3", "C4", "E5"], ["G2", "D3", "G3", "B4"]],
    "resolve": [["C3", "G3", "E4", "G4", "D5"], ["F2", "C3", "A3", "E5"]],
    "outro": [["F2", "C3", "A3", "C5"], ["C3", "G3", "E4", "G5"]],
    "sneak": [["D2", "A2", "D3", "F3"], ["D2", "A2", "C3", "F3"], ["A#1", "F2", "A#2", "D3"], ["A1", "E2", "A2", "C#3"]],
    "playful": [["C3", "G3", "C4", "E4"], ["A2", "E3", "A3", "C4"], ["F2", "C3", "F3", "A3"], ["G2", "D3", "G3", "B3"]],
    "distort": [["C3", "G3", "C4", "E4"], ["A2", "E3", "A3", "C4"], ["F2", "C3", "F3", "A3"], ["G2", "D3", "G3", "B3"]],
    "dread": [["A1", "A2", "A#2"], ["G#1", "G#2", "A2"]],
    "chase": [["D2", "A2", "D3", "F3"], ["D2", "A#2", "D3", "G3"], ["C2", "G2", "C3", "D#3"], ["C#2", "G#2", "C#3", "E3"]],
}
STYLE = {  # (beats per chord, bpm, arpeggio pattern, piano vel, pad gain, level dB)
    "warm": (4, 76, "arp", 0.5, 0.05, -2),
    "pensive": (4, 68, "arp_slow", 0.42, 0.04, -4),
    "sparse": (4, 60, "single", 0.35, 0.03, -6),
    "swell": (4, 66, "block", 0.55, 0.12, 0),
    "hush": (8, 60, "none", 0.0, 0.07, -5),
    "rise": (2, 80, "arp", 0.55, 0.08, -1),
    "drive": (2, 96, "eighths", 0.6, 0.08, 0),
    "resolve": (6, 62, "block", 0.65, 0.14, 1),
    "outro": (6, 60, "arp_slow", 0.4, 0.07, -3),
    "sneak": (4, 104, "tiptoe", 0.5, 0.0, -3),   # staccato low plucks on the beat: a tiptoe
    "playful": (2, 112, "eighths", 0.55, 0.04, -1),  # bright bouncing eighths: a game being won
    "distort": (2, 104, "wobble", 0.5, 0.05, -2),    # the playful tune going wrong: notes bend and drift flat
    "dread": (8, 50, "none", 0.0, 0.16, -2),         # a low cluster pad, no melody
    "chase": (2, 148, "pulse", 0.6, 0.06, 0),        # driving low pulse on every eighth
}


def score(cues, total):
    n = int((total + 3) * RATE)
    out = np.zeros((2, n))
    for i, cue in enumerate(cues):
        t0 = cue["t"]
        t1 = cues[i + 1]["t"] if i + 1 < len(cues) else total + 1.5
        mood = cue["mood"]
        beats, bpm, pat, vel, pg, lvl = STYLE[mood]
        g = db(lvl)
        beat = 60 / bpm
        chord_len = beats * beat
        t = t0
        ci = 0
        prog = PROG[mood]
        while t < t1 - 0.05:
            chord = [midi(x) for x in prog[ci % len(prog)]]
            span = min(chord_len, t1 - t + 0.6)
            if pg:
                place(out, pad(chord[1:], span, pg * g), t)
            if pat == "arp":
                seq = chord[1:] + [chord[-1] + 12] + chord[1:][::-1]
                for k in range(int(span / (beat / 2))):
                    place(out, piano(seq[k % len(seq)], beat * 0.9, vel * (0.8 + 0.2 * (k % 4 == 0))) * g, t + k * beat / 2, pan=-0.3 + 0.6 * (k % 3) / 2)
                place(out, piano(chord[0], span, vel * 0.8) * g, t, pan=-0.2)
            elif pat == "arp_slow":
                seq = chord[1:]
                for k in range(int(span / beat)):
                    place(out, piano(seq[k % len(seq)], beat * 1.5, vel) * g, t + k * beat, pan=-0.2 + 0.4 * (k % 2))
                place(out, piano(chord[0], span, vel * 0.8) * g, t, pan=-0.2)
            elif pat == "single":
                place(out, piano(chord[-1], span, vel) * g, t + beat * 0.5)
                place(out, piano(chord[0], span, vel * 0.7) * g, t)
            elif pat == "block":
                for m in chord:
                    place(out, piano(m, span, vel * 0.7) * g, t + 0.012 * (m % 3), pan=(m % 7) / 7 - 0.5)
                place(out, piano(chord[-1] + 12, beat, vel * 0.5) * g, t + 2 * beat)
            elif pat == "tiptoe":
                for k in range(int(span / beat)):
                    m = chord[k % len(chord)] + (12 if k % 4 == 3 else 0)
                    place(out, piano(m, beat * 0.22, vel * (1.0 if k % 2 == 0 else 0.75)) * g, t + k * beat, pan=-0.3 if k % 2 else 0.3)
            elif pat == "wobble":
                for k in range(int(span / (beat / 2))):
                    bend = -0.6 * (ci + k / 8) / 6 + 0.35 * math.sin(k * 1.7 + ci)
                    place(out, piano(chord[(k % 3) + 1] + bend, beat * 0.45, vel * (0.9 if k % 2 == 0 else 0.7)) * g, t + k * beat / 2, pan=0.2 * ((k % 2) * 2 - 1))
                place(out, piano(chord[0] - 0.3 * ci, span, vel) * g, t)
            elif pat == "pulse":
                for k in range(int(span / (beat / 2))):
                    place(out, piano(chord[0] + (12 if k % 4 == 3 else 0), beat * 0.3, vel * (1.0 if k % 2 == 0 else 0.8)) * g, t + k * beat / 2)
                    if k % 4 == 0:
                        place(out, piano(chord[1 + (k // 4) % (len(chord) - 1)] + 12, beat * 0.9, vel * 0.6) * g, t + k * beat / 2, pan=0.3)
            elif pat == "eighths":
                for k in range(int(span / (beat / 2))):
                    place(out, piano(chord[(k % 3) + 1], beat * 0.45, vel * (0.9 if k % 2 == 0 else 0.7)) * g, t + k * beat / 2, pan=0.2 * ((k % 2) * 2 - 1))
                place(out, piano(chord[0], span, vel) * g, t)
            t += chord_len
            ci += 1
    return out[:, :n]


# ------------------------------------------------------------------ main


def main():
    ep, rd = Path(sys.argv[1]), Path(sys.argv[2])
    plan = json.loads((rd / "plan.json").read_text())
    fps = plan["fps"]
    total = plan["frames"] / fps
    n = int(total * RATE)
    sd = rd / "sound"
    sd.mkdir(exist_ok=True)
    cues = []

    # Dialogue: VO dry and close; on-screen lines get the room.
    dia = np.zeros((2, n))
    for L in plan["lines"]:
        x = decode(ep / L["file"]) * db(L.get("gain", 0.0))
        shot = next(s for s in plan["shots"] if s["id"] == L["shot"])
        if L["kind"] == "dialogue":
            buf = np.zeros((2, len(x) + RATE))
            place(buf, x, 0.0)
            size, wet = shot.get("reverb") or (0.6, 0.08)
            buf = convolve_stereo(buf, reverb_ir(size), wet)
            place(dia, buf, L["t0"])
        else:
            place(dia, x, L["t0"])
        cues.append(dict(kind="line", id=L["id"], t=L["t0"], frame=round(L["t0"] * fps) + 1))

    # Ambience: one continuous bed per scene with short crossfades at scene cuts.
    amb = np.zeros((2, n))
    scenes = []
    for s in plan["shots"]:
        if scenes and scenes[-1]["scene"] == s["scene"]:
            scenes[-1]["t1"] = s["t1"]
        else:
            scenes.append(dict(scene=s["scene"], amb=s.get("ambience"), t0=s["t0"], t1=s["t1"]))
    for i, sc in enumerate(scenes):
        if not sc["amb"]:
            continue
        a, b = sc["t0"], sc["t1"]
        m = int((b - a + 0.3) * RATE)
        bed = ambience(sc["amb"], m, seed=i)
        fade = int(0.08 * RATE)
        bed[:, :fade] *= np.linspace(0, 1, fade)
        bed[:, -fade:] *= np.linspace(1, 0, fade)
        place(amb, bed, a - 0.02)

    # Foley and sound effects from animation events.
    fx = np.zeros((2, n))
    for e in plan["events"]:
        k = e["kind"]
        pan = 0.0
        if k in ("step", "run_step"):
            sig = step(e["surface"], k == "run_step", e.get("scale", 1.0))
            g = 0.5 if k == "step" else 0.65
        elif k == "shuffle":
            sig, g = step(e["surface"]) * 0.5, 0.4
        elif k == "cloth":
            sig, g = cloth(0.7), 0.6
        elif k == "sit":
            sig, g = sit_sound(), 0.5
        elif k == "badge":
            hero = e["who"] == plan.get("narrator")   # the lead's counter gets the bright shimmer
            sig, g = chime("reveal" if hero else "tick"), 0.75 if hero else 0.4
        elif k in SFX:
            fn, g = SFX[k]
            sig = fn()
        elif k in LONG_SFX:
            fn, g = LONG_SFX[k]
            sig = fn(e.get("dur", 2.0))
        else:
            continue
        place(fx, sig, e["t"], g, pan)
        cues.append(dict(kind=k, who=e["who"], t=e["t"], frame=round(e["t"] * fps) + 1))
    for f in plan["fx"]:
        if f["kind"] in FX_SOUNDS:
            fn, g = FX_SOUNDS[f["kind"]]
            place(fx, fn(), f["t"], g)
            cues.append(dict(kind=f["kind"], t=f["t"], frame=round(f["t"] * fps) + 1))
    fx = convolve_stereo(fx, reverb_ir(0.5), 0.12)

    # Rewinds (kit/layout._rewind): the town heard backwards. What was heard between s0 and the
    # press is reversed and squeezed into the rewind window, over a rising sweep; the world's own
    # sound is cut in the window (it is running backwards) and comes back with the replay.
    rev = np.zeros((2, n))
    for rw in plan.get("rewinds", []):
        a, b, s0 = rw["t0"], rw["t1"], rw["s0"]
        ia, ib, i0 = int(a * RATE), min(n, int(b * RATE)), int(s0 * RATE)
        if ib - ia < 10 or ia - i0 < 10:
            continue
        src = (amb[:, i0:ia] + fx[:, i0:ia])[:, ::-1]
        m = ib - ia
        xs = np.linspace(0, src.shape[1] - 1, m)
        squeezed = np.stack([np.interp(xs, np.arange(src.shape[1]), src[c]) for c in range(2)])
        ramp = np.minimum(1, np.minimum(np.arange(m), m - np.arange(m)) / (0.03 * RATE))
        rev[:, ia:ib] += squeezed * ramp * 1.4
        fade = int(0.03 * RATE)
        for buf in (amb, fx):
            buf[:, ia:ib] *= 1 - ramp
        place(rev, rewind_sweep(b - a), a, 0.8)
        cues.append(dict(kind="rewind", t=a, frame=round(a * fps) + 1))

    # Score, ducked under speech.
    mus = score(plan["music"], total)[:, :n]
    if mus.shape[1] < n:
        mus = np.pad(mus, ((0, 0), (0, n - mus.shape[1])))
    mus = convolve_stereo(mus, reverb_ir(2.4, damp=5000, pre=0.02), 0.35)
    speech = np.abs(dia).max(axis=0)
    win = int(0.05 * RATE)
    envl = np.convolve(speech, np.ones(win) / win, mode="same")
    duck = np.clip(envl * 12, 0, 1)
    duck = np.convolve(duck, np.ones(int(0.3 * RATE)) / int(0.3 * RATE), mode="same")
    mus *= 1 - 0.45 * duck
    fade_out = int(1.5 * RATE)
    mus[:, -fade_out:] *= np.linspace(1, 0, fade_out)
    amb[:, -fade_out:] *= np.linspace(1, 0, fade_out)

    for rw in plan.get("rewinds", []):
        ia, ib = int(rw["t0"] * RATE), min(n, int(rw["t1"] * RATE))
        seg = mus[:, ia:ib].copy()
        mus[:, ia:ib] = seg[:, ::-1] * 0.6          # the score is pulled backwards too
    stems = {"dialogue": dia * db(0), "ambience": amb * db(-3), "fx": fx * db(-2), "music": mus * db(-9)}
    if plan.get("rewinds"):
        stems["rewind"] = rev * db(-2)
    for k, v in stems.items():
        write(sd / f"{k}.wav", v)
    premix = sum(stems.values())
    write(sd / "premix.wav", premix)
    # Master: two-pass loudness normalisation to -14 LUFS, true peak -1.5 dB.
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(sd / "premix.wav"), "-af",
                        "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    meas = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    af = ("loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:"
          "measured_thresh={input_thresh}:offset={target_offset}:linear=true").format(**meas)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(sd / "premix.wav"), "-af", af, "-ar", str(RATE), "-c:a", "pcm_s24le", str(sd / "mix.wav")], check=True)
    (sd / "cues.json").write_text(json.dumps(dict(premix_loudness=meas, cues=sorted(cues, key=lambda c: c["t"])), indent=1))
    print(f"[sound] stems + mix in {sd} (premix {meas['input_i']} LUFS -> -14)")


if __name__ == "__main__":
    main()
