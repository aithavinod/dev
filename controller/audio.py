"""Capture one bounded stereo sample and convert to 16 kHz mono in memory."""

import ctypes
import threading
import time
from array import array

SECONDS = 20


def prep(raw):

    if len(raw) < 5760 or len(raw) % 4:
        raise ValueError("Incomplete stereo input")
    from freefall.audio.vad import rms_dbfs

    samples = array("h", raw)
    channels = []
    for n in (0, 1):
        a = samples[n::2]
        mono = array("h", (sum(a[i : i + 3]) // 3 for i in range(0, len(a) - 2, 3)))
        levels = sorted(
            rms_dbfs(mono[j : j + 480].tobytes()) for j in range(0, len(mono) - 479, 480)
        )
        lo, hi = levels[len(levels) // 5], levels[len(levels) * 95 // 100]
        print(
            "channel",
            n,
            "floor, speech, peak block dBFS",
            round(lo, 1),
            round(hi, 1),
            round(levels[-1], 1),
        )
        channels.append((hi - max(lo, -70), mono))
    mono = max(channels, key=lambda x: x[0])[1]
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
