# Changelog

All notable changes to the **Windows 11 Offline Voice Authentication System** are documented in this file.

## [Unreleased] - v3.0 Release Preparation Checklist

> Note: Prepared on `main` ahead of `@rohitravi24`'s remaining Lock Screen & QA issues (`#134`–`#137`). Release tag/publish stays paused until approved.

### Added
- **Multi-Modulation 5–6 Take Enrollment & Scoring** (`enrollment_app/enrollment_wizard.py`, `core_engine/speaker_verifier.py`): Guided 5-take modulation workflow (`Normal Voice`, `Soft / Morning`, `Firm / Clear`, `Fast Cadence`, `Varied Pitch`) + `Add Sample (+1)` for 6th+ variations, owner-only `>= 0.52` cross-modulation gate, top-k/centroid multi-template scoring, strict `>= 0.82` exact passphrase gate, and live `user_voiceprint.dat` hot-reload in `scripts/service_auth_worker.py`.
- **All-Device Mic Enumeration, Pre-Test & Auto-Detection** (`enrollment_app/app.py`, `enrollment_app/mic_tester.py`, `enrollment_app/mic_config.py`): Lists all `WASAPI`, `MME`, `DirectSound`, and `WDM-KS` input microphones, adds mandatory 2s `Test Mic (2s)` VU verification, adds multi-channel downmix and native sample-rate + MME fallback audio capture, persists the tested microphone across app tabs, and adds one-click `Auto-Detect Mic`.
- **In-App Controls & Windows Desktop Installer** (`enrollment_app/settings_view.py`, `scripts/build_desktop_exe.py`, `installer/VoiceAuth.iss`, `.github/workflows/release.yml`): Added live `Repair & Settings` service restart, lock screen toggle, diagnostics, and clean uninstall controls alongside `VoiceAuth.exe` & `VoiceAuth-Setup.exe` packaging.
- **Refurbished Product Website & Customer Guide** (`docs/index.html`, `docs/styles.css`, `docs/app.js`, `docs/guide.html`): Native Windows dark software layout, direct `.exe` / `.zip` binary downloads with zero repo redirects, and plain-English Getting Started + Microphone & Lock Screen troubleshooting FAQ.

### Release Checklist (Before Tagging Next Version)
- [x] Website refurbish, direct download flow, customer guide & docs sync (`#131`, `#132`, `#133`, `#138`)
- [ ] Complete Lock Screen audio sync, telemetry, grammar precision & final QA (`#134`, `#135`, `#136`, `#137`)
- [ ] Run full test suite + `scripts/verify_release_deployment.py` on `main` and create release tag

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
