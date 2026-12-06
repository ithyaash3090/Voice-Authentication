# Contributing to Windows 11 Offline Voice Authentication

Thank you for helping improve this open-source offline Windows Hello-style biometric authentication system!

---

## Ways to Contribute
- **Core AI Engine (`core_engine/`)**: Speaker verification, ASR optimization, noise reduction, and anti-spoofing filters.
- **Windows Logon Integration (`credential_provider/`, `service/`)**: Win32 COM Credential Provider, LSA packaging, Session 0 WASAPI capture, and DPAPI Vault security.
- **Enrollment UI (`enrollment_app/`)**: Microphone diagnostics, sensitivity calibration, and multi-user profile management.
- **Web Portal & Docs (`docs/`, `README.md`)**: Windows 11 onboarding, benchmarks, and contributor tooling.
- **Bug Reports & Feature Requests**: Use the structured templates in `.github/ISSUE_TEMPLATE/`.

---

## Development Setup (Windows 11 x64)

1. **Fork & Clone**
   ```powershell
   git clone https://github.com/<your-username>/Voice-Authentication.git
   cd Voice-Authentication
   ```

2. **Install Python 3.10+ Dependencies**
   ```powershell
   pip install -r core_engine/requirements.txt -r enrollment_app/requirements.txt
   python download_models.py
   ```

3. **Build Native Components**
   - **C++ Credential Provider DLL** (MSYS2 UCRT64 / MinGW-w64):
     ```cmd
     cd credential_provider
     mingw32-make all
     test_credential_provider.exe
     ```
   - **C# Windows Background Service** (.NET Framework `csc.exe`):
     ```cmd
     service\build.bat
     service\VoiceAuthService.exe --test
     ```

---

## Testing & Verification Before Opening a PR

Run the full test suite before submitting changes:
```powershell
python -m unittest discover -s core_engine -p "test_*.py"
python -m unittest discover -s enrollment_app -p "test_*.py"
python -m unittest discover -s service -p "test_*.py"
python scripts/verify_e2e_integration.py
```

### Pull Request & Branch Policy
1. Direct pushes to `main` are blocked for everyone (including repository admins/co-owners). All changes must come from a feature branch or fork via Pull Request (`git checkout -b issue-xx-short-name`).
2. Every Pull Request targeting `main` requires review approval from a designated Co-Owner (`@ithyaash3090` or `@rohitravi24`) as defined in `.github/CODEOWNERS`.
3. Keep personal files (`user_voiceprint.dat`, `service/vault.dat`, `service/auth_debug.log`, `service/python_path.txt`) untracked.
4. Verify `objdump -p credential_provider/VoiceCredentialProvider.dll` shows no non-system runtime DLL dependencies (`libwinpthread-1.dll`, `libstdc++-6.dll`).
5. Never commit plaintext secrets or bypass Windows DPAPI biometric authorization checks.
6. Link the corresponding GitHub Issue (`Closes #...`).

---

## Repository Co-Owners (Administrators)
- `@ithyaash3090` (Owner / Admin)
- `@rohitravi24` (Co-Owner / Admin)
