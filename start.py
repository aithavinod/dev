"""Local-only entry point. Use Freefall's embedded Python with -I -B."""

import asyncio
import hashlib
import os
import sys
from pathlib import Path


def main():
    base = Path(__file__).resolve().parent
    os.chdir(base)
    root = Path(os.environ["LOCALAPPDATA"]) / "Freefall"
    # Children receive only Windows runtime paths. No inherited provider overrides.
    allowed = {
        "SYSTEMROOT",
        "WINDIR",
        "SYSTEMDRIVE",
        "COMSPEC",
        "PATH",
        "TEMP",
        "TMP",
        "LOCALAPPDATA",
        "APPDATA",
        "PROGRAMDATA",
        "PROGRAMFILES",
        "PROGRAMFILES(X86)",
        "USERPROFILE",
        "HOMEDRIVE",
        "HOMEPATH",
        "USERNAME",
        "PROCESSOR_ARCHITECTURE",
        "NUMBER_OF_PROCESSORS",
        "PATHEXT",
        "USERDOMAIN",
    }
    for key in list(os.environ):
        if key.upper() not in allowed:
            del os.environ[key]
    state = root / "local-control" / hashlib.sha256(str(base).encode()).hexdigest()[:12]
    state.mkdir(parents=True, exist_ok=True)
    os.environ.update(FREEFALL_DATA_DIR=str(state), FREEFALL_RUNS_DIR=str(state / "runs"))
    sys.path.extend([str(base), str(root / "voice-0.5.6")])
    from controller import runtime as rt

    if (
        rt.cfg.provider != "ollama:local"
        or rt.cfg.base_url("ollama") != "http://127.0.0.1:11434/v1"
        or rt.cfg.decider != "local"
        or rt.cfg.grounder
    ):
        raise RuntimeError("Local provider configuration changed")
    for file in [
        rt.client,
        base / "build/FreefallView.exe",
        rt.d / "b5907/Release/whisper-server.exe",
    ]:
        if not file.is_file():
            raise FileNotFoundError(file)
    with (rt.d / "small.en-q5.bin").open("rb") as model:
        if (
            hashlib.file_digest(model, "sha256").hexdigest()
            != "bfdff4894dcb76bbf647d56263ea2a96645423f1669176f4844a1bf8e478ad30"
        ):
            raise RuntimeError("Unexpected Whisper model checksum")
    rt.microphone()
    print("Realtek WASAPI ready | Whisper Small English | local profile")
    if sys.argv[1:] == ["doctor"]:
        commands = rt.decode_commands(["Scroll to line fifteen."])
        if len(commands) != 1 or commands[0][1].target != "15":
            raise RuntimeError("Parser check failed")
        print("Checks passed. No recording or desktop actions.")
    elif sys.argv[1:] == ["voice"]:
        asyncio.run(rt.main())
    else:
        raise SystemExit("Expected doctor or voice")


if __name__ == "__main__":
    main()
