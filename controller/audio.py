"""Capture one bounded stereo sample and convert to 16 kHz mono in memory."""

import ctypes
import threading
import time
from array import array

SECONDS = 20


def speech_bounds(levels):
    """Find sustained activity in 30 ms blocks, leaving internal pauses intact."""
    floor = sorted(levels)[len(levels) // 5]
    threshold = max(-54, min(-30, floor + 10))
    active = [level >= threshold for level in levels]
    hits = [i for i in range(len(active) - 4) if sum(active[i : i + 5]) >= 4]
    if not hits:
        return None
    return max(0, hits[0] - 10), min(len(levels), hits[-1] + 15)


def prep(raw):

    if len(raw) < 5760 or len(raw) % 4:
        raise ValueError("Incomplete stereo input")
    from freefall.audio.vad import rms_dbfs

    samples = array("h", raw)
    channels = []
    for n in (0, 1):
        a = samples[n::2]
        mono = array("h", (sum(a[i : i + 3]) // 3 for i in range(0, len(a) - 2, 3)))
        levels = [rms_dbfs(mono[j : j + 480].tobytes()) for j in range(0, len(mono) - 479, 480)]
        ordered = sorted(levels)
        lo, hi = ordered[len(levels) // 5], ordered[len(levels) * 95 // 100]
        print(
            "channel",
            n,
            "floor, speech, peak block dBFS",
            round(lo, 1),
            round(hi, 1),
            round(ordered[-1], 1),
        )
        bounds = speech_bounds(levels)
        if bounds:
            start, end = bounds
            channels.append((hi - max(lo, -70), mono[start * 480 : end * 480]))
    if not channels:
        return []
    mono = max(channels, key=lambda x: x[0])[1]
    print("Speech window seconds", round(len(mono) / 16000, 2), flush=True)
    gain = max(1, min(10, 27500 / max(1, max(map(abs, mono)))))
    print("gain", round(gain, 2), flush=True)
    raw = array("h", (int(x * gain) for x in mono)).tobytes()
    return [(raw[j : j + 960], 16000) for j in range(0, len(raw), 960)]


def capture(sd, dev):
    ctypes.windll.user32.MessageBoxTimeoutW(
        0,
        "Get ready. Wait for SPEAK NOW before giving your command.",
        "Freefall - starting in 6 seconds",
        0x40040,
        0,
        6000,
    )
    raw = bytearray(48000 * 4 * SECONDS)
    count = 0
    warnings = 0

    def cb(buf, frames, info, status):
        nonlocal count, warnings
        if status:
            warnings += 1
        n = min(len(buf), len(raw) - count)
        raw[count : count + n] = buf[:n]
        count += n
        if count >= len(raw):
            raise sd.CallbackStop

    def cue():
        ctypes.windll.user32.MessageBoxTimeoutW(
            0,
            "SPEAK NOW. Recording ends automatically after 20 seconds.",
            "Freefall Voice Control",
            0x40040,
            0,
            19400,
        )

    with sd.RawInputStream(
        device=dev,
        channels=2,
        dtype="int16",
        samplerate=48000,
        latency=0.4,
        blocksize=4800,
        callback=cb,
    ) as stream:
        # Wall time bounds stalls only. WASAPI can deliver its first block late.
        deadline = time.monotonic() + 60
        prompted = False
        while count < len(raw) and stream.active:
            if time.monotonic() >= deadline:
                break
            if count and not prompted:
                prompted = True
                print("SPEAK NOW", flush=True)
                threading.Thread(target=cue, daemon=True).start()
            time.sleep(0.02)
    print("Closed, seconds", count / 192000, "warnings", warnings, flush=True)
    if count != len(raw):
        raise RuntimeError("Incomplete microphone capture. No command will be applied.")
    return prep(raw)
