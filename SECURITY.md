# Security Policy

## Architectural Security Guarantees

Because this project integrates directly with **Windows 11 LogonUI** and **Windows LSA**, all contributions must preserve these invariants:

1. **Zero Cloud Telemetry / 100% Offline**: No voice audio, biometric embeddings, or credentials may ever be transmitted over the network.
2. **Hardware-Bound DPAPI Encryption**: Account passwords in `service/vault.dat` are encrypted with `CryptProtectData` (`DataProtectionScope.LocalMachine`) using hardware entropy (`MachineGuid`, `MachineName`, OS version) and decrypted strictly inside `VoiceAuthService` after biometric verification.
3. **Fail-Safe Default Tile**: `VoiceCredentialProvider` never locks out standard Windows Sign-in options; `CREDENTIAL_PROVIDER_NO_DEFAULT` keeps Windows Hello Face / PIN / Password ready by default, and enforces 3-attempt MFA lockout on repeated biometric mismatches.
4. **Static DLL Linkage**: `VoiceCredentialProvider.dll` must statically link C/C++ runtime libraries (`-static -static-libgcc -static-libstdc++`) so `LogonUI.exe` in `System32` never fails loading external runtime DLLs.

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `v2.0` (`main`) | Yes |
| `v1.0` | Security fixes backported to `main` |

## Reporting a Vulnerability

Please **do not** disclose security vulnerabilities (especially Credential Provider crashes, privilege escalation, or DPAPI bypasses) in public GitHub issues.

Report privately via GitHub Security Advisories (`Security -> Advisories -> New draft security advisory`) in this repository, including reproduction steps and affected files. Maintainers (`@ithyaash3090`, `@rohitravi24`) aim to acknowledge reports within 48 hours.

## Code Signing Policy

Free code signing is provided by [SignPath.io](https://signpath.io/), using a certificate by [SignPath Foundation](https://signpath.org), when configured in repository release secrets.

- **Committers & Reviewers:** `@ithyaash3090`, `@rohitravi24`
- **Approvers:** `@ithyaash3090`, `@rohitravi24`
- **Privacy Policy:** VoiceAuth runs 100% offline with zero telemetry or network transmission of voice data, embeddings, or Windows credentials.
