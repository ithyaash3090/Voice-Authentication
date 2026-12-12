# Windows 11 Offline Voice Authentication System

[![Release](https://img.shields.io/badge/Windows%2011%20Release-v3.0.1-0284c7)](https://github.com/ithyaash3090/Voice-Authentication/releases/latest)
[![Website](https://img.shields.io/badge/Website-Live%20Portal-0284c7)](https://ithyaash3090.github.io/Voice-Authentication/)
[![Platform](https://img.shields.io/badge/Platform-Windows%2011%20x64-0078D4)](https://github.com/ithyaash3090/Voice-Authentication/releases/latest)
[![CI Build & Tests](https://github.com/ithyaash3090/Voice-Authentication/actions/workflows/ci.yml/badge.svg)](https://github.com/ithyaash3090/Voice-Authentication/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

An offline, local-first biometric voice authentication system built for **Windows 11 (x64)** lock screen logon (`Win + L`). It verifies both **what you say** (offline Vosk passphrase spotting) and **who you are** (ECAPA-TDNN ONNX speaker embedding + spectral liveness anti-spoofing) entirely on your CPU with no cloud calls or GPU required.

---

## Website, Downloads & Documentation Links

| Resource | Link | Description |
| :--- | :--- | :--- |
| **Product & Download Portal** | https://ithyaash3090.github.io/Voice-Authentication/ | Interactive portal (`docs/index.html`) with live lock-screen preview, light/dark theme toggle, and Windows 11 x64 downloads |
| **Getting Started & Mic Guide** | https://ithyaash3090.github.io/Voice-Authentication/guide.html | Step-by-step installation, microphone pre-testing, 5–6 vocal modulation tips, and SmartScreen notes |
| **Contributor Portal** | https://ithyaash3090.github.io/Voice-Authentication/contribute.html | Open issues tracker, governance docs, and PR submission guide (`CONTRIBUTING.md`, `SECURITY.md`) |
| **Installer (`v3.0.1` Latest)** | [Download VoiceAuth-Setup.exe](https://github.com/ithyaash3090/Voice-Authentication/releases/latest/download/VoiceAuth-Setup.exe) | Single-file Windows 11 x64 GUI installer with embedded runtime payload |
| **Portable Bundle (`v3.0.1` Latest)** | [Download VoiceAuth-Win11-Setup.zip](https://github.com/ithyaash3090/Voice-Authentication/releases/latest/download/VoiceAuth-Win11-Setup.zip) | Clean archive containing `VoiceAuth-Setup.exe` and quick-start `README.md` |
| **SHA-256 Checksums** | [SHA256SUMS.txt](https://github.com/ithyaash3090/Voice-Authentication/releases/latest/download/SHA256SUMS.txt) | Verification hashes for published Windows 11 release assets |
| **All Releases & Archive** | [GitHub Releases](https://github.com/ithyaash3090/Voice-Authentication/releases) | Version archive covering `v3.0.1`, `v3.0.0`, `v2.0.1`, and `v2.0.0` |

> **SmartScreen / Chrome Notice (Unsigned Open-Source Builds):** If Chrome warns on raw `.exe` downloads, download **Portable ZIP** (`VoiceAuth-Win11-Setup.zip`) and verify hashes against `SHA256SUMS.txt`. When Windows Defender SmartScreen displays *Windows protected your PC*, click **More info -> Run anyway**.

### Preview the Website Locally
To serve the portal (`docs/`) alongside live local build artifacts from `dist/` at `http://127.0.0.1:8765/index.html`:
```powershell
python scripts/serve_portal.py 8765
```

---

## Repository Directory Structure

```text
Voice Authentication/
|-- core_engine/                  # Offline biometric AI & audio pipeline (Python + ONNX/Vosk)
|   |-- audio_capture.py          # Audio device enumeration, multi-channel downmix & WebRTC VAD
|   |-- phrase_recognizer.py      # Offline Vosk keyword spotter & passphrase matcher (>= 0.65)
|   |-- speaker_verifier.py       # 192-dim ECAPA-TDNN ONNX embedding & 0.46 Lock Screen verification gate
|   |-- anti_spoofing.py          # Spectral roll-off & phase jitter replay/liveness filter
|   `-- test_*.py                 # Unit tests for audio, ASR, speaker verification & anti-spoofing
|-- credential_provider/          # Windows 11 C++ COM LogonUI Credential Provider V2
|   |-- VoiceCredentialProvider.* # ICredentialProviderSetUserArray & provider enumeration
|   |-- VoiceCredential.*         # Fluent 128x128 monochrome glyph, tile UI & CredPack LSA unlock
|   |-- NamedPipeClient.*         # Non-blocking overlapped client for \\.\pipe\VoiceAuthPipe
|   |-- test_credential_provider.cpp # Standalone COM & icon validation harness
|   |-- register.reg & Makefile   # MinGW-w64 UCRT64 build config & Win11 registry template
|-- service/                      # Windows Background Service & DPAPI Vault (C# .NET Framework 4.x)
|   |-- VoiceAuthService.cs       # LocalSystem daemon orchestrating Session 0 auth pipeline
|   |-- AudioSessionCapture.cs    # Session 0 WASAPI multi-channel array capture
|   |-- CredentialVault.cs        # Windows DPAPI hardware-bound encrypted logon secret vault
|   |-- NamedPipeServer.cs        # Authenticated ACL pipe server for LogonUI communication
|   |-- build.bat                 # Compiles service\VoiceAuthService.exe
|   `-- test_*.py / VaultTestRunner.cs # Pipe, capture & DPAPI vault tests
|-- enrollment_app/               # Windows Desktop GUI App (CustomTkinter + Win32 Tray Icon)
|   |-- app.py                    # Main Fluent tabbed desktop application shell
|   |-- tray_icon.py              # Zero-dependency Win32 Shell_NotifyIcon system tray integration
|   |-- enrollment_wizard.py      # 5-6 modulation take recorder, Test Mic (2s) & Auto-Detect Mic
|   |-- setup_wizard.py           # In-app One-Click Setup (models, service & COM registration)
|   |-- security_view.py          # DPAPI Password Vault UI
|   |-- settings_view.py          # Repair, uninstall & service status controls
|   |-- mic_tester.py / mic_config.py # Audio input probe & persisted device configuration
|   |-- app_updater.py / theme.py # Version checks & Fluent dark/light theme palette
|   `-- test_*.py                 # GUI, tray icon, mic, vault & modulation regression suites
|-- installer/                    # Windows 11 Setup Packaging
|   |-- VoiceAuthSetup.cs         # C# standalone GUI installer embedding compressed runtime payload
|   `-- VoiceAuth.iss             # Inno Setup script for VoiceAuth-Setup.exe & Desktop shortcuts
|-- docs/                         # Official Website hosted on GitHub Pages (main branch /docs)
|   |-- index.html                # Landing portal, download hub, 3-version table & live preview
|   |-- guide.html                # Customer setup, microphone selection & troubleshooting guide
|   |-- contribute.html           # Governance, repository structure & contributor guide
|   |-- styles.css & app.js       # Theme switch, physics lamp cord, live demo loop & GitHub sync
|   `-- robots.txt & sitemap.xml  # Search engine indexing metadata
|-- scripts/                      # Diagnostics, QA verification, release bundling & portal server
|   |-- service_auth_worker.py    # Session 0 biometric worker invoked by VoiceAuthService
|   |-- silent_setup.py           # CLI automated setup orchestrator
|   |-- store_credential.py       # CLI helper for storing DPAPI-encrypted logon credentials
|   |-- build_desktop_exe.py      # PyInstaller --windowed packager & Fluent .ico generator
|   |-- build_release_bundle.py   # Builds VoiceAuth-Setup.exe, clean ZIP & SHA256SUMS.txt
|   |-- serve_portal.py           # Local portal preview server with HTTP HEAD & Range support
|   |-- lockscreen_diagnostics.py # Lock screen pre-flight & stage latency benchmark
|   |-- verify_*.py / test_*.py   # E2E integration, release QA & Milestone 1 checks
|-- models/                       # Local offline AI model weights (populated via download_models.py)
|-- dist/                         # Locally built release installers & checksums (git-ignored/local)
|-- .github/                      # GitHub workflows, CODEOWNERS & Issue/PR templates
|   |-- CODEOWNERS                # Repository owners review rules (@ithyaash3090 @rohitravi24)
|   |-- workflows/ci.yml          # Automated Windows C++, C#, Python & Release QA CI pipeline
|   |-- workflows/release.yml     # Tag-triggered release builder, signer & GitHub Release uploader
|   `-- ISSUE_TEMPLATE/           # Bug report & feature request templates
|-- VERSION                       # Current release tag version (3.0.1)
|-- download_models.py            # Offline model downloader & SHA-256 verifier
|-- verify_voice.py               # Standalone CLI voice verification test utility
|-- install_win11.bat             # One-shot Administrator setup script
|-- install_service.bat           # Compiles & installs VoiceAuthService under LocalSystem
|-- register_provider.bat         # Registers VoiceCredentialProvider.dll with LogonUI
`-- CONTRIBUTING.md / SECURITY.md / CODE_OF_CONDUCT.md / CHANGELOG.md / LICENSE
```

---

## Key Features

- **100% Offline and Private**: All ASR decoding, voiceprint extraction, and speaker matching run locally on Windows 11 x64 CPU hardware (`< 150 MB` active delta, `~28.6 MB` idle background RAM).
- **Tone-Drift Resilient Biometric Threshold**: Uses a **0.46** ECAPA-TDNN Lock Screen cosine similarity gate alongside a **>= 0.65** offline Vosk exact-passphrase gate and spectral liveness anti-spoofing (`>= 0.25`) so natural 6-7h voice tone changes unlock reliably.
- **5–6 Vocal Modulation Enrollment**: Guided takes (`Normal`, `Soft / Morning`, `Firm / Clear`, `Fast Cadence`, `Varied Pitch`, plus optional **Add Sample (+1)** takes) with passphrase locking mid-enrollment, retry-on-current-take handling, mandatory **Test Mic (2s)**, and **Auto-Detect Mic** across `WASAPI`, `MME`, `DirectSound`, and `WDM-KS` devices.
- **G-Helper Style Administrator Tray App**: Zero-dependency Win32 system tray app ([enrollment_app/tray_icon.py](enrollment_app/tray_icon.py), [enrollment_app/app.py](enrollment_app/app.py)) that launches directly into the tray near Wi-Fi/Clock without taskbar clutter, automatically elevates to Administrator once on startup, enforces a single running instance, and reveals contextual **Next** buttons after One-Click Setup, Voice Enrollment, and Password Vault completion.
- **Hardware-Bound DPAPI Vault**: Stores Windows logon credentials encrypted via `CryptProtectData` bound to local machine entropy.
- **Native Windows 11 Lock Screen Tile**: C++ V2 Credential Provider (`ICredentialProviderSetUserArray`, monochrome Fluent outline microphone glyph, `CREDENTIAL_PROVIDER_NO_DEFAULT` coexistence beside Windows Hello Face, PIN, and Password, plus `CredPackAuthenticationBufferW` LSA logon submission).

---

## Architecture Overview

```text
[ Windows 11 Lock Screen (LogonUI) ]
                 |
   (Selects "Voice Authentication" Tile)
                 v
[ Windows Credential Provider DLL (C++ COM) ]
                 | (\\.\pipe\VoiceAuthPipe IPC)
                 v
[ Windows Background Service Daemon (LocalSystem) ]
                 | (Session 0 WASAPI Ingestion)
                 v
+---------------------------------------------------------+
|              Offline Local Biometric Pipeline           |
| 1. VAD & Silence Trimming (WebRTC VAD)                  |
| 2. Passphrase Match (Vosk Offline ASR >= 0.65)          |
| 3. Speaker Verification (ECAPA-TDNN 192-dim >= 0.46)    |
| 4. Spectral Liveness & Anti-Replay Filter               |
+----------------------------+----------------------------+
                             | (All Gates Passed)
                             v
[ Decrypt Logon Token via Windows DPAPI (Hardware Entropy) ]
                             |
                             v
[ LSA Logon Package (MSV1_0_INTERACTIVE_LOGON) Unlocks Desktop ]
```

---

## Verified Performance Benchmarks

Measured on Windows 11 (64-bit x64, CPU-only):

| Metric | Target Budget | Measured Performance | Status |
| :--- | :--- | :--- | :--- |
| **Cold Boot Startup Latency** | < 1.50 s | **1.28 s** (Service: 164 ms, Models: 1121 ms) | PASS |
| **Speaker Verification Latency (CPU)** | < 80 ms | **35.2 ms** (Median) | PASS |
| **Offline ASR Keyword Latency (CPU)** | < 250 ms | **21.6 ms** (Average) | PASS |
| **End-to-End Unlock Latency** | < 500 ms | **~280 ms** total pipeline | PASS |
| **False Acceptance Rate (FAR)** | < 1.00% | **0.00%** (49 impostor profiles) | PASS |
| **False Rejection Rate (FRR)** | < 5.00% | **2.22% – 3.33%** (Operational SNR >= 30 dB) | PASS |
| **Active Inference RAM Delta** | < 150 MB | **~105 MB** active delta (**28.6 MB** idle) | PASS |
| **Named Pipe Connect Latency** | < 5.0 ms | **0.06 ms** (Median) | PASS |

---

## Developer Setup & Deployment (From Source)

### 1. Install Prerequisites (Windows 11 x64)
Ensure Python 3.10+ (64-bit) and MinGW-w64 UCRT64 (or MSVC) are installed:
```powershell
pip install -r requirements.txt
pip install -r core_engine/requirements.txt
```

### 2. Download & Verify Offline AI Models
```powershell
python download_models.py
python download_models.py --check
```

### 3. Enroll Voiceprint & Store Vault Password
Launch the desktop app:
```powershell
python -m enrollment_app.app
```
Inside the app:
1. Open **Enroll Voice**, choose your microphone (or click **Auto-Detect Mic**), click **Test Mic (2s)**, record 5–6 takes of your passphrase, and click **Save Voiceprint**.
2. Open **Password Vault** to store your Windows account password locally via DPAPI.
3. Open **One-Click Setup** (or run the batch scripts below as Administrator) to configure the background service and lock screen provider.

### 4. Register Windows Service & Lock Screen Provider (Administrator)
In an **Administrator** command prompt:
```cmd
install_service.bat
register_provider.bat
```
Or run the combined setup script as Administrator:
```cmd
install_win11.bat
```

### 5. Verify & Uninstall
```powershell
# Standalone CLI microphone verification
python verify_voice.py
```
To cleanly unregister the lock screen tile and remove the Windows service:
```cmd
install_service.bat /uninstall
register_provider.bat /unregister
```

---

## Packaging & Test Suites

```powershell
# Build standalone GUI app (VoiceAuth.exe) & Windows 11 installer ZIP + SHA256SUMS.txt
python scripts/build_desktop_exe.py
python scripts/build_release_bundle.py

# Release & web portal end-to-end QA suite
python scripts/verify_release_deployment.py

# Milestone & FAR/FRR benchmarks
python scripts/verify_milestone_1.py
python scripts/verify_e2e_integration.py
python scripts/benchmark_cold_boot.py

# Unit test suites
python -m unittest discover -s core_engine -p "test_*.py"
python -m unittest discover -s enrollment_app -p "test_*.py"
python -m unittest discover -s service -p "test_*.py"
python -m unittest discover -s scripts -p "test_*.py"
```

---

## Governance & License

- **Repository Owners (`.github/CODEOWNERS`)**: `@ithyaash3090`, `@rohitravi24`
- **Contributor Guide**: [CONTRIBUTING.md](CONTRIBUTING.md)
- **Security Policy**: [SECURITY.md](SECURITY.md)
- **Code of Conduct**: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- **Changelog**: [CHANGELOG.md](CHANGELOG.md)
- **License**: MIT License — see [LICENSE](LICENSE).
