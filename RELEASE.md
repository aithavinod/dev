# Windows release procedure

1. Develop on a feature branch. Run the offline tests, Ruff checks and Windows build. Review changes to microphone capture, process arguments, private windows and outgoing connections.
2. Open a pull request into main. Require a green validate job and independent code review. Never merge an unrelated deployment workflow into this release.
3. Test the extracted candidate on an approved Windows device. Run the doctor command below. With permission, check the countdown, 20-second stream, line 15 stop, cancellation and unchanged user desktop. Record only pass or fail in the pull request.
4. After review and merge, run Windows controller manually on main. Approve the production environment only for the reviewed commit. The workflow creates a draft release from that run's validated artifact. Check its SHA-256, provenance and version before publishing. Increment the project version for the next release. The workflow never replaces an existing release.
5. To install, verify the ZIP against the checksum obtained through a trusted channel and extract it into a new versioned user directory. Run the doctor there. Switch the shortcut only after a successful device check. To roll back, point the shortcut at the previous version and restart. No database migration is needed.

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe manage.py build
# In an extracted release
& "$env:ProgramFiles\Freefall\brain\python\python.exe" -I -B start.py doctor
```

## GitHub configuration

Protect main with a pull request requirement, validation checks, no force push and no deletion. Restrict the production environment to main and require human approval. No personal keys belong in GitHub Actions. The validation job is read-only. Only the manual release job needs contents write permission.

## Limitations

This is a Windows x64 release candidate with an unsigned helper and an upstream preview dependency. A checksum checks integrity but does not establish publisher identity. For managed distribution, follow the organization's signing and release policy. Keep SmartScreen, Defender and UAC enabled. Do not run the desktop tests on a shared CI runner.
