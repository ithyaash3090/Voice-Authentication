# Project Collaboration Guide and Architecture Contract

## Project Overview
Offline Voice Authentication System for Windows 11 (Windows Hello style). Allows users to unlock their Windows machine from the lock screen using a spoken passphrase and biometric speaker verification without internet or a dedicated GPU.

- GitHub Repository: https://github.com/ithyaash3090/Voice-Authentication
- Target OS: Windows 11 (64-bit, x86_64, Intel Core and AMD Ryzen)
- Resource Budget: CPU-only inference, < 150 MB RAM, < 500 ms latency
- License: MIT License (100% Free and Open Source)

---

## Team Work Division

| Team Member | Assigned Phases (2.5 Phases Each) | Primary Work Directories |
| :--- | :--- | :--- |
| **Rohit (Member B)** | **Phase 1: Biometric and AI Core Engine**<br>**Phase 2: Windows Background Service and Audio Ingestion**<br>**Phase 5A: Anti-Spoofing and Spectral Liveness** | `core_engine/`<br>`service/` (Service and Capture) |
| **Ithyaash (Member A)** | **Phase 3: Windows Credential Provider (Lock Screen COM DLL)**<br>**Phase 4: User Voice Enrollment and Calibration GUI**<br>**Phase 5B: Credential Vault, DPAPI Security and Lockout Policy** | `credential_provider/`<br>`enrollment_app/`<br>`service/` (Vault) |

Collaboration Rule: Keep all work inside your designated directories to avoid merge conflicts.

---

## System Lifecycle and Restart Behavior

```
[ Power On / Restart Machine ]
              |
              v (Windows Kernel Boots)
[ 1. Windows Background Service Starts Automatically ]
     - Configured as StartupType: Automatic (LocalSystem)
     - Loads offline ONNX models into RAM (~100 MB) in < 1.5s
     - Initializes WASAPI microphone capture in standby mode
              |
              v (Windows Lock Screen appears)
[ 2. Windows LogonUI loads Custom Credential Provider DLL ]
     - Renders "Voice Recognition" tile on the lock screen
     - User selects tile -> Credential Provider sends CMD:START_LISTEN via Named Pipe
              |
              v (User speaks passphrase)
[ 3. Biometric Pipeline Verifies Voice and Passphrase ]
     - WebRTC VAD isolates voice frames
     - Offline ASR verifies spoken passphrase
     - ECAPA-TDNN computes 192-dim voice embedding vector
     - Cosine similarity checked against user_voiceprint.dat
     - Spectral liveness filter rejects replay attacks
              |
              v (Confidence > Threshold)
[ 4. Service Decrypts Logon Token via DPAPI ]
     - Returns encrypted logon payload to Credential Provider
     - Credential Provider calls Windows LSA with MSV1_0_INTERACTIVE_LOGON
     - Desktop unlocks directly to Home Screen
```

---

## Technical Stack Details

### Rohit Components:
1. **Biometric and AI Core Engine (`core_engine/`)**:
   - Speaker Verification: Pretrained ECAPA-TDNN or 3D-Speaker quantized to INT8 ONNX (~20 MB) producing 192-dim voice embeddings.
   - Passphrase Recognition: Sherpa-ONNX (Zipformer / Whisper-tiny INT8) or Vosk offline ASR.
   - Audio Processing: 16 kHz mono, WebRTC VAD, bandpass filter (80 Hz - 7.5 kHz).
   - Runtime: ONNX Runtime (CPU Execution Provider) with AVX2 acceleration.
2. **Windows Background Service (`service/`)**:
   - Daemon: C# (.NET 8 Native AOT) or C++ Win32 Service running under `NT AUTHORITY\LocalSystem`.
   - Audio in Session 0: Direct WASAPI pre-logon microphone capture.
   - IPC Server: Local Named Pipe Server (`\\.\pipe\VoiceAuthPipe`).
3. **Anti-Spoofing Filter (`core_engine/anti_spoofing.py`)**:
   - Spectral roll-off and phase jitter filter to distinguish live voice from speaker playback.

### Ithyaash Components:
1. **Windows Credential Provider (`credential_provider/`)**:
   - Framework: C++ Win32 COM API (`ICredentialProvider`, `ICredentialProviderCredential2`).
   - Lock Screen UI: Custom Voice Recognition tile, status string transitions, error messaging.
   - Logon Submission: Windows Local Security Authority (`LSA`) with `MSV1_0_INTERACTIVE_LOGON` and unlock support.
   - IPC Client: Named pipe client communicating with `\\.\pipe\VoiceAuthPipe`.
2. **User Enrollment and Calibration App (`enrollment_app/`)**:
   - GUI: Python CustomTkinter desktop application.
   - Features: Microphone test and volume calibration, 3 to 5 sample recording wizard, passphrase selection, sensitivity profiles.
3. **System Security and Credential Vault (`service/CredentialVault.cs`)**:
   - Credential Vault: Windows DPAPI (`CryptProtectData`) hardware-backed encryption with system-level entropy.
   - Failure Fallback: Multi-factor fallback enforcing Windows PIN/Password prompt after 3 failed attempts.

---

## Shared Interface Contract (IPC Protocol and File Formats)

### 1. Named Pipe IPC: `\\.\pipe\VoiceAuthPipe`
- Commands sent to Service:
  - `CMD:START_LISTEN`
  - `CMD:CANCEL`
  - `CMD:START_ENROLLMENT`
  - `CMD:STORE_CREDENTIAL:<USERNAME>:<BASE64_PASSWORD>`
- Responses returned by Service:
  - `STATUS:READY`
  - `STATUS:LISTENING`
  - `STATUS:PROCESSING`
  - `AUTH:SUCCESS:<ENCRYPTED_PAYLOAD>`
  - `AUTH:FAILED:SPEAKER_MISMATCH:<SIMILARITY_SCORE>`
  - `AUTH:FAILED:PHRASE_MISMATCH`
  - `AUTH:FAILED:SPOOF_DETECTED`

### 2. Voiceprint File: `user_voiceprint.dat`
```json
{
  "username": "ithyaash",
  "passphrase": "open my computer",
  "embedding": [0.0421, -0.0182, 0.1294],
  "threshold": 0.78
}
```

---

## Repository Directory Layout

```
Voice-Authentication/
|
|-- .gitignore
|-- LICENSE
|-- README.md
|-- COLLABORATOR.md
|-- ISSUES.md
|
|-- core_engine/                <-- [ROHIT: Phase 1 & Phase 5A]
|   |-- requirements.txt
|   |-- audio_capture.py
|   |-- speaker_verifier.py
|   |-- phrase_recognizer.py
|   |-- anti_spoofing.py
|   |-- engine_pipeline.py
|   |-- test_biometrics.py
|   `-- models/
|       `-- download_models.py
|
|-- service/                    <-- [ROHIT: Phase 2 | ITHYAASH: Phase 5B Vault]
|   |-- VoiceAuthService.cs
|   |-- AudioSessionCapture.cs
|   |-- NamedPipeServer.cs
|   `-- CredentialVault.cs
|
|-- credential_provider/        <-- [ITHYAASH: Phase 3]
|   |-- VoiceCredentialProvider.cpp
|   |-- VoiceCredential.cpp
|   |-- NamedPipeClient.cpp
|   |-- dllmain.cpp
|   |-- VoiceCredentialProvider.def
|   `-- resources/
|
`-- enrollment_app/             <-- [ITHYAASH: Phase 4]
    |-- app.py
    |-- ui_theme.py
    |-- audio_meter.py
    |-- enrollment_wizard.py
    `-- settings_panel.py
```

---

## Git Workflow (Issue-Based Branching)

Each task is developed in its own dedicated issue branch:

```bash
# Example for Rohit working on Issue 01:
git checkout main
git pull origin main
git checkout -b issue-01-audio-preprocessing

# Example for Ithyaash working on Issue 02:
git checkout main
git pull origin main
git checkout -b issue-02-enrollment-gui

# Commit and push:
git add .
git commit -m "Implement Issue 02: desktop GUI shell and audio device meter"
git push -u origin <branch-name>
```
