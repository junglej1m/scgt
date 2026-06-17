"""
Generate placeholder UI sound effects using Python's stdlib wave module.
Run once to create assets/sounds/*.wav before packaging.

Usage:
    python tools/generate_sounds.py
"""
import math
import os
import struct
import wave


SAMPLE_RATE = 44100
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "assets", "sounds")


def _write_wav(filename: str, samples: list) -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, filename)
    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(SAMPLE_RATE)
        packed = struct.pack("<{}h".format(len(samples)), *samples)
        wf.writeframes(packed)
    print("  wrote {}".format(path))


def _tone(freq: float, duration: float, volume: float = 0.4,
          fade_in: float = 0.005, fade_out: float = 0.03) -> list:
    n = int(SAMPLE_RATE * duration)
    fade_in_n  = int(SAMPLE_RATE * fade_in)
    fade_out_n = int(SAMPLE_RATE * fade_out)
    samples = []
    for i in range(n):
        t = i / SAMPLE_RATE
        v = math.sin(2 * math.pi * freq * t)
        # envelope
        if i < fade_in_n:
            env = i / fade_in_n
        elif i > n - fade_out_n:
            env = (n - i) / fade_out_n
        else:
            env = 1.0
        samples.append(int(v * env * volume * 32767))
    return samples


def _sweep(f0: float, f1: float, duration: float, volume: float = 0.35) -> list:
    n = int(SAMPLE_RATE * duration)
    samples = []
    for i in range(n):
        t = i / SAMPLE_RATE
        frac = i / n
        freq = f0 + (f1 - f0) * frac
        v = math.sin(2 * math.pi * freq * t)
        env = 1.0 - frac * 0.7
        samples.append(int(v * env * volume * 32767))
    return samples


def _mix(a: list, b: list) -> list:
    length = max(len(a), len(b))
    result = []
    for i in range(length):
        va = a[i] if i < len(a) else 0
        vb = b[i] if i < len(b) else 0
        result.append(max(-32767, min(32767, va + vb)))
    return result


def _silence(duration: float) -> list:
    return [0] * int(SAMPLE_RATE * duration)


def generate_click() -> None:
    """Short bright tick — used for menu navigation / button press."""
    s = _tone(1200, 0.04, volume=0.5, fade_out=0.03)
    _write_wav("click.wav", s)


def generate_select() -> None:
    """Two-note rising chime — used when selecting a menu item / confirming."""
    a = _tone(880, 0.07, volume=0.4)
    gap = _silence(0.02)
    b = _tone(1320, 0.12, volume=0.45, fade_out=0.06)
    _write_wav("select.wav", a + gap + b)


def generate_back() -> None:
    """Falling sweep — used when pressing Back / Escape."""
    s = _sweep(900, 400, 0.12, volume=0.35)
    _write_wav("back.wav", s)


def generate_error() -> None:
    """Dissonant double buzz — used on errors / blocked actions."""
    a = _tone(220, 0.08, volume=0.4, fade_out=0.02)
    gap = _silence(0.03)
    b = _tone(200, 0.08, volume=0.4, fade_out=0.04)
    _write_wav("error.wav", a + gap + b)


def generate_race_start() -> None:
    """Three rising beeps like a race start light sequence."""
    beep = _tone(1000, 0.07, volume=0.5)
    gap  = _silence(0.18)
    hi   = _tone(1400, 0.14, volume=0.55, fade_out=0.06)
    _write_wav("race_start.wav", beep + gap + beep + gap + hi)


if __name__ == "__main__":
    print("Generating placeholder UI sounds into {}".format(OUTPUT_DIR))
    generate_click()
    generate_select()
    generate_back()
    generate_error()
    generate_race_start()
    print("Done.")
