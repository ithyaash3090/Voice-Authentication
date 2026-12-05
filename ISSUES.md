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
- [x] **Issue 12: Anti-Spoofing and Spectral Liveness Filter**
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
- [x] **Issue 15: End-to-End System Integration and Noise Robustness Testing**
  - Assignees: @ithyaash3090 and @rohitravi24
  - Objectives:
    - Validate end-to-end pipeline from lock screen tile selection to desktop unlock.
    - Benchmark performance against ambient background noise and different microphones.
    - Conduct impostor rejection tests (unauthorized speakers speaking the target phrase).
  - Acceptance Criteria: False Acceptance Rate (FAR) under 1 percent; False Rejection Rate (FRR) under 5 percent.

---

### Day 14
- [x] **Issue 16: Cold Boot Benchmark, Model Downloader, and Deployment Scripts**
  - Assignees: @ithyaash3090 and @rohitravi24
  - Objectives:
    - Ensure background service and ONNX models load in under 1.5 seconds from boot.
    - Finalize download_models.py to pull quantized weights from remote mirror.
    - Provide install_service.bat and register_provider.bat installation scripts.
    - Update documentation with setup instructions and performance figures.
  - Acceptance Criteria: Fresh Windows 11 installation completes setup and functions within 10 minutes.

---

## Release v2.0: Open-Source Platform, Fluent UI Redesign, and Web Portal (Phases 7 to 10)

### Work Division Overview (64% @ithyaash3090 / 36% @rohitravi24)
- **@ithyaash3090 (7 Issues)**: Issue 17 (Fluent Lock Screen Icon), Issue 18 (Windows 11 Release Packager), Issue 19 (Open-Source Governance & Templates), Issue 21 (Automated GitHub Releases Workflow), Issue 22 (Website Landing & Windows 11 Downloader), Issue 23 (Interactive Architecture & Benchmark Showcase), Issue 25 (GitHub Pages Live Deployment)
- **@rohitravi24 (4 Issues)**: Issue 20 (GitHub Actions CI Test & Build Workflow), Issue 24 (Open-Source Contributor Portal & Good-First-Issue Explorer), Issue 26 (README Download Badges & Changelog), Issue 27 (End-to-End Web Portal & Installer QA)

---

### Phase 7: Windows 11 Native Fluent Lock Screen Icon & Release Packaging
- [x] **Issue 17: Windows 11 Fluent Lock Screen Microphone Icon Redesign**
  - Assignee: @ithyaash3090
  - Branch: issue-17-fluent-lockscreen-icon
  - Directory: credential_provider/VoiceCredential.cpp
  - Phase: Phase 7
  - Objectives:
    - Replace the blue square tile badge with a crisp monochrome Windows 11 Fluent Design white outline microphone and acoustic wave glyph.
    - Render high-DPI 128x128 32-bit premultiplied ARGB DIB transparency matching native Windows Hello Face, PIN, and Key icons in Sign-in options.
  - Acceptance Criteria: Native Fluent outline icon compiles into VoiceCredentialProvider.dll and renders crisply on Windows 11 Sign-in options.

- [x] **Issue 18: Windows 11 Standalone Release Bundle & Checksum Generator**
  - Assignee: @ithyaash3090
  - Branch: issue-18-win11-release-packager
  - Directory: scripts/build_release_bundle.py
  - Phase: Phase 7
  - Objectives:
    - Package precompiled DLL/EXE binaries, setup scripts, Python modules, README, and MIT license into dist/VoiceAuth-Win11-Setup.zip.
    - Add one-shot guided Windows 11 installer script (install_win11.bat) and generate SHA256SUMS.txt.
  - Acceptance Criteria: Packager outputs reproducible ZIP bundle and SHA256 checksums cleanly for GitHub Releases.

---

### Phase 8: GitHub Open-Source Governance & Automation
- [x] **Issue 19: Open-Source Community Docs, Templates, and Governance**
  - Assignee: @ithyaash3090
  - Branch: issue-19-opensource-community-docs
  - Directory: CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md, .github/
  - Phase: Phase 8
  - Objectives:
    - Author CONTRIBUTING.md, CODE_OF_CONDUCT.md, and biometric/DPAPI SECURITY.md.
    - Create .github/ISSUE_TEMPLATE/ bug report and feature request templates plus PULL_REQUEST_TEMPLATE.md.
  - Acceptance Criteria: Repository meets GitHub Community Standards checklist for open-source contributors.

- [x] **Issue 20: GitHub Actions CI Pipeline for Python Tests & Build Verification**
  - Assignee: @rohitravi24
  - Branch: issue-20-ci-workflow-automation
  - Directory: .github/workflows/ci.yml
  - Phase: Phase 8
  - Objectives:
    - Configure GitHub Actions CI running on windows-latest for every PR and push to main.
    - Verify Python unit tests, C# service compilation, and MinGW C++ COM test harness.
  - Acceptance Criteria: Automated CI status checks run cleanly on PRs.

- [x] **Issue 21: Automated GitHub Releases Workflow for Windows 11 Downloads**
  - Assignee: @ithyaash3090
  - Branch: issue-21-precompiled-release-workflow
  - Directory: .github/workflows/release.yml
  - Phase: Phase 8
  - Objectives:
    - Trigger automated Windows 11 bundle builds on version tags (v*).
    - Upload VoiceAuth-Win11-Setup.zip and SHA256SUMS.txt directly to GitHub Releases.
  - Acceptance Criteria: Tagged releases automatically publish downloadable Windows 11 packages.

---

### Phase 9: Official Website & Windows 11 Download Portal
- [x] **Issue 22: Website Landing Page, Hero UI, and Windows 11 Download Center**
  - Assignee: @ithyaash3090
  - Branch: issue-22-website-hero-download
  - Directory: docs/index.html, docs/styles.css
  - Phase: Phase 9
  - Objectives:
    - Build a clean Windows 11 Fluent-themed static website hosted from docs/ for GitHub Pages.
    - Provide direct Windows 11 ZIP download button, one-line PowerShell quick-install command with copy button, and system prerequisites.
  - Acceptance Criteria: Website renders responsively on desktop/mobile and links directly to Windows 11 GitHub Release downloads.

- [x] **Issue 23: Interactive Architecture Pipeline & Benchmark Showcase**
  - Assignee: @ithyaash3090
  - Branch: issue-23-website-architecture-benchmarks
  - Directory: docs/index.html, docs/app.js
  - Phase: Phase 9
  - Objectives:
    - Add interactive step-by-step architecture visualizer (LogonUI -> Named Pipe -> WASAPI -> Vosk/ECAPA-TDNN/Liveness -> DPAPI -> CredPack LSA).
    - Display verified CPU performance benchmarks (FAR 0.00%, FRR 2.22%, ~280ms latency, 1.28s cold boot).
  - Acceptance Criteria: Interactive walkthrough and benchmark metrics work without external runtime frameworks.

- [x] **Issue 24: Open-Source Contributor Portal & Good-First-Issue Explorer**
  - Assignee: @rohitravi24
  - Branch: issue-24-website-opensource-guide
  - Directory: docs/contribute.html, docs/app.js
  - Phase: Phase 9
  - Objectives:
    - Add dedicated contributor page highlighting module ownership, architecture entry points, and GitHub workflow.
    - Fetch live GitHub open issues / stars via public REST API with graceful offline fallback.
  - Acceptance Criteria: Contributor portal displays open issues cleanly and provides one-click fork/PR onboarding links.

---

### Phase 10: Live Web Deployment, Documentation & Launch QA
- [x] **Issue 25: GitHub Pages Automated Deployment Pipeline**
  - Assignee: @ithyaash3090
  - Branch: issue-25-github-pages-deploy
  - Directory: .github/workflows/pages.yml
  - Phase: Phase 10
  - Objectives:
    - Configure GitHub Actions workflow using actions/deploy-pages to publish docs/ on push to main.
    - Enable GitHub Pages on the repository and verify live URL availability.
  - Acceptance Criteria: Website deploys automatically to https://ithyaash3090.github.io/Voice-Authentication/.

- [x] **Issue 26: Update README, Website Links, and Release Changelog**
  - Assignee: @rohitravi24
  - Branch: issue-26-readme-download-badges
  - Directory: README.md, CHANGELOG.md
  - Phase: Phase 10
  - Objectives:
    - Add live website, GitHub Release download badges, and CONTRIBUTING links to README.md.
    - Document v1.0.0 and v2.0.0 milestones in CHANGELOG.md.
  - Acceptance Criteria: README directs Windows 11 users to one-click download and contributors to open issues.

- [x] **Issue 27: End-to-End Web Portal & Installer Release QA**
  - Assignee: @rohitravi24
  - Branch: issue-27-web-deployment-qa
  - Directory: scripts/verify_release_deployment.py
  - Phase: Phase 10
  - Objectives:
    - Validate docs/ HTML/CSS/JS integrity, zero broken internal links, and release ZIP contents.
    - Verify Fluent lock screen icon generation and installer script checks pass.
  - Acceptance Criteria: Automated release QA script passes cleanly prior to announcement.

---

## Release v3.0: Unified Desktop App, Lock Screen Reliability & Refurbished Website (Phases 11 to 14)

### Work Division Overview (62.5% @ithyaash3090 / 37.5% @rohitravi24)
- **@ithyaash3090 (10 Issues)**: Issues 29, 30 (Phase 11), Issues 32, 33, 34 (Phase 12), Issues 36, 37 (Phase 13), Issues 40, 41, 42 (Phase 14)
- **@rohitravi24 (6 Issues)**: Issues 28, 31 (Phase 11), Issue 35 (Phase 12), Issues 38, 39 (Phase 13), Issue 43 (Phase 14)

---

### Phase 11 (Days 1 to 2): Lock Screen Service Reliability & Silent Setup Engine
- [x] **Issue 28: Fix Named Pipe ACLs & Session 0 LogonUI Connection Reliability**
  - Assignee: @rohitravi24
  - Branch: issue-28-lockscreen-pipe-acl
  - Directory: service/VoiceAuthService.cs, credential_provider/NamedPipeClient.cpp
  - Phase: Phase 11
  - Objectives:
    - Configure explicit `PipeSecurity` ACLs on `\\.\pipe\VoiceAuthPipe` permitting `NT AUTHORITY\SYSTEM`, `LOCAL SERVICE`, and `LogonUI` access across Session 0 and Lock Screen.
    - Add connection retry backoff and clear status diagnostics in `NamedPipeClient.cpp` so Windows 11 Lock Screen never fails with "Voice service not available".
  - Acceptance Criteria: Selecting the Voice Authentication tile on `Win + L` connects to `VoiceAuthService` reliably and transitions to `Listening for passphrase...`.

- [x] **Issue 29: Silent Background Service & Credential Provider Setup Engine**
  - Assignee: @ithyaash3090
  - Branch: issue-29-silent-setup-engine
  - Directory: scripts/silent_setup.py
  - Phase: Phase 11
  - Objectives:
    - Replace batch/terminal-based setup steps with an importable Python orchestrator running service build/install and Credential Provider registration using `CREATE_NO_WINDOW`.
    - Stream step progress and errors directly to callbacks for GUI consumption with zero visible console windows.
  - Acceptance Criteria: Service and Credential Provider install, start, and verify cleanly from Python without spawning terminal windows.

- [x] **Issue 30: Embedded Offline AI Model Manager & Progress Streamer**
  - Assignee: @ithyaash3090
  - Branch: issue-30-embedded-model-manager
  - Directory: download_models.py
  - Phase: Phase 11
  - Objectives:
    - Refactor `download_models.py` into an importable thread-safe manager reporting download percentage, MB transferred, and SHA256 verification status.
    - Auto-skip already verified models (`ecapa_tdnn.onnx` and `vosk-model-small-en-us-0.15`) cleanly.
  - Acceptance Criteria: GUI receives live progress events when downloading or verifying models in the background.

- [x] **Issue 31: Lock Screen Pre-Flight Diagnostic & Pipe Health Probe**
  - Assignee: @rohitravi24
  - Branch: issue-31-lockscreen-diagnostics
  - Directory: service/test_named_pipe.py, credential_provider/test_credential_provider.cpp
  - Phase: Phase 11
  - Objectives:
    - Add pre-flight diagnostics verifying `VoiceAuthService` running state, Named Pipe ACLs/handshake, `user_voiceprint.dat`, `service/vault.dat`, and CLSID registry entries.
    - Surface human-readable health status codes for the desktop app dashboard.
  - Acceptance Criteria: Diagnostic suite catches missing service/ACL/vault issues and passes 100% when healthy.

---

### Phase 12 (Days 3 to 4): Unified Windows 11 Fluent Desktop App (GUI Redesign)
- [x] **Issue 32: Redesigned Windows 11 Fluent App Shell & Navigation Sidebar**
  - Assignee: @ithyaash3090
  - Branch: issue-32-fluent-desktop-shell
  - Directory: enrollment_app/app.py, enrollment_app/theme.py
  - Phase: Phase 12
  - Objectives:
    - Redesign the desktop UI with a modern Windows 11 Fluent dark/light aesthetic, left navigation rail (`Overview`, `Setup`, `Enroll Voice`, `Security`, `Settings`), and status pills.
    - Replace cluttered single-frame layout with clean responsive cards and typography.
  - Acceptance Criteria: Application launches cleanly into a modern multi-view Fluent shell with zero terminal windows.

- [x] **Issue 33: In-App One-Click Setup & Auto-Elevation Orchestrator**
  - Assignee: @ithyaash3090
  - Branch: issue-33-inapp-setup-orchestrator
  - Directory: enrollment_app/setup_wizard.py
  - Phase: Phase 12
  - Objectives:
    - Connect the `Setup` view to `silent_setup.py` and `download_models.py` with a unified step-by-step progress bar.
    - Trigger standard Windows UAC elevation automatically when admin privileges are needed for service/provider installation.
  - Acceptance Criteria: Customers complete model download, service install, and lock screen registration from one button inside the GUI.

- [x] **Issue 34: GUI DPAPI Windows Password Vault Setup & Validation**
  - Assignee: @ithyaash3090
  - Branch: issue-34-gui-dpapi-vault
  - Directory: enrollment_app/security_view.py, scripts/store_credential.py
  - Phase: Phase 12
  - Objectives:
    - Move Windows password encryption into a dedicated `Security` tab with masked password input, show/hide toggle, and instant DPAPI vault status feedback.
    - Eliminate CLI `getpass` terminal prompts for end users.
  - Acceptance Criteria: Users encrypt and verify their Windows logon secret inside the desktop app.

- [x] **Issue 35: Upgraded Acoustic Waveform Meter & Guided 3-Take Enrollment**
  - Assignee: @rohitravi24
  - Branch: issue-35-guided-waveform-enrollment
  - Directory: enrollment_app/enrollment_wizard.py
  - Phase: Phase 12
  - Objectives:
    - Upgrade the `Enroll Voice` tab with a smooth live waveform/level bar, clear 3-take progress indicators, and an in-app `Test Voice Match` button.
    - Display passphrase match, speaker similarity, and liveness check results directly in the UI.
  - Acceptance Criteria: Users can enroll and test-verify their voice completely inside the GUI without running `verify_voice.py`.

---

### Phase 13 (Days 5 to 6): Single-Click Customer App Packaging (.exe Installer)
- [x] **Issue 36: Standalone Windowed Desktop Executable (`VoiceAuth.exe`)**
  - Assignee: @ithyaash3090
  - Branch: issue-36-standalone-exe-packager
  - Directory: scripts/build_desktop_exe.py
  - Phase: Phase 13
  - Objectives:
    - Bundle the unified Fluent desktop app using PyInstaller (`--windowed --noconsole`) with a custom Windows 11 microphone `.ico` icon.
    - Ensure background helper tasks execute silently without flashing console windows.
  - Acceptance Criteria: Double-clicking `VoiceAuth.exe` opens the desktop GUI directly with zero terminal windows.

- [x] **Issue 37: Single-Click Windows 11 Installer (`VoiceAuth-Setup.exe`) & Shortcuts**
  - Assignee: @ithyaash3090
  - Branch: issue-37-win11-installer-wizard
  - Directory: scripts/build_release_bundle.py, installer/VoiceAuth.iss
  - Phase: Phase 13
  - Objectives:
    - Package `VoiceAuth.exe`, `VoiceAuthService.exe`, `VoiceCredentialProvider.dll`, and runtime assets into a standard Windows installer (`VoiceAuth-Setup.exe`).
    - Create Start Menu / Desktop shortcuts and launch `VoiceAuth.exe` automatically when installation completes.
  - Acceptance Criteria: Customers run one `.exe` installer and land directly inside the desktop app.

- [x] **Issue 38: Release Pipeline Update for Direct `.exe` & `.zip` Artifacts**
  - Assignee: @rohitravi24
  - Branch: issue-38-release-exe-pipeline
  - Directory: .github/workflows/release.yml
  - Phase: Phase 13
  - Objectives:
    - Build `VoiceAuth.exe` and `VoiceAuth-Setup.exe` cleanly on `windows-latest` during tagged releases (`v*`).
    - Attach `VoiceAuth-Setup.exe`, `VoiceAuth-Win11-Setup.zip`, and `SHA256SUMS.txt` to GitHub Releases.
  - Acceptance Criteria: Tagged releases publish a working single-click `.exe` installer automatically.

- [x] **Issue 39: In-App Service Repair, Lock Screen Toggle & Clean Uninstaller**
  - Assignee: @rohitravi24
  - Branch: issue-39-inapp-repair-uninstall
  - Directory: enrollment_app/settings_view.py
  - Phase: Phase 13
  - Objectives:
    - Add `Settings` controls to restart `VoiceAuthService`, re-register `VoiceCredentialProvider.dll`, or cleanly disable/uninstall Lock Screen integration.
  - Acceptance Criteria: Users can troubleshoot or toggle Lock Screen voice unlock from the GUI without touching PowerShell.

---

### Phase 14 (Days 7 to 8): Refurbished Product Website & Direct Download Flow
- [ ] **Issue 40: Website Visual Refurbish — Authentic Windows Software Design**
  - Assignee: @ithyaash3090
  - Branch: issue-40-website-visual-refurbish
  - Directory: docs/index.html, docs/styles.css
  - Phase: Phase 14
  - Objectives:
    - Replace AI-style neon gradients, decorative badges, and generic cards with a crisp, restrained Windows software product layout.
    - Showcase authentic product visuals (app setup flow + lock screen unlock experience) and clear 3-step customer instructions.
  - Acceptance Criteria: Website reads and looks like a genuine native Windows utility landing page.

- [ ] **Issue 41: Direct Windows Installer Download (Zero GitHub Repo Redirects)**
  - Assignee: @ithyaash3090
  - Branch: issue-41-direct-download-flow
  - Directory: docs/index.html, docs/app.js
  - Phase: Phase 14
  - Objectives:
    - Point primary download buttons directly to the latest `VoiceAuth-Setup.exe` / `VoiceAuth-Win11-Setup.zip` binary asset URL so clicking Download starts the file download immediately instead of redirecting to the GitHub repository.
    - Keep open-source/repository links subtle in the footer for developers only.
  - Acceptance Criteria: Clicking "Download for Windows 11" triggers an immediate file download without leaving the product page.

- [ ] **Issue 42: Customer Getting Started & Lock Screen Troubleshooting Guide**
  - Assignee: @ithyaash3090
  - Branch: issue-42-customer-getting-started
  - Directory: docs/guide.html, docs/index.html
  - Phase: Phase 14
  - Objectives:
    - Replace developer-heavy instructions on the main customer path with a plain-English setup guide (`Download -> Open VoiceAuth -> Win + L`) and Lock Screen troubleshooting FAQ.
  - Acceptance Criteria: First-time non-technical Windows 11 users can follow the guide without opening a terminal.

- [ ] **Issue 43: End-to-End Customer Flow QA (Website -> Installer -> GUI -> Lock Screen)**
  - Assignee: @rohitravi24
  - Branch: issue-43-v3-end-to-end-qa
  - Directory: scripts/verify_release_deployment.py
  - Phase: Phase 14
  - Objectives:
    - Update automated QA to verify direct binary download URLs (no repo redirects on primary CTAs), refurbished `docs/` integrity, `VoiceAuth.exe` build checks, 5–6 modulation unlock verification, and Named Pipe ACL diagnostics.
  - Acceptance Criteria: Full v3.0 release QA suite passes 100% before tagging a release.

---

### Phase 15 (Runtime Bugfixes): Audio Host Reliability, Take-Reset & Settings Controls
- [x] **Issue 44: Fix DirectSound `-2005401480` Error & Deduplicate Microphone Endpoints**
  - Assignee: @ithyaash3090
  - Branch: issue-44-audio-hostapi-dedup
  - Directory: enrollment_app/app.py, enrollment_app/enrollment_wizard.py
  - Phase: Phase 15
  - Objectives:
    - Filter `sd.query_devices()` to deduplicated Windows WASAPI / MME input endpoints (eliminating broken DirectSound / WDM-KS duplicates).
    - Add automatic native-sample-rate fallback + 16 kHz resampling when a microphone rejects `samplerate=16000`.
  - Acceptance Criteria: Selecting any listed microphone records and runs `Test Voice Match` cleanly without `PaErrorCode -9999` DirectSound errors.

- [x] **Issue 45: Fix Post-Enrollment Re-Record Reset Flow (5–6 Takes)**
  - Assignee: @rohitravi24
  - Branch: issue-45-enrollment-take-reset-fix
  - Directory: enrollment_app/enrollment_wizard.py, enrollment_app/test_enrollment_wizard.py
  - Phase: Phase 15
  - Objectives:
    - Clear `engine.takes` and reset Take 1–5 badges to `Pending` when clicking `Re-record All Takes` after 5–6 takes are already verified.
    - Ensure failed stream opens restore button labels and clear stale `No audio detected` errors cleanly.
  - Acceptance Criteria: Re-recording after 5–6 takes restarts cleanly at Take 1 without overflowing take indices.

- [x] **Issue 46: Implement Live `Repair & Settings` Tab (Service Restart & Lock Screen Toggle)**
  - Assignee: @ithyaash3090
  - Branch: issue-46-repair-settings-view
  - Directory: enrollment_app/settings_view.py, enrollment_app/app.py
  - Phase: Phase 15
  - Objectives:
    - Replace the `PlaceholderView` on the `Repair & Settings` tab with real GUI controls for restarting `VoiceAuthService`, re-registering or disabling the Windows 11 Lock Screen tile, and running live pipe diagnostics.
  - Acceptance Criteria: Clicking `Repair & Settings` opens a complete control panel with zero placeholder views.

- [x] **Issue 47: Runtime Error Regression Tests (Audio Host Filter, 5–6 Take Reset & Settings)**
  - Assignee: @rohitravi24
  - Branch: issue-47-runtime-error-regression-qa
  - Directory: enrollment_app/test_audio_device.py, enrollment_app/test_enrollment_wizard.py, enrollment_app/test_settings_view.py
  - Phase: Phase 15
  - Objectives:
    - Add unit tests covering WASAPI/MME device deduplication, native sample rate fallback, 5–6 take reset behavior, multi-modulation template matching, and `SettingsRepairView` action wiring.
  - Acceptance Criteria: All regression tests pass on Windows 11 with zero errors.

- [x] **Issue 48: Multi-Modulation 5–6 Take Enrollment Gallery & Strict Exact-Phrase Owner Unlock**
  - Assignee: @ithyaash3090
  - Branch: issue-48-multi-modulation-enrollment
  - Directory: core_engine/speaker_verifier.py, enrollment_app/enrollment_wizard.py, scripts/service_auth_worker.py, verify_voice.py
  - Phase: Phase 15
  - Objectives:
    - Upgrade default voice enrollment from 3 takes to 5–6 guided modulation takes (`Normal Voice`, `Soft / Morning`, `Firm / Clear`, `Fast Cadence`, `Varied Pitch`, plus `Add Sample (+1)` for 6th+ variations).
    - Store individual modulation template embeddings (`embeddings`) in `user_voiceprint.dat` alongside the centroid and score via `max(cosine_similarity)` across all owner templates.
    - Enforce strict exact-phrase verification (`threshold >= 0.82`) in Vosk while unlocking for any enrolled owner vocal modulation.
  - Acceptance Criteria: Enrolled user unlocks reliably across morning, soft, fast, or varied vocal modulations with exact passphrase match while rejecting different speakers.

---

### Phase 16 (Day 1 Sprint — 6 Issues Each): All Input Microphones, Pre-Enrollment Mic Test & Cross-Modulation Owner Matching
- [x] **Issue 49: Expose All Input Microphones With Host API Tags (WASAPI, MME, DirectSound, WDM-KS)**
  - Assignee: @ithyaash3090
  - Branch: issue-49-show-all-input-devices
  - Directory: enrollment_app/app.py, enrollment_app/enrollment_wizard.py
  - Phase: Phase 16
  - Objectives:
    - Display all system input microphones (`max_input_channels > 0`) clearly labeled with Host API and sample rate instead of hiding endpoints, sorting recommended working devices first.
  - Acceptance Criteria: All active input microphones appear in the Enroll Voice selector and Refresh list.

- [x] **Issue 50: Mandatory Pre-Enrollment Live Microphone Test & VU Signal Gate**
  - Assignee: @ithyaash3090
  - Branch: issue-50-pre-enrollment-mic-test
  - Directory: enrollment_app/enrollment_wizard.py
  - Phase: Phase 16
  - Objectives:
    - Add a `Test Mic (2s)` check and live VU meter before enrollment takes so users confirm the chosen microphone captures speech cleanly before starting 5–6 takes.
  - Acceptance Criteria: Broken or muted microphones are caught during Pre-Test with an actionable switch prompt.

- [x] **Issue 51: Fix Resilient Audio Capture Across Multi-Channel & Native Sample-Rate Mics**
  - Assignee: @ithyaash3090
  - Branch: issue-51-audio-capture-stream-fix
  - Directory: enrollment_app/enrollment_wizard.py, core_engine/audio_capture.py
  - Phase: Phase 16
  - Objectives:
    - Support multi-channel input streams (`channels=max_input_channels` downmixed cleanly to mono) and native sample rates (`44100/48000 Hz` resampled to `16000 Hz`) with automatic MME fallback when a device rejects mono 16 kHz.
  - Acceptance Criteria: Voice recording and `Test Voice Match` capture clean non-empty PCM across Realtek, ASUS AI, USB, and Bluetooth mics.

- [x] **Issue 52: Interactive 5–6 Take Modulation Prompt Cards & Active Mic Feedback**
  - Assignee: @ithyaash3090
  - Branch: issue-52-modulation-wizard-ux
  - Directory: enrollment_app/enrollment_wizard.py, enrollment_app/theme.py
  - Phase: Phase 16
  - Objectives:
    - Show clear per-take modulation guides (`Normal`, `Soft / Morning`, `Firm / Clear`, `Fast Cadence`, `Varied Pitch`, optional 6th `Add Sample (+1)`) and real-time voice activity indicators during recording.
  - Acceptance Criteria: Users easily record 5–6 diverse vocal modulations inside the unified GUI.

- [x] **Issue 53: Persist Tested Working Microphone Profile Across App Views**
  - Assignee: @ithyaash3090
  - Branch: issue-53-pretest-overview-sync
  - Directory: enrollment_app/app.py, enrollment_app/settings_view.py
  - Phase: Phase 16
  - Objectives:
    - Persist the tested working microphone selection and sample rate locally so Overview, Enroll Voice, and Repair & Settings pre-select it automatically.
  - Acceptance Criteria: Verified microphone stays selected across app restarts.

- [x] **Issue 54: In-App Auto-Detect Working Microphone Helper & Diagnostics Check**
  - Assignee: @ithyaash3090
  - Branch: issue-54-customer-quick-mic-troubleshooter
  - Directory: enrollment_app/enrollment_wizard.py, scripts/lockscreen_diagnostics.py
  - Phase: Phase 16
  - Objectives:
    - Add an `Auto-Detect Mic` button that probes available input devices safely and highlights working stream endpoints.
  - Acceptance Criteria: One click finds and selects a working input microphone without opening PowerShell.

- [x] **Issue 55: Same-Voice Multi-Modulation Embedding Scoring & Impostor Guard**
  - Assignee: @rohitravi24
  - Branch: issue-55-multi-modulation-scoring
  - Directory: core_engine/speaker_verifier.py
  - Phase: Phase 16
  - Objectives:
    - Enhance `SpeakerVerifier.verify_speaker` over 5–6+ owner templates using top-k cosine similarity and centroid blending so any owner modulation unlocks while different voices stay rejected.
  - Acceptance Criteria: Same speaker unlocks across varied modulations while impostors fail consistently.

- [x] **Issue 56: Utterance Gain Normalization & Tight VAD Preprocessing for Pitch Shifts**
  - Assignee: @rohitravi24
  - Branch: issue-56-pitch-prosody-cmvn
  - Directory: core_engine/speaker_verifier.py, core_engine/audio_capture.py
  - Phase: Phase 16
  - Objectives:
    - Normalize speech RMS/amplitude and strip silence gaps consistently prior to ECAPA-TDNN inference for morning vs night vocal stability.
  - Acceptance Criteria: Soft morning recordings and louder evening recordings yield stable speaker embeddings.

- [x] **Issue 57: Strict Exact-Phrase Verification Gate Across Vocal Modulations**
  - Assignee: @rohitravi24
  - Branch: issue-57-strict-exact-phrase-gate
  - Directory: core_engine/phrase_recognizer.py, scripts/service_auth_worker.py
  - Phase: Phase 16
  - Objectives:
    - Enforce exact passphrase matching (`threshold >= 0.82`) invariant to speaking speed/pitch/volume, rejecting substituted or partial phrases immediately.
  - Acceptance Criteria: Only the exact enrolled passphrase in the owner's voice passes verification.

- [x] **Issue 58: Owner-Only 5–6 Take Cross-Modulation Enrollment Consistency Gate**
  - Assignee: @rohitravi24
  - Branch: issue-58-enrollment-owner-gate
  - Directory: enrollment_app/enrollment_wizard.py
  - Phase: Phase 16
  - Objectives:
    - Ensure Takes 2–6 during enrollment accept owner vocal modulations (`>= 0.52` template similarity + exact phrase) while rejecting different voices trying to contaminate the profile.
  - Acceptance Criteria: One owner can enroll 5–6 diverse modulations cleanly; a second person is rejected.

- [x] **Issue 59: Headless Service Worker Hot-Reload of 5–6 Modulation Gallery & Audit Logs**
  - Assignee: @rohitravi24
  - Branch: issue-59-worker-modulation-gallery-sync
  - Directory: scripts/service_auth_worker.py
  - Phase: Phase 16
  - Objectives:
    - Hot-reload multi-template `user_voiceprint.dat` updates into `HeadlessAuthWorker` and log matched template count + exact phrase confidence in `service/auth_debug.log`.
  - Acceptance Criteria: Adding a 6th modulation sample takes effect immediately on `Win + L` without restarting `VoiceAuthService`.

- [x] **Issue 60: Multi-Channel Mic Capture & Cross-Modulation Owner Verification Test Suite**
  - Assignee: @rohitravi24
  - Branch: issue-60-modulation-mic-regression-suite
  - Directory: core_engine/test_speaker_verifier.py, enrollment_app/test_enrollment_wizard.py
  - Phase: Phase 16
  - Objectives:
    - Add unit tests for multi-channel downmix capture, all-device listing, pre-enrollment mic validation, strict phrase rejection, and cross-modulation same-owner acceptance.
  - Acceptance Criteria: All biometric & audio capture unit tests pass with zero failures.

---

### Phase 17 (Final Sprint Queue — Deduplicated Against Issues 36–43): Lock Screen & v3.0 Docs Hardening
- [x] **Issue 61: Refurbish Product Website Styling Without AI Cliché Gradients** *(Consolidated into Issue 40)*
- [x] **Issue 62: Direct Customer Installer Download Flow With Zero Repo Redirects** *(Consolidated into Issue 41)*
- [x] **Issue 63: Plain-English Customer Onboarding & Microphone Pre-Test Guide Page** *(Consolidated into Issue 42)*
- [x] **Issue 64: Windowed PyInstaller `VoiceAuth.exe` App Bundler With Custom Icon** *(Completed via Issue 36)*
- [x] **Issue 65: Single-Click Windows 11 Installer (`VoiceAuth-Setup.exe`) & Start Menu Shortcuts** *(Completed via Issue 37)*
- [x] **Issue 66: In-App Full Uninstall & Clean Registry Removal Wizard** *(Completed via Issue 39)*
- [ ] **Issue 67: Session 0 Service WASAPI Fallback Sync With Tested User Microphone**
  - Assignee: @rohitravi24
  - Branch: issue-67-session0-wasapi-sync
  - Directory: service/AudioSessionCapture.cs, scripts/service_auth_worker.py
  - Phase: Phase 17
  - Objectives:
    - Sync the persisted working microphone profile from `enrollment_app/mic_config.py` with Session 0 WASAPI capture and fallback enumeration so Lock Screen listening prioritizes the user-verified mic.
  - Acceptance Criteria: Session 0 audio capture honors the tested working device name/rate with clean WASAPI fallback when unplugged.
- [x] **Issue 68: Automated `VoiceAuth-Setup.exe` Artifact Build in Release Workflow** *(Completed via Issue 38)*
- [ ] **Issue 69: Pre-Logon Lock Screen Status Telemetry & Latency Benchmark Harness**
  - Assignee: @rohitravi24
  - Branch: issue-69-lockscreen-latency-harness
  - Directory: scripts/lockscreen_diagnostics.py, scripts/service_auth_worker.py
  - Phase: Phase 17
  - Objectives:
    - Add a deterministic benchmark and pre-logon pipe status telemetry check measuring end-to-end capture -> ASR -> ECAPA-TDNN unlock latency.
  - Acceptance Criteria: Diagnostics harness reports breakdown timings and pipe readiness with zero regression.
- [ ] **Issue 70: Offline Vosk Grammar Hint Mode for Strict Passphrase Precision**
  - Assignee: @rohitravi24
  - Branch: issue-70-vosk-grammar-strict-mode
  - Directory: core_engine/phrase_recognizer.py
  - Phase: Phase 17
  - Objectives:
    - Add optional constrained Vosk phrase-grammar support alongside strict exact-phrase matching (`>= 0.82`) to improve offline accuracy on short custom passphrases without relaxing impostor rejection.
  - Acceptance Criteria: Exact target passphrases recognize reliably under vocal modulations while substituted phrases remain rejected.
- [x] **Issue 71: End-to-End 5–6 Modulation Unlock & Website Link QA Suite** *(Consolidated into Issue 43)*
- [ ] **Issue 72: Final v3.0 Release Checklist, Changelog & Clean Docs Sync**
  - Assignee: @ithyaash3090
  - Branch: issue-72-v3-release-docs-sync
  - Directory: README.md, ISSUES.md
  - Phase: Phase 17
  - Objectives:
    - Update `README.md`, release checklist notes, and user setup documentation to match the 5–6 modulation workflow and Windows Installer packaging (without publishing a version tag until approved).
  - Acceptance Criteria: Repository docs accurately match the desktop app, installer, and lock screen architecture.
