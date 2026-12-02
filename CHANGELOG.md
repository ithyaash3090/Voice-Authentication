# Changelog

All notable changes to the **Windows 11 Offline Voice Authentication System** are documented in this file.

## [v2.0.1] - 2026-12-02

### Added
- **Windows 11 Fluent Lock Screen Icon** (`credential_provider/VoiceCredential.cpp`): 128x128 32-bit premultiplied BGRA monochrome white outline studio microphone with dual acoustic wave arcs matching native Windows Hello Face, PIN, and Key glyphs.
- **Official Download Website & Contributor Portal** (`docs/index.html`, `docs/contribute.html`, `docs/styles.css`, `docs/app.js`) hosted on GitHub Pages.
- **Windows 11 Release Packager & One-Shot Installer** (`scripts/build_release_bundle.py`, `install_win11.bat`, `.github/workflows/release.yml`, `.github/workflows/pages.yml`, `.github/workflows/ci.yml`).
- **Open-Source Community Governance**: `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, GitHub Issue & PR templates.

### Fixed
- Eliminated MSYS2 `2>nul` reserved `nul` device artifact in `credential_provider/Makefile` `clean` target and hardened `scripts/build_release_bundle.py`.
- Configured GitHub Pages auto-enablement in `.github/workflows/pages.yml`.

## [v1.0.0] - 2026-12-02

### Added
- **Offline Biometric AI Engine** (`core_engine/`): WebRTC VAD, Vosk offline passphrase spotter, ECAPA-TDNN ONNX speaker embedding verifier, and spectral liveness anti-spoofing filter.
- **Windows Background Service & DPAPI Vault** (`service/`): `VoiceAuthService.exe` running under `NT AUTHORITY\LocalSystem`, 4-channel WASAPI Session 0 audio array capture, non-blocking Named Pipe IPC, `scripts/service_auth_worker.py`, and machine-bound DPAPI encryption (`CredentialVault.cs`).
- **Windows 11 Credential Provider COM DLL** (`credential_provider/`): V2 `ICredentialProviderSetUserArray` multi-user coexistence with Face/PIN/Password (`CREDENTIAL_PROVIDER_NO_DEFAULT`), STA UI marshaling, non-blocking overlapped pipe client, Session 1 chime prompts, and `CredPackAuthenticationBufferW` LSA logon submission.
- **Desktop Calibration Wizard** (`enrollment_app/`): CustomTkinter setup UI with real-time VU meter and multi-take cross-embedding averaging.
