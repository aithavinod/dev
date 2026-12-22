# Freefall Local Control for Windows

A Python controller for an existing Freefall Windows installation. It records one 20-second sample from a Realtek WASAPI microphone, transcribes it with Whisper Small English on this PC, previews recognized commands and asks before applying them to a single application. No Gemini account is needed.

## Develop in VS Code

Open this folder. Use the Python interpreter in `.venv` for tests and debugging. From the repository root on Windows x64 with Python 3.12 installed, run the following commands in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-dev.txt
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py doctor
```

F5 runs offline tests with simulated inputs. In **Terminal → Run Task**, choose **Check installed runtime** to compile the visibility reader and check the local device format without recording. **Start local voice control** asks for the app name and microphone confirmation. The runtime uses Freefall's isolated Python interpreter. The development environment does not modify the installed application.

## Runtime prerequisites

This project is a companion to [Freefall v0.3.0](https://github.com/walidboulanouar/freefall/releases/tag/v0.3.0), a Windows preview. An extracted release needs the same installed dependencies as the development machine.

| Component | Expected location |
| --- | --- |
| Freefall x64 MSI and embedded Python | `%ProgramFiles%\Freefall` |
| sounddevice 0.5.6 Windows x64 wheel | `%LOCALAPPDATA%\Freefall\voice-0.5.6` |
| whisper.cpp CPU build b5907 with adjacent DLLs | `%LOCALAPPDATA%\Freefall\Whisper\b5907\Release\whisper-server.exe` |
| ggml-small.en-q5_1.bin renamed locally | `%LOCALAPPDATA%\Freefall\Whisper\small.en-q5.bin` |
| Windows .NET Framework 4.x compiler and WPF | Required at build time |

The model SHA-256 is checked before use. The project ships no recordings, third-party model weights, credentials or vendor executables. The build compiles its own Windows visibility helper.

## Run a command

Open one visible editor window containing harmless sample text. Launch `Freefall-Local.cmd` from a built folder. Enter the executable name without the extension. Confirm recording with YES. Wait for SPEAK NOW, then say “Scroll to line fifteen.” Review the parsed command and enter APPLY only if the intended application and target match. Freefall may request separate app-sharing consent. Press Escape twice to interrupt Freefall.

The precision controller checks the first and last visible lines before moving and after every notch. It stops on visibility, refusal, repeated position, changed window, unreadable view or 30 moves. The reader works best with one accessible multiline editor. Wrapping, virtualized content and unsupported controls can affect line numbering. Use an unwrapped document for numbered lines. A text search uses the requested direction. A plain “Scroll down” requests one notch.

## Local boundaries

The launcher uses a dedicated profile, local decisions and loopback services. It does not enable cloud planning or live streaming. Freefall receives the chosen app's screen and UI information locally when approved. The instant-command list covers scrolling, typing and selected keys. Freefall can refuse keyboard input on Windows if it cannot verify focus. The loopback Ollama setting is a fallback address, not a bundled general-purpose model. Keep local command history private. VS Code Copilot and GitHub are separate network services. Neither is required to run the controller.

## Release process

Read [RELEASE.md](RELEASE.md) before promoting a build. Use a new versioned folder and retain the previous working launcher until the candidate passes device checks.
