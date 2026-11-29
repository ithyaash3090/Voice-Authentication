# 14-Day Sprint Issue Tracker

This document defines the 14-day task backlog for developing and testing the offline Windows 11 Voice Authentication System.

---

## Work Division Overview

### Rohit (2.5 Phases)
- Phase 1: Biometric and AI Core Engine (ASR and ECAPA-TDNN ONNX Runtime)
- Phase 2: Windows Background Service and Session 0 Audio Capture
- Phase 5A: Anti-Spoofing and Spectral Liveness Detection

### Ithyaash (2.5 Phases)
- Phase 3: Windows Credential Provider DLL (Win32 COM, Lock Screen UI, and LSA Integration)
- Phase 4: Desktop Voice Enrollment and Sensitivity Calibration Wizard
- Phase 5B: Credential Vault, DPAPI Encryption, and System Security Hardening

---

## Week 1: Core Subsystems and Standalone Modules (Days 1 to 7)

### Days 1 and 2
- [x] **Issue 01: Audio Preprocessing and VAD Ingestion Pipeline**
  - Assignee: @rohitravi24
  - Branch: issue-01-audio-preprocessing
  - Directory: core_engine/audio_capture.py
  - Phase: Phase 1
  - Objectives:
    - Capture 16 kHz, 16-bit mono PCM microphone streams.
    - Implement WebRTC Voice Activity Detection (VAD) to isolate voice segments.
    - Strip leading and trailing silence.
  - Acceptance Criteria: Standalone script runs and writes clean PCM or WAV audio buffer without frame drops.

- [x] **Issue 02: Enrollment GUI Shell and Audio Device Selector**
  - Assignee: @ithyaash3090
  - Branch: issue-02-enrollment-gui
  - Directory: enrollment_app/app.py
  - Phase: Phase 4
  - Objectives:
    - Build desktop application shell using CustomTkinter.
    - Enumerate available recording endpoints using sounddevice.
    - Build real-time visual VU volume meter.
  - Acceptance Criteria: GUI launches, populates microphone choices, and displays responsive volume level when speaking.

---

### Days 3 and 4
- [x] **Issue 03: ECAPA-TDNN ONNX Speaker Verifier**
  - Assignee: @rohitravi24
  - Directory: core_engine/speaker_verifier.py
  - Phase: Phase 1
  - Objectives:
    - Load quantized INT8 ECAPA-TDNN ONNX model.
    - Extract 192-dimensional voiceprint embeddings from processed audio.
    - Calculate cosine similarity against stored reference embeddings.
  - Acceptance Criteria: Embedding extraction executes in under 80 ms on CPU; cosine similarity correctly distinguishes speakers.

- [x] **Issue 04: Offline Passphrase Recognition Engine**
  - Assignee: @rohitravi24
  - Directory: core_engine/phrase_recognizer.py
  - Phase: Phase 1
  - Objectives:
    - Integrate offline speech spotter (Sherpa-ONNX or Vosk).
    - Match user-spoken phrase against enrolled target text.
  - Acceptance Criteria: Spoken phrase matches offline with over 95 percent accuracy in under 250 ms.

- [x] **Issue 05: Multi-Take Voice Enrollment Wizard and Feature Averaging**
  - Assignee: @ithyaash3090
  - Directory: enrollment_app/enrollment_wizard.py
  - Phase: Phase 4
  - Objectives:
    - Guide user through repeating the chosen passphrase 3 to 5 times.
    - Validate consistency across takes by calculating cross-embedding cosine distance.
    - Average valid embeddings and serialize to user_voiceprint.dat.
  - Acceptance Criteria: Wizard rejects inconsistent takes and successfully exports structured voiceprint profile.

---

### Days 5 and 6
- [x] **Issue 06: Windows Background Service Daemon and Named Pipe Server**
  - Assignee: @rohitravi24
  - Directory: service/VoiceAuthService.cs
  - Phase: Phase 2
  - Objectives:
    - Build Windows Service running under NT AUTHORITY/LocalSystem.
    - Create Named Pipe IPC server (\\\\.\\pipe\\VoiceAuthPipe).
    - Implement command protocol for CMD:START_LISTEN and CMD:CANCEL.
  - Acceptance Criteria: Service starts automatically on boot and accepts client pipe connections within 5 ms.

- [x] **Issue 07: Session 0 Pre-Logon WASAPI Audio Ingestion**
  - Assignee: @rohitravi24
  - Directory: service/AudioSessionCapture.cs
  - Phase: Phase 2
  - Objectives:
    - Implement WASAPI loop to capture microphone streams before user login in Session 0.
    - Handle device disconnects and fallback endpoints.
  - Acceptance Criteria: Clean PCM stream captured in Session 0 environment without active user desktop.

- [x] **Issue 08: Windows Credential Provider COM Scaffolding and Tile Interface**
  - Assignee: @ithyaash3090
  - Directory: credential_provider/
  - Phase: Phase 3
  - Objectives:
    - Implement Win32 COM interfaces ICredentialProvider and ICredentialProviderCredential2.
    - Register DLL under CLSID in Windows Registry.
    - Construct custom logon tile with microphone icon and dynamic feedback text.
  - Acceptance Criteria: Custom Voice Recognition tile renders on Windows 11 lock screen and responds to selection.

---

### Day 7
- [x] **Issue 09: Milestone 1 Verification and Standalone Component Check**
  - Assignees: @ithyaash3090 and @rohitravi24
  - Objectives:
    - Verify AI engine inference runs standalone within resource budget.
    - Verify enrollment app generates valid voiceprint files.
    - Verify credential provider loads inside test container without memory leaks.
  - Acceptance Criteria: All Week 1 standalone components pass individual unit verification.

---

## Week 2: Integration, Security Hardening, and Field Testing (Days 8 to 14)

### Days 8 and 9
- [x] **Issue 10: Named Pipe Client and Credential Provider IPC Integration**
  - Assignee: @ithyaash3090
  - Directory: credential_provider/NamedPipeClient.cpp
  - Phase: Phase 3
  - Objectives:
    - Implement Named Pipe client inside C++ Credential Provider DLL.
    - Send CMD:START_LISTEN upon tile focus.
    - Handle asynchronous responses (STATUS:LISTENING, AUTH:SUCCESS, AUTH:FAILED).
    - Update lock screen status label smoothly during authentication steps.
  - Acceptance Criteria: Tile state updates dynamically based on pipe events from the background service.

- [x] **Issue 11: LSA Authentication Package and MSV1_0 Logon Submission**
  - Assignee: @ithyaash3090
  - Directory: credential_provider/VoiceCredential.cpp
  - Phase: Phase 3
  - Objectives:
    - Construct MSV1_0_INTERACTIVE_LOGON authentication package.
    - Submit serialized credentials to Local Security Authority (LSA).
    - Handle KERB_INTERACTIVE_UNLOCK_LOGON for workstation unlock.
  - Acceptance Criteria: Successful biometric match triggers LSA to unlock the desktop session.

---

### Days 10 and 11
- [ ] **Issue 12: Anti-Spoofing and Spectral Liveness Filter**
  - Assignee: @rohitravi24
  - Directory: core_engine/anti_spoofing.py
  - Phase: Phase 5A
  - Objectives:
    - Implement high-frequency roll-off and phase jitter analysis.
    - Filter replay attacks played back from mobile phone or desktop speakers.
  - Acceptance Criteria: Audio replays from external speakers return AUTH:FAILED:SPOOF_DETECTED.

- [x] **Issue 13: DPAPI Hardware Credential Encryption and Secure Storage**
  - Assignee: @ithyaash3090
  - Directory: service/CredentialVault.cs
  - Phase: Phase 5B
  - Objectives:
    - Encrypt Windows user secrets using Windows DPAPI (CryptProtectData).
    - Isolate cryptographic keys using machine-level local system entropy.
    - Decrypt payload strictly upon verified biometric match.
  - Acceptance Criteria: User secrets cannot be recovered in plaintext without biometric authentication approval.

- [x] **Issue 14: Multi-Factor Authentication Fallback and Lockout Policy**
  - Assignee: @ithyaash3090
  - Directory: credential_provider/VoiceCredentialProvider.cpp
  - Phase: Phase 5B
  - Objectives:
    - Track consecutive verification failures.
    - Enforce automatic lockout after 3 failed attempts, switching UI to standard Windows PIN or Password.
    - Expose sensitivity profile switching (Relaxed 0.70, Balanced 0.78, Strict 0.85).
  - Acceptance Criteria: Lockout triggers reliably after 3 failures; prevents brute-force audio attempts.

---

### Days 12 and 13
- [ ] **Issue 15: End-to-End System Integration and Noise Robustness Testing**
  - Assignees: @ithyaash3090 and @rohitravi24
  - Objectives:
    - Validate end-to-end pipeline from lock screen tile selection to desktop unlock.
    - Benchmark performance against ambient background noise and different microphones.
    - Conduct impostor rejection tests (unauthorized speakers speaking the target phrase).
  - Acceptance Criteria: False Acceptance Rate (FAR) under 1 percent; False Rejection Rate (FRR) under 5 percent.

---

### Day 14
- [ ] **Issue 16: Cold Boot Benchmark, Model Downloader, and Deployment Scripts**
  - Assignees: @ithyaash3090 and @rohitravi24
  - Objectives:
    - Ensure background service and ONNX models load in under 1.5 seconds from boot.
    - Finalize download_models.py to pull quantized weights from remote mirror.
    - Provide install_service.bat and register_provider.bat installation scripts.
    - Update documentation with setup instructions and performance figures.
  - Acceptance Criteria: Fresh Windows 11 installation completes setup and functions within 10 minutes.
