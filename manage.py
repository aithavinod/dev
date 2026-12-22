"""Run offline tests, compile the visibility reader and package a Windows build."""

import argparse
import hashlib
import os
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def test():
    run(sys.executable, "-m", "unittest", "discover", "-v", "-s", "tests")


def compile_reader():
    framework = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319"
    (ROOT / "build").mkdir(exist_ok=True)
    run(
        framework / "csc.exe",
        "/nologo",
        "/optimize+",
        f"/out:{ROOT / 'build' / 'FreefallView.exe'}",
        *(
            f"/r:{framework / 'WPF' / name}.dll"
            for name in ["UIAutomationClient", "UIAutomationTypes", "WindowsBase"]
        ),
        ROOT / "windows" / "FreefallView.cs",
    )


def pack():
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    path = out / f"Freefall-Local-{version}-windows-x64.zip"
    files = [
        "start.py",
        "local.toml",
        "Freefall-Local.cmd",
        "build/FreefallView.exe",
        "README.md",
        "RELEASE.md",
        "controller/__init__.py",
        "controller/precision.py",
        "controller/audio.py",
        "controller/runtime.py",
    ]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for file in files:
            z.write(ROOT / file, file)
    with zipfile.ZipFile(path) as z:
        if z.testzip() or sorted(z.namelist()) != sorted(files):
            raise RuntimeError("Archive validation failed")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    path.with_suffix(".zip.sha256").write_text(f"{digest}  {path.name}\n", encoding="ascii")
    print(path.name, digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["doctor", "test", "voice", "build", "compile"])
    action = parser.parse_args().action
    if action in ("test", "build"):
        test()
    if action != "test":
        compile_reader()
    if action == "build":
        pack()
    if action in ("doctor", "voice"):
        run(
            Path(os.environ["ProgramFiles"]) / "Freefall/brain/python/python.exe",
            "-I",
            "-B",
            "start.py",
            action,
        )
