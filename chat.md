# Voice Authentication Project Discussion & Architecture Summary

## 📌 Repository Connection Details
- **Repository**: [ithyaash3090/Voice-Authentication](https://github.com/ithyaash3090/Voice-Authentication)
- **Local Directory**: `C:\Projects\Voice Authetication`
- **User / Collaborator**: `rohitravi24` (Push & Pull permissions granted)
- **Active Branch**: `main`

---

## 🌟 Project Overview
The **Windows 11 Offline Voice Authentication System** is a local biometric authentication mechanism designed like **Windows Hello**. It enables users to unlock their Windows 11 PC or laptop directly from the lock screen using a spoken passphrase and biometric speaker verification without requiring an internet connection or a dedicated GPU.

### Core Guarantees
- **100% Offline & Private:** All speech recognition, voiceprint feature extraction, and biometric matching occur entirely on the local machine. Zero cloud APIs or remote servers.
- **Pure CPU Optimized:** Optimized INT8 ONNX models designed to run smoothly on budget Intel (Core i3/Celeron) and AMD (Ryzen 3/Athlon) CPUs (< 150MB RAM, < 500ms latency).
- **Two-Factor Voice Biometrics:**
  1. **Passphrase Verification (What is said):** Real-time offline keyword spotting / ASR.
  2. **Speaker Verification (Who said it):** Deep neural voiceprint embedding (ECAPA-TDNN) with cosine similarity comparison.
  3. **Liveness / Anti-Replay Defense:** High-frequency spectral roll-off and phase jitter filter to reject recorded playback attacks (e.g., from a phone speaker).
- **Windows Logon Integration:** Windows Credential Provider (V2) COM interface registering a "Voice Recognition" tile directly on the Windows 11 lock screen.

---

## 💻 System Requirements

| Specification | Minimum | Recommended |
| :--- | :--- | :--- |
| **Operating System** | Windows 11 (64-bit, 21H2+) | Windows 11 (22H2 / 23H2+) |
| **Processor (Intel)**| Intel Core i3 (6th Gen+) / Celeron N4100+ | Intel Core i5 / i7 (8th Gen+) |
| **Processor (AMD)**  | AMD Ryzen 3 1200 / Athlon 3000G+ | AMD Ryzen 5 / 7 (3000+ Series) |
| **RAM**              | 4 GB | 8 GB+ |
| **RAM Footprint**    | ~80 MB – 150 MB during active inference | Peak < 200 MB |
| **Disk Space**       | ~250 MB | ~350 MB |
| **GPU**              | **None (Pure CPU Inference)** | N/A |
| **Audio**            | Standard built-in laptop mic or USB mic | Mic array with noise suppression |

---

## 🏗️ Step-by-Step Authentication Workflow

```
[ Lock Screen Tile ] ──(Named Pipe)──▶ [ Windows Service ] ──(WASAPI)──▶ [ Biometric Pipeline ] ──(DPAPI)──▶ [ Desktop Unlocks ]
```

### Step 1: System Boot & Service Initialization
- During system boot, the **Windows Background Service** starts automatically under `NT AUTHORITY\LocalSystem` before any user logs in.
- Preloads lightweight INT8 ONNX models into RAM (~100 MB in < 1.5s).
- Initializes WASAPI pre-logon microphone capture in standby mode.

### Step 2: Lock Screen Interaction
- Windows LogonUI loads the custom **Windows Credential Provider DLL** (`ICredentialProvider`).
- Renders a **"Voice Recognition"** tile on the Windows 11 lock screen.
- When the user selects or focuses on the tile, the Credential Provider sends `CMD:START_LISTEN` to the background service over a local **Named Pipe** (`\\.\pipe\VoiceAuthPipe`).

### Step 3: Audio Capture & 3-Tier Biometric Pipeline
Microphone captures audio at 16kHz mono and processes it through three validation tiers:
1. **Passphrase Verification (What is said):**
   - Offline speech recognition (**Sherpa-ONNX** or **Vosk**) checks if spoken words match the registered passphrase.
2. **Speaker Verification (Who said it):**
   - **ECAPA-TDNN** neural network extracts a 192-dimensional voice embedding vector.
   - Computes **Cosine Similarity** between the live vector and the stored template (`user_voiceprint.dat`).
3. **Liveness & Anti-Replay Defense:**
   - Evaluates high-frequency spectral roll-off and phase jitter to distinguish live voice from speaker playback.

### Step 4: Secure Unlock via DPAPI & Windows LSA
- If the phrase matches, similarity exceeds the threshold (e.g., $\ge 0.75$), and liveness verification passes:
  - Background service decrypts user logon credentials stored in hardware-backed **Windows DPAPI** (`CryptProtectData`).
  - Decrypted payload is passed back via the Named Pipe to the Credential Provider.
  - Credential Provider invokes Windows Local Security Authority (**LSA**) with `MSV1_0_INTERACTIVE_LOGON`.
  - Windows desktop unlocks straight to the user desktop without typing a password or PIN.
- If authentication fails 3 times, fallback to standard Windows PIN/Password is triggered.

---

## 👥 Team Work Division

| Team Member | Assigned Phases | Primary Work Directories |
| :--- | :--- | :--- |
| **Rohit (Member B)** | **Phase 1: Biometric & AI Core Engine**<br>**Phase 2: Windows Background Service & Audio Daemon**<br>**Phase 5: Security Hardening & Anti-Spoofing** | `core_engine/`<br>`service/` |
| **Ithyaash (Member A)** | **Phase 3: Windows Credential Provider (Lock Screen DLL)**<br>**Phase 4: User Voice Enrollment & Settings Desktop GUI** | `credential_provider/`<br>`enrollment_app/` |

---

## 🔌 Shared Interface Contract (IPC Protocol & File Formats)

### 1. Named Pipe IPC: `\\.\pipe\VoiceAuthPipe`
- **Commands sent to Service**:
  - `CMD:START_LISTEN`
  - `CMD:CANCEL`
  - `CMD:START_ENROLLMENT`
  - `CMD:STORE_CREDENTIAL:<USERNAME>:<BASE64_PASSWORD>`
- **Responses returned by Service**:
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
  "threshold": 0.75
}
```

---

## 📂 Repository Directory Layout

```
Voice-Authentication/
│
├── .gitignore
├── README.md
├── COLLABORATOR.md             <-- Architecture and collaboration specification
├── chat.md                     <-- Discussion, process breakdown, and architecture notes
│
├── core_engine/                <-- [ROHIT: Phases 1 & 5]
│   ├── requirements.txt
│   ├── audio_capture.py
│   ├── speaker_verifier.py
│   ├── phrase_recognizer.py
│   ├── anti_spoofing.py
│   ├── engine_pipeline.py
│   ├── test_biometrics.py
│   └── models/
│       └── download_models.py
│
├── service/                    <-- [ROHIT: Phase 2]
│   ├── VoiceAuthService.cs
│   ├── AudioSessionCapture.cs
│   ├── NamedPipeServer.cs
│   └── CredentialVault.cs
│
├── credential_provider/        <-- [ITHYAASH: Phase 3]
│   ├── VoiceCredentialProvider.cpp
│   ├── VoiceCredential.cpp
│   ├── NamedPipeClient.cpp
│   ├── dllmain.cpp
│   ├── VoiceCredentialProvider.def
│   └── resources/
│
└── enrollment_app/             <-- [ITHYAASH: Phase 4]
    ├── app.py
    ├── ui_theme.py
    ├── audio_meter.py
    ├── enrollment_wizard.py
    └── settings_panel.py
```
