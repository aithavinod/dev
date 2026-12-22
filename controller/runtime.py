import contextlib
import os
import pathlib
import re
import socket
import subprocess
import sys
import time

import sounddevice as sd
from freefall import instant
from freefall.audio.stt import LocalWhisper, make_stt
from freefall.config import load_config

from controller.audio import capture
from controller.precision import Request, parse_scroll, precision, repeated_line

root = pathlib.Path(os.environ["LOCALAPPDATA"]) / "Freefall"
d = root / "Whisper"
cfg = load_config(path=pathlib.Path(__file__).resolve().parents[1] / "local.toml")


def microphone():
    ids = [
        i
        for i, x in enumerate(sd.query_devices())
        if x["name"] == "Microphone (Realtek(R) Audio)"
        and sd.query_hostapis(x["hostapi"])["name"] == "Windows WASAPI"
    ]
    if len(ids) != 1:
        raise RuntimeError("Expected one Realtek WASAPI microphone")
    sd.check_input_settings(device=ids[0], channels=2, dtype="int16", samplerate=48000)
    return ids[0]


stt = make_stt(cfg.stt, cfg)
if (
    not isinstance(stt, LocalWhisper)
    or str(stt.base_url).rstrip("/") != "http://127.0.0.1:8178/v1"
    or cfg.stt != "whisper-local:small.en"
):
    raise RuntimeError("Only local Whisper Small English is supported")


@contextlib.contextmanager
def server(model, options):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 8178))
    proc = subprocess.Popen(
        [
            str(d / "b5907/Release/whisper-server.exe"),
            "-m",
            str(d / model),
            *options,
            "-ng",
            "-t",
            "4",
            "--host",
            "127.0.0.1",
            "--port",
            "8178",
            "--inference-path",
            "/v1/audio/transcriptions",
        ],
        cwd=d,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for i in range(240):
            if proc.poll() is not None:
                raise RuntimeError("server stopped")
            try:
                with socket.create_connection(("127.0.0.1", 8178), timeout=0.5):
                    break
            except OSError:
                time.sleep(0.25)
        else:
            raise RuntimeError("server timeout")
        if proc.poll() is not None:
            raise RuntimeError("Whisper stopped")
        yield
    finally:
        proc.terminate()
        proc.wait()


client = pathlib.Path(os.environ["ProgramFiles"]) / "Freefall/bin/freefall-windows.exe"


def parse(text):
    text = text.strip().strip(".!?").strip()
    text = re.sub(r"^(type|press|scroll)[,:]\s+", r"\1 ", text, flags=re.I)
    text = re.sub(r"^(scroll (?:down|up|left|right)) once$", r"\1", text, flags=re.I)
    request = repeated_line(text) or parse_scroll(text)
    if request:
        return text, request
    intent = instant.match(text, platform="windows")
    if not intent:
        return
    if intent.kind == "type" and 0 < len(intent.text) <= 300 and intent.text.isprintable():
        return text, intent
    if (
        intent.kind == "press"
        and len(intent.keys) == 1
        and intent.keys[0]
        in (
            "left",
            "right",
            "up",
            "down",
            "delete",
            "forwarddelete",
            "home",
            "end",
            "return",
            "space",
            "tab",
            "escape",
        )
    ):
        return text, intent
    if intent.kind == "scroll" and intent.dy:
        return text, Request("steps", "1", "down" if intent.dy > 0 else "up")


def run(commands, app):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    brain = subprocess.Popen(
        [
            sys.executable,
            "-I",
            "-B",
            "-m",
            "freefall.cli",
            "serve",
            "--config",
            str(pathlib.Path(__file__).resolve().parents[1] / "local.toml"),
            "--host",
            "127.0.0.1",
            "--port",
            port,
            "--provider",
            "ollama:local",
            "--decider",
            "local",
            "--stt",
            "off",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(120):
            if brain.poll() is not None:
                raise RuntimeError("Local Freefall server unavailable")
            try:
                with socket.create_connection(("127.0.0.1", int(port)), timeout=0.4):
                    break
            except OSError:
                time.sleep(0.25)
        else:
            raise RuntimeError("server timeout")

        def send(text):
            if brain.poll() is not None:
                raise RuntimeError("stopped")
            args = [
                str(client),
                "--brain",
                "ws://127.0.0.1:" + port + "/v1/session",
                "--private",
                app,
                "--mode",
                "background",
                "--seconds",
                "20",
                "--text",
                text,
            ]
            result = subprocess.run(args, timeout=40)
            return result.returncode == 0

        for text, intent in commands:
            if isinstance(intent, Request):
                try:
                    precision(app, intent, send)
                except RuntimeError as error:
                    print(error)
                    break
                if intent.kind != "steps":
                    break
            elif not send(text):
                break
    finally:
        brain.terminate()
        brain.wait()


async def main():
    print("Freefall voice control | Realtek WASAPI | Whisper Small English")
    print(
        "Precision scrolling: Scroll to line 15, Scroll down until Summary is visible, or Scroll down. Windows may block actions when focus is unknown."
    )
    print(
        "Choose an app with one visible window. Only its windows are shared with Freefall on this computer."
    )
    app = input("Executable name without .exe, e.g. notepad: ").strip()
    if not re.fullmatch("[A-Za-z0-9_-]+", app):
        return
    if input("Record 20 seconds locally? Type YES: ") != "YES":
        return
    with server("small.en-q5.bin", ["-bs", "4", "-l", "en"]):
        stt.timeout_s = 150
        data = capture(sd, microphone())
        if not data:
            print("No sustained speech detected. No command applied.")
            return
        finals = [await stt.transcribe(b"".join(x for x, _ in data), 16000)]
    print("Transcript:", ascii(finals), flush=True)
    commands = decode_commands(finals)
    if not commands:
        print("No supported command recognized.")
        return
    for text, intent in commands:
        print(app, ascii(intent))
    if input("Share only this app locally and apply the commands? Type APPLY: ") != "APPLY":
        return
    run(commands, app)


def decode_commands(finals):
    commands = []
    if any(
        re.search(r"(?i)\b(?:line|row)\b", line)
        and re.match(r"(?i)^\s*(?:please )?(?:scroll|go|move|show)\b", line)
        for line in finals
    ):
        command = parse(" ".join(finals))
        return (
            [command]
            if command and isinstance(command[1], Request) and command[1].kind == "line"
            else []
        )
    for line in finals:
        for phrase in re.split(
            r"(?<=[.!?])\s+(?=(?:type|press|scroll|move|go|show|click)\b)", line, flags=re.I
        ):
            a = parse(phrase)
            if a and not any(i == a[1] for _, i in commands):
                commands.append(a)
    return commands
