# Windows 11 Offline Voice Authentication System

[![Release](https://img.shields.io/github/v/release/ithyaash3090/Voice-Authentication?label=Windows%2011%20Release)](https://github.com/ithyaash3090/Voice-Authentication/releases/latest)
[![Website](https://img.shields.io/badge/Website-Live%20Portal-0284c7)](https://ithyaash3090.github.io/Voice-Authentication/)
[![CI](https://img.shields.io/github/actions/workflow/status/ithyaash3090/Voice-Authentication/ci.yml?label=CI%20Build%20%26%20Tests)](https://github.com/ithyaash3090/Voice-Authentication/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Official Website & Download Portal:** https://ithyaash3090.github.io/Voice-Authentication/  
**Getting Started & Mic Guide:** https://ithyaash3090.github.io/Voice-Authentication/guide.html  
**Direct Windows 11 Installer (.exe):** [Download VoiceAuth-Setup.exe](https://github.com/ithyaash3090/Voice-Authentication/releases/latest/download/VoiceAuth-Setup.exe)  
**Portable Windows 11 Bundle (.zip):** [Download VoiceAuth-Win11-Setup.zip](https://github.com/ithyaash3090/Voice-Authentication/releases/latest/download/VoiceAuth-Win11-Setup.zip)

A local, offline voice biometrics authentication system designed for Windows 11 logon (Windows Hello style). It allows users to unlock their laptop or PC using a spoken passphrase and biometric speaker verification without requiring an internet connection or a dedicated GPU.

---

## Key Features

- **100% Offline and Private**: All speech recognition, voiceprint feature extraction, and biometric matching occur entirely on the local machine without cloud telemetry or remote dependencies.
- **Pure CPU Optimized**: Quantized INT8 ONNX models designed to execute swiftly on budget Intel (Core i3/Celeron) and AMD (Ryzen 3/Athlon) CPUs (< 150 MB RAM, < 500 ms latency).
- **Two-Factor Voice Biometrics**:
  1. *Passphrase Verification (What is said)*: Offline Vosk keyword spotting and phrase recognition.
  2. *Speaker Verification (Who said it)*: Deep neural voiceprint embedding (ECAPA-TDNN) with cosine similarity comparison against enrolled centroid profile.
  3. *Liveness and Anti-Replay Defense*: Spectral roll-off and phase jitter filter to prevent replay attacks from external phone/tablet/PC speakers.
  4. *Multi-Factor Lockout Policy*: Automatic fallback to Windows PIN or Password after 3 consecutive failed attempts.
- **Hardware-Backed Credential Security**: Encrypted Windows user secrets using Windows DPAPI (`CryptProtectData`) bound to physical hardware identity via machine-level entropy.
- **Windows Logon Integration**: Windows Credential Provider (V2) COM interface with `ICredentialProviderSetUserArray`, monochrome Fluent outline microphone icon, `CREDENTIAL_PROVIDER_NO_DEFAULT` coexistence alongside Face/PIN/Password, and `CredPackAuthenticationBufferW` LSA logon submission.

---

## Verified Performance Figures

All performance metrics verified on Windows 11 (64-bit, x86_64, CPU-only):

| Metric | Target Budget | Measured Performance | Status |
| :--- | :--- | :--- | :--- |
| **Cold Boot Startup Latency** | < 1.50 s | **1.28 s** (Service: 164 ms, Models: 1121 ms) | PASS |
| **Speaker Verification Latency (CPU)** | < 80 ms | **35.2 ms** (Median) | PASS |
| **Offline ASR Keyword Latency (CPU)** | < 250 ms | **21.6 ms** (Average) | PASS |
| **End-to-End Unlock Latency** | < 500 ms | **~280 ms** total pipeline | PASS |
| **False Acceptance Rate (FAR)** | < 1.00% | **0.00%** (Safety Margin: +0.1367) | PASS |
| **False Rejection Rate (FRR)** | < 5.00% | **3.33%** (Operational SNR >= 30 dB) | PASS |
| **Active Inference RAM Delta** | < 150 MB | **~105 MB** delta | PASS |
| **Named Pipe Connect Latency** | < 5.0 ms | **0.06 ms** (Median) | PASS |

---

## Architecture Overview

```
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
| 2. Passphrase Match (Vosk Offline ASR)                  |
| 3. Speaker Verification (ECAPA-TDNN 192-dim Vector)     |
| 4. Spectral Liveness & Anti-Replay Filter               |
+----------------------------+----------------------------+
                             | (Confidence > Threshold)
                             v
[ Decrypt Logon Token via Windows DPAPI (Hardware Entropy) ]
                             |
                             v
[ LSA Logon Package (MSV1_0_INTERACTIVE_LOGON) Unlocks Desktop ]
```

---

## Quick Setup and Deployment Guide (< 10 Minutes)

Follow these steps to deploy on a fresh Windows 11 installation:

### Step 1: Install Prerequisites
Ensure Python 3.10+ (64-bit) and MinGW-w64 (or MSVC) are installed on your system:
```powershell
pip install -r requirements.txt
pip install -r core_engine/requirements.txt
```

### Step 2: Download Pretrained Offline Models
Run the automated model downloader to retrieve quantized neural weights into `models/`:
```powershell
python download_models.py
```
To verify model integrity:
```powershell
python download_models.py --check
```

### Step 3: Enroll Your 5–6 Modulation Voiceprint Profile
Launch the unified desktop application (`python -m enrollment_app.app` or `VoiceAuth.exe`):
```powershell
python -m enrollment_app.app
```
Inside the **Enroll Voice** tab:
1. Select your microphone (all active `WASAPI`, `MME`, `DirectSound`, and `WDM-KS` input endpoints are listed) or click **Auto-Detect Mic**.
2. Click **Test Mic (2s)** to confirm clean audio capture before recording.
3. Record **5 guided takes** of your exact passphrase across varied vocal modulations (`Normal`, `Soft / Morning`, `Firm / Clear`, `Fast Cadence`, `Varied Pitch`), optionally append 6th+ variations via **Add Sample (+1)**, and click **Save Voiceprint** (`user_voiceprint.dat`).
4. Open **Password Vault** to store your Windows logon password using local hardware-bound DPAPI encryption, or use **One-Click Setup** to download models, start `VoiceAuthService`, and register the Lock Screen tile directly in the GUI.

### Step 4: Install the Windows Background Service
Open an **Administrator PowerShell** prompt:
```cmd
install_service.bat
```
This compiles `service\VoiceAuthService.exe` and registers it with the Windows Service Control Manager to start automatically on system boot under `NT AUTHORITY\LocalSystem`.

### Step 5: Register Lock Screen Credential Provider
In the same **Administrator** prompt:
```cmd
register_provider.bat
```
This registers `VoiceCredentialProvider.dll` with Windows 11 LogonUI under `CLSID {B8A4620A-82E5-4C3D-88F4-44F4E25518D0}`. The Voice Authentication tile is now active on your lock screen.

### Step 6: Test Authentication
Verify your setup using the standalone CLI verifier:
```powershell
python verify_voice.py
```
Or press `Win + L` to lock Windows and test unlocking directly from the lock screen.

---

## Management and Diagnostics

### Uninstallation
To remove the service and credential provider from Windows LogonUI:
```cmd
install_service.bat /uninstall
register_provider.bat /unregister
```

### Self-Test Suites
Execute individual test harnesses to verify system components:
```powershell
# Milestone 1 Four-Pillar Unified Health Check
python scripts/verify_milestone_1.py

# End-to-End FAR/FRR Noise Robustness Benchmark
python scripts/verify_e2e_integration.py

# Cold Boot Latency Benchmark
python scripts/benchmark_cold_boot.py

# Run Complete Repository Regression Test Suite
python -m unittest discover -s scripts -p "test_*.py"
python -m unittest discover -s service -p "test_*.py"
python -m unittest discover -s core_engine -p "test_*.py"
python -m unittest discover -s enrollment_app -p "test_*.py"
```

---

## Open Source & Documentation

- **Contributor Guide**: [CONTRIBUTING.md](CONTRIBUTING.md)
- **Contributor Portal**: https://ithyaash3090.github.io/Voice-Authentication/contribute.html
- **Security Policy**: [SECURITY.md](SECURITY.md)
- **Code of Conduct**: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- **Release History**: [CHANGELOG.md](CHANGELOG.md)

## Packaging Windows Installer Artifacts
Build the standalone windowed app (`VoiceAuth.exe`) and portable release archive (`VoiceAuth-Win11-Setup.zip` + `installer/VoiceAuth.iss`) locally:
```powershell
python scripts/build_desktop_exe.py
python scripts/build_release_bundle.py
```

## Quick One-Shot Setup (`install_win11.bat`)

Download [VoiceAuth-Setup.exe](https://github.com/ithyaash3090/Voice-Authentication/releases/latest/download/VoiceAuth-Setup.exe) or extract [VoiceAuth-Win11-Setup.zip](https://github.com/ithyaash3090/Voice-Authentication/releases/latest/download/VoiceAuth-Win11-Setup.zip), right-click `install_win11.bat`, and choose **Run as administrator** to install dependencies, download offline models, enroll your voiceprint, encrypt your password into DPAPI, and activate the lock-screen tile automatically.

## License

MIT License - see [LICENSE](LICENSE) for details.
