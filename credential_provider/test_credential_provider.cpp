// test_credential_provider.cpp - Standalone test harness for VoiceCredentialProvider.dll (Issues 08, 10, 11)
#include <initguid.h>
#include <windows.h>
#include <unknwn.h>
#include <credentialprovider.h>
#include <ntsecapi.h>
#include <iostream>
#include <cassert>
#include <cmath>
#include "VoiceCredential.h"

static const IID IID_IClassFactory_Local = 
{ 0x00000001, 0x0000, 0x0000, { 0xc0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46 } };

static const IID IID_ICredentialProvider_Local = 
{ 0xd27c3481, 0x5a1c, 0x45b2, { 0x8a, 0xaa, 0xc2, 0x0e, 0xbb, 0xe8, 0x22, 0x9e } };

typedef HRESULT (STDAPICALLTYPE *PFNDllGetClassObject)(REFCLSID rclsid, REFIID riid, void** ppv);
typedef HRESULT (STDAPICALLTYPE *PFNDllCanUnloadNow)(void);

int main()
{
    std::cout << "==================================================" << std::endl;
    std::cout << "TEST HARNESS: VoiceCredentialProvider Verification" << std::endl;
    std::cout << "==================================================" << std::endl;

    HMODULE hDll = LoadLibraryW(L"VoiceCredentialProvider.dll");
    if (!hDll)
    {
        hDll = LoadLibraryW(L"credential_provider\\VoiceCredentialProvider.dll");
    }
    if (!hDll)
    {
        std::cerr << "FAILED: Unable to load VoiceCredentialProvider.dll (Error: " << GetLastError() << ")" << std::endl;
        return 1;
    }
    std::cout << "[1/8] LoadLibraryW: Successfully loaded VoiceCredentialProvider.dll" << std::endl;

    PFNDllGetClassObject pfnGetClassObject = (PFNDllGetClassObject)GetProcAddress(hDll, "DllGetClassObject");
    if (!pfnGetClassObject)
    {
        std::cerr << "FAILED: DllGetClassObject export not found." << std::endl;
        FreeLibrary(hDll);
        return 1;
    }
    std::cout << "[2/8] GetProcAddress: DllGetClassObject entry point located." << std::endl;

    // Retrieve IClassFactory
    IClassFactory* pFactory = nullptr;
    HRESULT hr = pfnGetClassObject(CLSID_VoiceCredentialProvider, IID_IClassFactory_Local, (void**)&pFactory);
    if (FAILED(hr) || !pFactory)
    {
        std::cerr << "FAILED: DllGetClassObject returned HRESULT: 0x" << std::hex << hr << std::endl;
        FreeLibrary(hDll);
        return 1;
    }
    std::cout << "[3/8] IClassFactory: Successfully instantiated class factory for CLSID_VoiceCredentialProvider." << std::endl;

    // Create ICredentialProvider instance
    ICredentialProvider* pProvider = nullptr;
    hr = pFactory->CreateInstance(nullptr, IID_ICredentialProvider_Local, (void**)&pProvider);
    pFactory->Release();

    if (FAILED(hr) || !pProvider)
    {
        std::cerr << "FAILED: CreateInstance failed with HRESULT: 0x" << std::hex << hr << std::endl;
        FreeLibrary(hDll);
        return 1;
    }
    std::cout << "[4/8] ICredentialProvider: Instance created successfully." << std::endl;

    // Verify Field Descriptors
    DWORD dwFieldCount = 0;
    hr = pProvider->GetFieldDescriptorCount(&dwFieldCount);
    if (FAILED(hr) || dwFieldCount != 5)
    {
        std::cerr << "FAILED: Expected 5 field descriptors, got: " << dwFieldCount << std::endl;
        pProvider->Release();
        FreeLibrary(hDll);
        return 1;
    }
    std::cout << "[5/8] FieldDescriptors: Confirmed " << dwFieldCount << " tile fields (with Win11 Logo & Label GUIDs)." << std::endl;

    for (DWORD i = 0; i < dwFieldCount; ++i)
    {
        CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR* pcpfd = nullptr;
        hr = pProvider->GetFieldDescriptorAt(i, &pcpfd);
        assert(SUCCEEDED(hr));
        assert(pcpfd != nullptr);
        if (i == 0) assert(IsEqualGUID(pcpfd->guidFieldType, CPFG_VOICE_PROVIDER_LOGO));
        if (i == 4) assert(IsEqualGUID(pcpfd->guidFieldType, CPFG_VOICE_PROVIDER_LABEL));
        std::wcout << L"       Field [" << i << L"]: " << pcpfd->pszLabel << L" (Type: " << pcpfd->cpft << L")" << std::endl;
        // Verify LogonUI CoTaskMemFree contract
        if (pcpfd->pszLabel)
        {
            CoTaskMemFree(pcpfd->pszLabel);
        }
        CoTaskMemFree(pcpfd);
    }

    // Set usage scenario to CPUS_LOGON and query credentials
    hr = pProvider->SetUsageScenario(CPUS_LOGON, 0);
    assert(SUCCEEDED(hr));

    DWORD dwCount = 0, dwDefault = 0;
    BOOL bAutoLogon = FALSE;
    hr = pProvider->GetCredentialCount(&dwCount, &dwDefault, &bAutoLogon);
    assert(SUCCEEDED(hr));
    assert(dwCount == 1);
    assert(dwDefault == CREDENTIAL_PROVIDER_NO_DEFAULT);
    assert(bAutoLogon == FALSE);
    std::cout << "[6/8] UsageScenario: CPUS_LOGON registered. Active tile count: " << dwCount << " (Safe default: NO_DEFAULT)" << std::endl;

    ICredentialProviderCredential* pCredential = nullptr;
    hr = pProvider->GetCredentialAt(0, &pCredential);
    assert(SUCCEEDED(hr) && pCredential != nullptr);

    // Verify tile strings and states
    PWSTR pszLabel = nullptr;
    hr = pCredential->GetStringValue(1, &pszLabel); // VPFI_LABEL
    assert(SUCCEEDED(hr));
    std::wcout << L"       Logon Tile Label: \"" << pszLabel << L"\"" << std::endl;
    CoTaskMemFree(pszLabel);

    PWSTR pszStatus = nullptr;
    hr = pCredential->GetStringValue(2, &pszStatus); // VPFI_STATUS
    assert(SUCCEEDED(hr));
    std::wcout << L"       Initial Status: \"" << pszStatus << L"\"" << std::endl;
    CoTaskMemFree(pszStatus);

    // Test selection transition
    hr = pCredential->SetSelected(&bAutoLogon);
    assert(SUCCEEDED(hr));
    hr = pCredential->GetStringValue(2, &pszStatus);
    assert(SUCCEEDED(hr));
    std::wcout << L"       Selected Status: \"" << pszStatus << L"\"" << std::endl;
    CoTaskMemFree(pszStatus);

    // Test bitmap icon generation (Windows 11 Fluent 32-bit ARGB outline microphone DIB)
    HBITMAP hbmp = nullptr;
    hr = pCredential->GetBitmapValue(0, &hbmp); // VPFI_TILEIMAGE
    assert(SUCCEEDED(hr) && hbmp != nullptr);
    DIBSECTION ds = { 0 };
    assert(GetObjectW(hbmp, sizeof(ds), &ds) == sizeof(ds));
    assert(ds.dsBmih.biCompression == BI_RGB && ds.dsBmih.biBitCount == 32);
    BITMAP bm = ds.dsBm;
    assert(bm.bmWidth == 128 && bm.bmHeight == 128 && bm.bmBitsPixel == 32);
    DWORD* pBits = static_cast<DWORD*>(bm.bmBits);
    assert(pBits != nullptr && pBits[0] == 0x00000000);
    int visiblePixels = 0;
    for (int i = 0; i < 128 * 128; ++i)
    {
        if ((pBits[i] >> 24) > 200) visiblePixels++;
    }
    assert(visiblePixels > 300 && visiblePixels < 6000);
    std::cout << "       Bitmap icon: Fluent monochrome outline " << bm.bmWidth << "x" << bm.bmHeight << " 32bpp DIB (" << visiblePixels << " glyph px)" << std::endl;
    DeleteObject(hbmp);

    // Test ICredentialProviderCredential3::GetBitmapBufferValue RGBA PNG transparency
    ICredentialProviderCredential3* pCred3 = nullptr;
    hr = pCredential->QueryInterface(IID_VoiceCredential3, reinterpret_cast<void**>(&pCred3));
    assert(SUCCEEDED(hr) && pCred3 != nullptr);
    DWORD pngSize = 0;
    BYTE* pngBuf = nullptr;
    hr = pCred3->GetBitmapBufferValue(0, &pngSize, &pngBuf); // VPFI_TILEIMAGE
    assert(SUCCEEDED(hr) && pngBuf != nullptr && pngSize > 65000);
    assert(pngBuf[0] == 0x89 && pngBuf[1] == 'P' && pngBuf[2] == 'N' && pngBuf[3] == 'G');
    assert(pngBuf[25] == 6); // IHDR color type 6 = RGBA
    std::cout << "       Bitmap buffer PNG: 128x128 RGBA PNG (" << pngSize << " bytes)" << std::endl;
    CoTaskMemFree(pngBuf);
    pCred3->Release();

    // -------------------------------------------------------------
    // Issue 11: LSA MSV1_0 Logon Serialization Tests
    // -------------------------------------------------------------
    std::cout << "[7/8] LSA Serialization: Testing MSV1_0_INTERACTIVE_LOGON packaging..." << std::endl;
    {
        CREDENTIAL_PROVIDER_GET_SERIALIZATION_RESPONSE cpgsr = CPGSR_NO_CREDENTIAL_FINISHED;
        CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION cpcs = { 0 };

        // Before authentication: must return CPGSR_NO_CREDENTIAL_FINISHED
        hr = pCredential->GetSerialization(&cpgsr, &cpcs, nullptr, nullptr);
        assert(SUCCEEDED(hr));
        assert(cpgsr == CPGSR_NO_CREDENTIAL_FINISHED);
        assert(cpcs.rgbSerialization == nullptr);

        // Cast to concrete class to simulate voice authentication success
        VoiceCredential* pVoiceCred = static_cast<VoiceCredential*>(pCredential);
        pVoiceCred->SimulateAuthSuccess(L"Ithyaash", L"VoiceSecretKey2026!");

        // After authentication: must return CPGSR_RETURN_CREDENTIAL_FINISHED
        hr = pCredential->GetSerialization(&cpgsr, &cpcs, nullptr, nullptr);
        assert(SUCCEEDED(hr));
        assert(cpgsr == CPGSR_RETURN_CREDENTIAL_FINISHED);
        assert(cpcs.ulAuthenticationPackage != 0);
        assert(cpcs.cbSerialization > sizeof(MSV1_0_INTERACTIVE_LOGON));
        assert(cpcs.rgbSerialization != nullptr);

        // Inspect serialized CredPackAuthenticationBufferW struct (relative offsets)
        PMSV1_0_INTERACTIVE_LOGON pLogon = (PMSV1_0_INTERACTIVE_LOGON)cpcs.rgbSerialization;
        assert(pLogon->MessageType == MsV1_0InteractiveLogon);

        // Inspect Username & Domain via relative offsets from cpcs.rgbSerialization
        assert(pLogon->UserName.Length > 0);
        assert(pLogon->UserName.Buffer != nullptr);
        PWSTR pszPackedUser = reinterpret_cast<PWSTR>(cpcs.rgbSerialization + reinterpret_cast<uintptr_t>(pLogon->UserName.Buffer));
        PWSTR pszPackedDomain = reinterpret_cast<PWSTR>(cpcs.rgbSerialization + reinterpret_cast<uintptr_t>(pLogon->LogonDomainName.Buffer));
        std::wcout << L"       LSA Package ID: " << cpcs.ulAuthenticationPackage << std::endl;
        std::wcout << L"       Serialized User: " << std::wstring(pszPackedUser, pLogon->UserName.Length / sizeof(WCHAR)) << std::endl;
        std::wcout << L"       Serialized Domain: " << std::wstring(pszPackedDomain, pLogon->LogonDomainName.Length / sizeof(WCHAR)) << std::endl;
        std::wcout << L"       Serialized Buffer Size: " << cpcs.cbSerialization << L" bytes" << std::endl;

        // Clean up CoTaskMemAlloc allocated serialization buffer
        CoTaskMemFree(cpcs.rgbSerialization);

        // Regression test: CPUS_UNLOCK_WORKSTATION (Win+L) must preserve MsV1_0InteractiveLogon (2)
        // so LSA does not fail with STATUS_INVALID_PARAMETER ("The parameter is incorrect.")
        VoiceCredential* pUnlockCred = new VoiceCredential();
        assert(SUCCEEDED(pUnlockCred->Initialize(CPUS_UNLOCK_WORKSTATION)));
        pUnlockCred->SimulateAuthSuccess(L"TestUser", L"TestPassword123!");
        CREDENTIAL_PROVIDER_GET_SERIALIZATION_RESPONSE cpgsrUnlock = CPGSR_NO_CREDENTIAL_FINISHED;
        CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION cpcsUnlock = {};
        assert(SUCCEEDED(pUnlockCred->GetSerialization(&cpgsrUnlock, &cpcsUnlock, nullptr, nullptr)));
        assert(cpgsrUnlock == CPGSR_RETURN_CREDENTIAL_FINISHED);
        assert(cpcsUnlock.rgbSerialization != nullptr);
        PMSV1_0_INTERACTIVE_LOGON pUnlockLogon = (PMSV1_0_INTERACTIVE_LOGON)cpcsUnlock.rgbSerialization;
        assert(pUnlockLogon->MessageType == MsV1_0InteractiveLogon);
        CoTaskMemFree(cpcsUnlock.rgbSerialization);
        pUnlockCred->Release();
    }
    std::cout << "       LSA Serialization test PASSED." << std::endl;

    // -------------------------------------------------------------
    // Issue 11: ReportResult Lifecycle Testing
    // -------------------------------------------------------------
    std::cout << "[8/10] ReportResult: Testing LogonUI status lifecycle reporting..." << std::endl;
    {
        // 1. Success transition (STATUS_SUCCESS = 0)
        hr = pCredential->ReportResult(0, 0, nullptr, nullptr);
        assert(SUCCEEDED(hr));
        hr = pCredential->GetStringValue(2, &pszStatus);
        assert(SUCCEEDED(hr));
        assert(wcscmp(pszStatus, L"Welcome! Unlocked.") == 0);
        CoTaskMemFree(pszStatus);

        // 2. Failure transition (STATUS_LOGON_FAILURE = 0xC000006DL)
        hr = pCredential->ReportResult((NTSTATUS)0xC000006DL, 0, nullptr, nullptr);
        assert(SUCCEEDED(hr));
        hr = pCredential->GetStringValue(2, &pszStatus);
        assert(SUCCEEDED(hr));
        assert(wcsstr(pszStatus, L"failed") != nullptr);
        CoTaskMemFree(pszStatus);
    }
    std::cout << "       ReportResult lifecycle test PASSED." << std::endl;

    // -------------------------------------------------------------
    // Issue 14: Multi-Factor Authentication Fallback and Lockout Policy
    // -------------------------------------------------------------
    std::cout << "[9/10] Issue 14: Testing MFA Lockout Policy after 3 consecutive failures..." << std::endl;
    {
        VoiceCredential* pVoiceCred = static_cast<VoiceCredential*>(pCredential);
        pVoiceCred->ResetLockout();
        assert(!pVoiceCred->IsLockedOut());
        assert(pVoiceCred->GetFailureCount() == 0);

        // Verify infrastructure errors (SERVICE_OFFLINE / VAULT_EMPTY / TIMEOUT) do NOT lock out user
        pVoiceCred->SimulateAuthFailure(L"SERVICE_OFFLINE");
        pVoiceCred->SimulateAuthFailure(L"VAULT_EMPTY");
        pVoiceCred->SimulateAuthFailure(L"TIMEOUT");
        assert(!pVoiceCred->IsLockedOut());
        assert(pVoiceCred->GetFailureCount() == 0);

        // Attempt 1: failure
        pVoiceCred->SimulateAuthFailure(L"SPEAKER_MISMATCH");
        assert(!pVoiceCred->IsLockedOut());
        assert(pVoiceCred->GetFailureCount() == 1);

        // Attempt 2: failure
        pVoiceCred->SimulateAuthFailure(L"SPEAKER_MISMATCH");
        assert(!pVoiceCred->IsLockedOut());
        assert(pVoiceCred->GetFailureCount() == 2);

        // Attempt 3: triggers lockout
        pVoiceCred->SimulateAuthFailure(L"SPEAKER_MISMATCH");
        assert(pVoiceCred->IsLockedOut());
        assert(pVoiceCred->GetFailureCount() == 3);

        // Verify status text indicates lockout
        hr = pCredential->GetStringValue(2, &pszStatus);
        assert(SUCCEEDED(hr));
        assert(wcsstr(pszStatus, L"Voice lockout") != nullptr);
        CoTaskMemFree(pszStatus);

        // Verify submit button is hidden in UI
        CREDENTIAL_PROVIDER_FIELD_STATE cpfs;
        CREDENTIAL_PROVIDER_FIELD_INTERACTIVE_STATE cpfis;
        hr = pCredential->GetFieldState(VPFI_SUBMIT, &cpfs, &cpfis);
        assert(SUCCEEDED(hr));
        assert(cpfs == CPFS_HIDDEN);
        assert(cpfis == CPFIS_NONE);

        // Verify biometric unlock is rejected during lockout
        pVoiceCred->SimulateAuthSuccess(L"Ithyaash", L"SecretKey123");
        CREDENTIAL_PROVIDER_GET_SERIALIZATION_RESPONSE cpgsrLock;
        CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION cpcsLock;
        hr = pCredential->GetSerialization(&cpgsrLock, &cpcsLock, nullptr, nullptr);
        assert(SUCCEEDED(hr));
        assert(cpgsrLock == CPGSR_NO_CREDENTIAL_FINISHED);

        // Test ResetLockout unlocks UI and restores button
        pVoiceCred->ResetLockout();
        assert(!pVoiceCred->IsLockedOut());
        assert(pVoiceCred->GetFailureCount() == 0);

        hr = pCredential->GetFieldState(VPFI_SUBMIT, &cpfs, &cpfis);
        assert(SUCCEEDED(hr));
        assert(cpfs == CPFS_DISPLAY_IN_SELECTED_TILE);
    }
    std::cout << "       MFA Lockout Policy test PASSED." << std::endl;

    // -------------------------------------------------------------
    // Issue 14: Sensitivity Profile Switching Testing
    // -------------------------------------------------------------
    std::cout << "[10/10] Issue 14: Testing Sensitivity Profile Switching..." << std::endl;
    {
        VoiceCredential* pVoiceCred = static_cast<VoiceCredential*>(pCredential);

        // 1. Relaxed Profile (0.70 threshold)
        pVoiceCred->SetSensitivityProfile(PROFILE_RELAXED);
        assert(pVoiceCred->GetSensitivityProfile() == PROFILE_RELAXED);
        assert(fabs(pVoiceCred->GetSensitivityThreshold() - 0.70f) < 0.001f);

        // 2. Strict Profile (0.85 threshold)
        pVoiceCred->SetSensitivityProfile(PROFILE_STRICT);
        assert(pVoiceCred->GetSensitivityProfile() == PROFILE_STRICT);
        assert(fabs(pVoiceCred->GetSensitivityThreshold() - 0.85f) < 0.001f);

        // 3. Balanced Profile (0.78 threshold - default)
        pVoiceCred->SetSensitivityProfile(PROFILE_BALANCED);
        assert(pVoiceCred->GetSensitivityProfile() == PROFILE_BALANCED);
        assert(fabs(pVoiceCred->GetSensitivityThreshold() - 0.78f) < 0.001f);
    }
    std::cout << "       Sensitivity Profile test PASSED." << std::endl;

    // -------------------------------------------------------------
    // Issue 31: Named Pipe Retry & Offline Graceful Fallback Check
    // -------------------------------------------------------------
    std::cout << "[11/11] Issue 31: Testing NamedPipeClient offline probe & retry safety..." << std::endl;
    {
        NamedPipeClient pipeClient;
        // Connect against inactive/closed timeout should return FALSE cleanly without hanging or crashing
        BOOL connected = pipeClient.Connect(150);
        (void)connected; // Either FALSE (CI without daemon) or TRUE (live daemon) is valid; must not deadlock
        pipeClient.Disconnect();
    }
    std::cout << "       NamedPipeClient probe safety test PASSED." << std::endl;

    pCredential->Release();
    pProvider->Release();
    FreeLibrary(hDll);

    std::cout << "==================================================" << std::endl;
    std::cout << "SUCCESS: All COM, IPC, LSA, and Lockout tests passed!" << std::endl;
    std::cout << "==================================================" << std::endl;
    return 0;
}
