"""Original soft ambient pad, generated from scratch (no copyrighted audio)."""
import numpy as np, wave, sys
def make(path, seconds=15, sr=44100, mood="calm"):
    n = int(seconds * sr); t = np.arange(n) / sr
    chords = {"calm": [(220.00, 261.63, 329.63), (174.61, 220.00, 261.63), (196.00, 246.94, 293.66), (164.81, 207.65, 246.94)],
              "bright": [(261.63, 329.63, 392.00), (220.00, 277.18, 329.63), (174.61, 220.00, 261.63), (196.00, 246.94, 293.66)]}[mood]
    seg = seconds / len(chords); out = np.zeros(n)
    for i, ch in enumerate(chords):
        a, b = int(i * seg * sr), int(min(n, (i + 1) * seg * sr + 0.6 * sr))
        tt = t[a:b]; env = np.minimum(1, (tt - tt[0]) / 0.9) * np.minimum(1, (tt[-1] - tt) / 0.9)
        v = np.zeros_like(tt)
        for f in ch:
            for det, g in ((0.997, .5), (1.0, 1.0), (1.003, .5)):
                v += g * np.sin(2 * np.pi * f * det * tt + 0.3 * np.sin(2 * np.pi * 0.2 * tt))
            v += 0.25 * np.sin(2 * np.pi * f * 2 * tt)
        v += 0.9 * np.sin(2 * np.pi * (ch[0] / 2) * tt)          # soft bass
        out[a:b] += v * env
    # gentle pulse every 1.5 s so it feels alive
    out *= 0.85 + 0.15 * np.sin(2 * np.pi * t / 3.0 - 1.2)
    out /= np.abs(out).max(); out *= 0.55
    fade = np.minimum(1, t / 1.0) * np.minimum(1, (seconds - t) / 1.5)
    out *= fade
    st = np.stack([out, np.roll(out, int(0.012 * sr))], 1)  # slight stereo width
    pcm = (st * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
if __name__ == "__main__":
    make(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 15, mood=sys.argv[3] if len(sys.argv) > 3 else "calm")
