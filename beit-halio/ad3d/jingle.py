"""Original 6-second upbeat jingle (110 BPM, plucky synth, darbuka-style percussion, shimmer, final hit).
Pure numpy synthesis — no samples, no copyright issues.

python3 jingle.py out.wav [seconds]
"""
import sys
import wave

import numpy as np

SR = 44100
OUT = sys.argv[1] if len(sys.argv) > 1 else "jingle.wav"
DUR = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
BPM = 110
BEAT = 60 / BPM
N = int(SR * DUR)
L = np.zeros(N)
R = np.zeros(N)
rng = np.random.default_rng(3)


def add(sig, t, pan=0.0, gain=1.0):
    i = int(t * SR)
    if i >= N:
        return
    sig = sig[: N - i] * gain
    L[i:i + len(sig)] += sig * (1 - pan) * 0.5 ** 0.5 * 1.2
    R[i:i + len(sig)] += sig * (1 + pan) * 0.5 ** 0.5 * 1.2


def env(n, a=0.003, d=0.25):
    t = np.arange(n) / SR
    e = np.minimum(t / a, 1) * np.exp(-t / d)
    return e


def note(freq, length, d=0.18, bright=1.0):
    n = int(length * SR)
    t = np.arange(n) / SR
    # plucky saw-ish: a few harmonics with faster decay for upper ones
    s = sum((1 / k) * np.sin(2 * np.pi * freq * k * t) * np.exp(-t * k * 6 * bright) for k in range(1, 7))
    return s * env(n, 0.002, d)


def kick(length=0.35):
    n = int(length * SR)
    t = np.arange(n) / SR
    f = 50 + 110 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.12)


def doum():  # low darbuka hit
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    f = 90 + 60 * np.exp(-t * 40)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.09) * 0.9


def tek():  # bright darbuka slap
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    s = rng.standard_normal(n) * 0.5 + np.sin(2 * np.pi * 620 * t) * 0.6
    s = np.diff(np.concatenate([[0], s]))  # crude high-pass
    return s * env(n, 0.0005, 0.03)


def shaker():
    n = int(0.08 * SR)
    s = np.diff(np.concatenate([[0], rng.standard_normal(n)]))
    return s * env(n, 0.004, 0.02) * 0.25


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


# --- Percussion: maqsum-ish pattern (D T - T D - T -) in 8ths
pattern = ["D", "T", None, "T", "D", None, "T", None]
step = BEAT / 2
t = 0.0
i = 0
end_hit = DUR - 0.9
while t < end_hit:
    k = pattern[i % 8]
    if k == "D":
        add(doum(), t, -0.1, 0.8)
        add(kick(), t, 0, 0.6)
    elif k == "T":
        add(tek(), t, 0.25, 0.45)
    add(shaker(), t + step / 2, 0.4, 1.0)
    t += step
    i += 1

# --- Plucky arpeggio in C major-ish with a bright lift (I - vi - IV - V)
chords = [[60, 64, 67, 72], [57, 60, 64, 69], [53, 57, 60, 65], [55, 59, 62, 67]]
t = 0.0
i = 0
step = BEAT / 4  # 16ths
while t < end_hit:
    ch = chords[int(t / (BEAT * 2)) % 4]
    m = ch[i % 4] + (12 if (i // 4) % 2 else 0)
    add(note(hz(m), 0.4, 0.14), t, -0.3 if i % 2 else 0.3, 0.16)
    t += step
    i += 1

# --- Bass on the beat
t = 0.0
while t < end_hit:
    ch = chords[int(t / (BEAT * 2)) % 4]
    add(note(hz(ch[0] - 24), BEAT * 0.9, 0.3, 0.4), t, 0, 0.35)
    t += BEAT

# --- Shimmer riser into the final hit
rn = int(1.6 * SR)
rt = np.arange(rn) / SR
rise = rng.standard_normal(rn)
rise = np.diff(np.concatenate([[0], rise])) * (rt / rt[-1]) ** 2 * 0.12
sweep = np.sin(2 * np.pi * np.cumsum(800 + 2400 * (rt / rt[-1]) ** 2) / SR) * (rt / rt[-1]) ** 3 * 0.05
add(rise + sweep, end_hit - 1.6, 0, 1.0)

# --- Final hit: big chord + kick + sparkle bells, ringing out
for m in (48, 60, 64, 67, 72, 76):
    add(note(hz(m), 1.0, 0.45, 0.5), end_hit, 0, 0.18)
add(kick(0.5), end_hit, 0, 0.9)
add(doum(), end_hit, 0, 0.8)
for j, m in enumerate((84, 88, 91, 96)):
    n = int(0.8 * SR)
    tt = np.arange(n) / SR
    bell = np.sin(2 * np.pi * hz(m) * tt) * env(n, 0.001, 0.3)
    add(bell, end_hit + 0.06 * j, (-0.5 + j / 3), 0.08)

# --- Master: fade, soft-clip, normalise
mix = np.stack([L, R], 1)
fade = np.ones(N)
fn = int(0.15 * SR)
fade[-fn:] = np.linspace(1, 0, fn)
mix *= fade[:, None]
mix = np.tanh(mix * 1.5)
mix /= np.max(np.abs(mix)) + 1e-9
mix *= 0.89
pcm = (mix * 32767).astype("<i2")
with wave.open(OUT, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote", OUT, DUR, "s")
