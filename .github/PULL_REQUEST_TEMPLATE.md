## Summary
Describe what this PR changes and link the related issue (`Closes #...`).

## Modified Modules
- [ ] `core_engine/` (AI / VAD / ASR / Anti-Spoofing)
- [ ] `service/` (Windows Background Daemon / WASAPI / DPAPI Vault)
- [ ] `credential_provider/` (C++ COM LogonUI Provider)
- [ ] `enrollment_app/` (Desktop Setup GUI)
- [ ] `docs/` & Open-Source Tooling

## Verification Checklist
- [ ] Python test suites pass (`core_engine`, `enrollment_app`, `service`)
- [ ] C++ `test_credential_provider.exe` passes and `VoiceCredentialProvider.dll` imports only Windows system DLLs
- [ ] No private `.dat`, `.log`, or `vault.dat` files included in git diff
- [ ] Keeps Windows PIN / Password / Face available under Sign-in options (`CREDENTIAL_PROVIDER_NO_DEFAULT`)
