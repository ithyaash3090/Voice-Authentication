# 14-Day Sprint Issue Tracker (2-Week Deliverable Plan)

This roadmap details the exact step-by-step issue backlog required to build, test, and ship the offline Windows 11 Voice Authentication System within a strict 2-week window.

---

## 👥 Assignee Index
- **Member A (`@ithyaash3090`)**: Windows Credential Provider DLL (C++ COM), Enrollment Desktop GUI, System Integration.
- **Member B (`@rohitravi24`)**: AI Core Engine (ASR + ECAPA-TDNN), Windows Background Service (WASAPI + Named Pipe), Security.

---

## 📅 Week 1: Core Subsystems & Isolated Testing (Days 1 – 7)

### Day 1 – Day 2: Audio Foundation & UI Scaffolding
- [ ] **Issue #01: Audio Preprocessing & VAD Ingestion Pipeline**
  - **Assignee**: `@rohitravi24`
  - **Directory**: `core_engine/audio_capture.py`
  - **Goal**: Read 16 kHz 16-bit mono PCM microphone streams. Integrate WebRTC VAD to isolate voice segments from background silence.
  - **Acceptance Criteria**: Pass test recording; output clean `.wav` or numpy buffer with leading/trailing silence trimmed.

- [ ] **Issue #02: Enrollment GUI Shell & Audio Device Selector**
  - **Assignee**: `@ithyaash3090`
  - **Directory**: `enrollment_app/`
  - **Goal**: Create the dark-mode desktop window (CustomTkinter/WPF). Add audio device dropdown, volume slider, and real-time live VU level meter.
  - **Acceptance Criteria**: App displays microphone input levels in real-time without UI freezing.

---

### Day 3 – Day 4: Biometric Matching & Enrollment Wizard
- [ ] **Issue #03: ECAPA-TDNN ONNX Speaker Embedding Extractor**
  - **Assignee**: `@rohitravi24`
  - **Directory**: `core_engine/speaker_verifier.py`
  - **Goal**: Download and run quantized INT8 ECAPA-TDNN ONNX model. Extract 192-dim vector from voice buffer; compute cosine similarity.
  - **Acceptance Criteria**: Run inference in < 80ms on CPU; return cosine similarity score between 0.0 and 1.0.

- [ ] **Issue #04: Offline Passphrase Recognition (Keyword Spotting)**
  - **Assignee**: `@rohitravi24`
  - **Directory**: `core_engine/phrase_recognizer.py`
  - **Goal**: Load Sherpa-ONNX / Vosk offline ASR. Verify user-spoken passphrase matches enrolled phrase string.
  - **Acceptance Criteria**: Match passphrase offline with > 95% accuracy in < 250ms on CPU.

- [ ] **Issue #05: Multi-Take Voice Enrollment & Voiceprint Serialization**
  - **Assignee**: `@ithyaash3090`
  - **Directory**: `enrollment_app/enrollment_wizard.py`
  - **Goal**: Wizard prompting the user to repeat phrase 3 to 5 times. Verify consistency between takes and save `user_voiceprint.dat`.
  - **Acceptance Criteria**: Output structured JSON/binary containing averaged embedding vector and user credentials.

---

### Day 5 – Day 6: Windows Service Daemon & Lock Screen COM Shell
- [ ] **Issue #06: Windows Background Service & Named Pipe Server**
  - **Assignee**: `@rohitravi24`
  - **Directory**: `service/`
  - **Goal**: Win32 / C# service running under `LocalSystem`. Setup IPC Named Pipe `\\.\pipe\VoiceAuthPipe` supporting commands `CMD:START_LISTEN` and `CMD:CANCEL`.
  - **Acceptance Criteria**: Service starts, accepts pipe client connection, and returns status ping within 5ms.

- [ ] **Issue #07: Windows 11 Credential Provider COM Scaffolding**
  - **Assignee**: `@ithyaash3090`
  - **Directory**: `credential_provider/`
  - **Goal**: Implement Win32 COM interfaces `ICredentialProvider` and `ICredentialProviderCredential2`. Register custom DLL under `CLSID`.
  - **Acceptance Criteria**: Custom "Voice Recognition" tile appears on Windows 11 lock screen with icon and label.

---

### Day 7: Week 1 Integration Milestone
- [ ] **Issue #08: Milestone 1 Component Review & Integration Checkpoint**
  - **Assignees**: `@ithyaash3090` & `@rohitravi24`
  - **Goal**: Joint review: verify AI engine runs stand-alone, GUI records voiceprints properly, and Credential Provider DLL loads without crash in test harness.
  - **Acceptance Criteria**: All Week 1 modules pass isolated unit tests.

---

## 📅 Week 2: Integration, Security & Field Testing (Days 8 – 14)

### Day 8 – Day 9: IPC Plumbing & Windows DPAPI Vault
- [ ] **Issue #09: Named Pipe Client-Server IPC Integration**
  - **Assignees**: `@ithyaash3090` & `@rohitravi24`
  - **Goal**: Connect Credential Provider DLL to Windows Service. Tile click triggers `CMD:START_LISTEN`; service executes biometric pipeline and returns `AUTH:SUCCESS` or `AUTH:FAILED`.
  - **Acceptance Criteria**: Lock screen tile displays real-time status transitions (`Listening...`, `Verifying...`, `Matched`).

- [ ] **Issue #10: Secure Credential Custody with Windows DPAPI & LSA**
  - **Assignee**: `@rohitravi24` (Service vault) & `@ithyaash3090` (LSA package)
  - **Goal**: Encrypt Windows user password with DPAPI (`CryptProtectData`). Upon `AUTH:SUCCESS`, provide credentials to LSA via `MSV1_0_INTERACTIVE_LOGON`.
  - **Acceptance Criteria**: Test machine automatically unlocks to desktop upon valid spoken passphrase.

---

### Day 10 – Day 11: Anti-Spoofing & Security Policy
- [ ] **Issue #11: Anti-Replay Spectral Liveness Filter**
  - **Assignee**: `@rohitravi24`
  - **Directory**: `core_engine/anti_spoofing.py`
  - **Goal**: Add spectral roll-off and high-frequency jitter analysis to reject playback recordings from phone or desktop speakers.
  - **Acceptance Criteria**: Replay of recorded voice on phone speaker triggers `AUTH:FAILED:SPOOF_DETECTED`.

- [ ] **Issue #12: Sensitivity Presets & 3-Attempt Lockout Mechanism**
  - **Assignee**: `@ithyaash3090`
  - **Goal**: Add sensitivity presets (Relaxed: 0.70, Balanced: 0.78, Strict: 0.85). Implement fallback to Windows PIN/Password after 3 failed voice attempts.
  - **Acceptance Criteria**: Lockout enforces PIN/Password prompt after 3 failures; prevents brute-force audio attempts.

---

### Day 12 – Day 13: End-to-End Field Testing & Calibration
- [ ] **Issue #13: Live Hardware Testing & Environmental Calibration**
  - **Assignees**: `@ithyaash3090` & `@rohitravi24`
  - **Goal**: Test authentication across diverse conditions:
    1. Quiet room vs. background fan/typing noise.
    2. Built-in laptop microphone vs. USB headset.
    3. Impostor voice rejection testing (different speakers saying the same phrase).
  - **Acceptance Criteria**: False Acceptance Rate (FAR) < 1%, False Rejection Rate (FRR) < 5%.

---

### Day 14: Polishing, Packaging & Open-Source Release
- [ ] **Issue #14: Automated Model Downloader & Final Release Checklist**
  - **Assignees**: `@ithyaash3090` & `@rohitravi24`
  - **Goal**:
    - Finalize `download_models.py` to pull INT8 ONNX weights from release mirror.
    - Write installation script (`install_service.bat` / `register_provider.bat`).
    - Update `README.md` with demonstration GIF/video, test metrics, and quickstart commands.
  - **Acceptance Criteria**: Clean clone on a fresh Windows 11 machine can install and run within 10 minutes.
