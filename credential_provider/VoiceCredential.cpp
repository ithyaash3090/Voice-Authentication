// VoiceCredential.cpp - Implementation of ICredentialProviderCredential2 and LSA Logon Submission
#include "VoiceCredential.h"
#include <cstdio>
#include <sddl.h>

VoiceCredential::VoiceCredential() :
    _cRef(1),
    _cpus(CPUS_LOGON),
    _pEvents(nullptr),
    _bSelected(FALSE),
    _bAuthenticated(FALSE),
    _dwFailureCount(0),
    _bLockedOut(FALSE),
    _sensitivityProfile(PROFILE_BALANCED),
    _fSensitivityThreshold(0.78f)
{
    InitializeCriticalSection(&_csEvents);

    StringCchCopyW(_szLabel, ARRAYSIZE(_szLabel), L"Voice Authentication");
    StringCchCopyW(_szStatus, ARRAYSIZE(_szStatus), L"Ready. Click to speak your passphrase.");
    StringCchCopyW(_szSubmit, ARRAYSIZE(_szSubmit), L"Authenticate");

    ZeroMemory(_szUsername, sizeof(_szUsername));
    ZeroMemory(_szDomain, sizeof(_szDomain));
    ZeroMemory(_szPassword, sizeof(_szPassword));
    ZeroMemory(_szUserSid, sizeof(_szUserSid));

    LoadEnrolledIdentity();
}

VoiceCredential::~VoiceCredential()
{
    _pipeClient.StopListening();

    EnterCriticalSection(&_csEvents);
    if (_pEvents)
    {
        _pEvents->Release();
        _pEvents = nullptr;
    }
    LeaveCriticalSection(&_csEvents);
    DeleteCriticalSection(&_csEvents);

    SecureZeroMemory(_szPassword, sizeof(_szPassword));
}

void VoiceCredential::LoadEnrolledIdentity()
{
    // Retrieve default computer name for local account logon
    DWORD dwDomainLen = ARRAYSIZE(_szDomain);
    if (!GetComputerNameW(_szDomain, &dwDomainLen))
    {
        StringCchCopyW(_szDomain, ARRAYSIZE(_szDomain), L".");
    }

    // Attempt to load enrolled username from user_voiceprint.dat (module parent root or cwd)
    WCHAR szProfilePath[MAX_PATH] = L"user_voiceprint.dat";
    HMODULE hMod = nullptr;
    if (GetModuleHandleExW(
        GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
        reinterpret_cast<LPCWSTR>(&VoiceCredential::LookupMsv10PackageId),
        &hMod) && hMod != nullptr)
    {
        WCHAR szModuleDir[MAX_PATH] = { 0 };
        if (GetModuleFileNameW(hMod, szModuleDir, ARRAYSIZE(szModuleDir)) > 0)
        {
            PathRemoveFileSpecW(szModuleDir); // removes DLL filename (leaves credential_provider dir)
            PathRemoveFileSpecW(szModuleDir); // removes credential_provider -> project root
            StringCchPrintfW(szProfilePath, ARRAYSIZE(szProfilePath), L"%s\\user_voiceprint.dat", szModuleDir);
        }
    }

    BOOL bLoaded = FALSE;
    FILE* fp = nullptr;
    if (_wfopen_s(&fp, szProfilePath, L"r") != 0 || fp == nullptr)
    {
        _wfopen_s(&fp, L"user_voiceprint.dat", L"r");
    }
    if (fp != nullptr)
    {
        char line[512];
        while (fgets(line, sizeof(line), fp))
        {
            char* pUser = strstr(line, "\"username\":");
            if (pUser)
            {
                char* pQuote1 = strchr(pUser + 11, '"');
                if (pQuote1)
                {
                    char* pQuote2 = strchr(pQuote1 + 1, '"');
                    if (pQuote2)
                    {
                        *pQuote2 = '\0';
                        MultiByteToWideChar(CP_UTF8, 0, pQuote1 + 1, -1, _szUsername, ARRAYSIZE(_szUsername));
                        bLoaded = TRUE;
                        break;
                    }
                }
            }
        }
        fclose(fp);
    }

    if (!bLoaded)
    {
        // Fallback to active logged-in user
        DWORD dwUserLen = ARRAYSIZE(_szUsername);
        if (!GetUserNameW(_szUsername, &dwUserLen))
        {
            StringCchCopyW(_szUsername, ARRAYSIZE(_szUsername), L"user");
        }
    }
}

ULONG VoiceCredential::LookupMsv10PackageId()
{
    ULONG ulAuthPackage = 0;
    HANDLE hLsa = nullptr;

    NTSTATUS status = LsaConnectUntrusted(&hLsa);
    if (status == 0 && hLsa != nullptr)
    {
        LSA_STRING pkgName;
        pkgName.Buffer = (PCHAR)MSV1_0_PACKAGE_NAME;
        pkgName.Length = (USHORT)strlen(pkgName.Buffer);
        pkgName.MaximumLength = pkgName.Length + 1;

        status = LsaLookupAuthenticationPackage(hLsa, &pkgName, &ulAuthPackage);
        LsaDeregisterLogonProcess(hLsa);
    }

    if (ulAuthPackage == 0)
    {
        ulAuthPackage = 1; // Default fallback index for MSV1_0
    }

    return ulAuthPackage;
}

HRESULT VoiceCredential::Initialize(DWORD cpus)
{
    _cpus = cpus;
    return S_OK;
}

void VoiceCredential::SetStatusText(PCWSTR pszStatus)
{
    if (pszStatus)
    {
        StringCchCopyW(_szStatus, ARRAYSIZE(_szStatus), pszStatus);
        EnterCriticalSection(&_csEvents);
        if (_pEvents)
        {
            _pEvents->SetFieldString(this, VPFI_STATUS, _szStatus);
        }
        LeaveCriticalSection(&_csEvents);
    }
}

void VoiceCredential::ResetLockout()
{
    _dwFailureCount = 0;
    _bLockedOut = FALSE;
    SetStatusText(L"Ready. Click to speak your passphrase.");
    EnterCriticalSection(&_csEvents);
    if (_pEvents)
    {
        _pEvents->SetFieldString(this, VPFI_STATUS, _szStatus);
        _pEvents->SetFieldState(this, VPFI_SUBMIT, CPFS_DISPLAY_IN_SELECTED_TILE);
        _pEvents->SetFieldInteractiveState(this, VPFI_SUBMIT, CPFIS_FOCUSED);
    }
    LeaveCriticalSection(&_csEvents);
}

void VoiceCredential::SetSensitivityProfile(SensitivityProfile profile)
{
    _sensitivityProfile = profile;
    switch (profile)
    {
    case PROFILE_RELAXED:
        _fSensitivityThreshold = 0.70f;
        break;
    case PROFILE_STRICT:
        _fSensitivityThreshold = 0.85f;
        break;
    case PROFILE_BALANCED:
    default:
        _fSensitivityThreshold = 0.78f;
        break;
    }
}

// INamedPipeCallback Implementation (Issue 10)
void VoiceCredential::OnStatusChanged(PCWSTR pszStatus)
{
    SetStatusText(pszStatus);
}

void VoiceCredential::OnAuthSuccess(PCWSTR pszUsername, PCWSTR pszSecret)
{
    if (_bLockedOut)
    {
        SetStatusText(L"Voice lockout active. Please use Windows PIN or Password.");
        return;
    }

    _dwFailureCount = 0;

    if (pszUsername && *pszUsername)
    {
        StringCchCopyW(_szUsername, ARRAYSIZE(_szUsername), pszUsername);
    }
    if (pszSecret && *pszSecret)
    {
        StringCchCopyW(_szPassword, ARRAYSIZE(_szPassword), pszSecret);
    }

    _bAuthenticated = TRUE;
    SetStatusText(L"Voice verified! Unlocking desktop...");

    EnterCriticalSection(&_csEvents);
    if (_pEvents)
    {
        _pEvents->SetFieldString(this, VPFI_STATUS, _szStatus);
        _pEvents->SetFieldState(this, VPFI_SUBMIT, CPFS_DISPLAY_IN_SELECTED_TILE);
        _pEvents->SetFieldInteractiveState(this, VPFI_SUBMIT, CPFIS_FOCUSED);
    }
    LeaveCriticalSection(&_csEvents);
}

void VoiceCredential::OnAuthFailed(PCWSTR pszReason)
{
    _bAuthenticated = FALSE;
    _dwFailureCount++;

    if (_dwFailureCount >= MAX_FAILED_ATTEMPTS)
    {
        _bLockedOut = TRUE;
        SetStatusText(L"Voice lockout: 3 failed attempts. Please use PIN or Password.");
        EnterCriticalSection(&_csEvents);
        if (_pEvents)
        {
            _pEvents->SetFieldString(this, VPFI_STATUS, _szStatus);
            _pEvents->SetFieldState(this, VPFI_SUBMIT, CPFS_HIDDEN);
            _pEvents->SetFieldInteractiveState(this, VPFI_SUBMIT, CPFIS_NONE);
        }
        LeaveCriticalSection(&_csEvents);
        return;
    }

    WCHAR szMessage[256];
    if (pszReason && wcsstr(pszReason, L"SPOOF"))
    {
        StringCchPrintfW(szMessage, ARRAYSIZE(szMessage),
            L"Anti-spoof alert: Audio rejected (Attempt %u of %u).",
            _dwFailureCount, MAX_FAILED_ATTEMPTS);
    }
    else if (pszReason && wcsstr(pszReason, L"NO_SPEECH"))
    {
        StringCchPrintfW(szMessage, ARRAYSIZE(szMessage),
            L"No speech detected (Attempt %u of %u). Speak louder.",
            _dwFailureCount, MAX_FAILED_ATTEMPTS);
    }
    else if (pszReason && wcsstr(pszReason, L"PHRASE_MISMATCH"))
    {
        StringCchPrintfW(szMessage, ARRAYSIZE(szMessage),
            L"Passphrase mismatch (Attempt %u of %u). Retry or use PIN.",
            _dwFailureCount, MAX_FAILED_ATTEMPTS);
    }
    else if (pszReason && wcsstr(pszReason, L"VAULT_EMPTY"))
    {
        StringCchPrintfW(szMessage, ARRAYSIZE(szMessage),
            L"Voice matched, but password not in vault. Run store_credential.py.");
    }
    else
    {
        StringCchPrintfW(szMessage, ARRAYSIZE(szMessage),
            L"Voice mismatch (Attempt %u of %u). Retry or use PIN.",
            _dwFailureCount, MAX_FAILED_ATTEMPTS);
    }
    SetStatusText(szMessage);
}

void VoiceCredential::SimulateAuthSuccess(PCWSTR pszUsername, PCWSTR pszPassword)
{
    if (_bLockedOut)
    {
        return;
    }
    _dwFailureCount = 0;
    if (pszUsername && *pszUsername)
    {
        StringCchCopyW(_szUsername, ARRAYSIZE(_szUsername), pszUsername);
    }
    if (pszPassword && *pszPassword)
    {
        StringCchCopyW(_szPassword, ARRAYSIZE(_szPassword), pszPassword);
    }
    _bAuthenticated = TRUE;
    StringCchCopyW(_szStatus, ARRAYSIZE(_szStatus), L"Voice verified! Unlocking desktop...");
}

void VoiceCredential::SimulateAuthFailure(PCWSTR pszReason)
{
    OnAuthFailed(pszReason);
}

// IUnknown
HRESULT VoiceCredential::QueryInterface(REFIID riid, void** ppv)
{
    if (!ppv)
    {
        return E_POINTER;
    }
    if (riid == IID_IUnknown || riid == IID_ICredentialProviderCredential)
    {
        *ppv = static_cast<ICredentialProviderCredential*>(this);
        AddRef();
        return S_OK;
    }
    if (riid == IID_ICredentialProviderCredential2)
    {
        *ppv = static_cast<ICredentialProviderCredential2*>(this);
        AddRef();
        return S_OK;
    }
    *ppv = nullptr;
    return E_NOINTERFACE;
}

ULONG VoiceCredential::AddRef()
{
    return InterlockedIncrement(&_cRef);
}

ULONG VoiceCredential::Release()
{
    LONG cRef = InterlockedDecrement(&_cRef);
    if (!cRef)
    {
        delete this;
    }
    return cRef;
}

// ICredentialProviderCredential
HRESULT VoiceCredential::Advise(ICredentialProviderCredentialEvents* pcpce)
{
    EnterCriticalSection(&_csEvents);
    if (_pEvents)
    {
        _pEvents->Release();
    }
    _pEvents = pcpce;
    if (_pEvents)
    {
        _pEvents->AddRef();
    }
    LeaveCriticalSection(&_csEvents);
    return S_OK;
}

HRESULT VoiceCredential::UnAdvise()
{
    EnterCriticalSection(&_csEvents);
    if (_pEvents)
    {
        _pEvents->Release();
        _pEvents = nullptr;
    }
    LeaveCriticalSection(&_csEvents);
    return S_OK;
}

HRESULT VoiceCredential::SetSelected(BOOL* pbAutoLogon)
{
    _bSelected = TRUE;
    if (pbAutoLogon)
    {
        *pbAutoLogon = FALSE;
    }

    if (_bLockedOut)
    {
        SetStatusText(L"Voice lockout: 3 failed attempts. Please use PIN or Password.");
        return S_OK;
    }

    SetStatusText(L"Listening for passphrase... Speak now.");

    // Start asynchronous Named Pipe IPC listener
    _pipeClient.StartListening(this);

    return S_OK;
}

HRESULT VoiceCredential::SetDeselected()
{
    _bSelected = FALSE;
    _pipeClient.StopListening();
    SetStatusText(L"Ready. Click to speak your passphrase.");
    return S_OK;
}

HRESULT VoiceCredential::GetFieldState(
    DWORD dwFieldID,
    CREDENTIAL_PROVIDER_FIELD_STATE* pcpfs,
    CREDENTIAL_PROVIDER_FIELD_INTERACTIVE_STATE* pcpfis)
{
    if (!pcpfs || !pcpfis)
    {
        return E_POINTER;
    }

    switch (dwFieldID)
    {
    case VPFI_TILEIMAGE:
        *pcpfs = CPFS_DISPLAY_IN_BOTH;
        *pcpfis = CPFIS_NONE;
        break;

    case VPFI_LABEL:
        *pcpfs = CPFS_DISPLAY_IN_BOTH;
        *pcpfis = CPFIS_NONE;
        break;

    case VPFI_STATUS:
        *pcpfs = CPFS_DISPLAY_IN_SELECTED_TILE;
        *pcpfis = CPFIS_NONE;
        break;

    case VPFI_SUBMIT:
        if (_bLockedOut)
        {
            *pcpfs = CPFS_HIDDEN;
            *pcpfis = CPFIS_NONE;
        }
        else
        {
            *pcpfs = CPFS_DISPLAY_IN_SELECTED_TILE;
            *pcpfis = CPFIS_FOCUSED;
        }
        break;

    default:
        *pcpfs = CPFS_HIDDEN;
        *pcpfis = CPFIS_NONE;
        return E_INVALIDARG;
    }

    return S_OK;
}

HRESULT VoiceCredential::GetStringValue(DWORD dwFieldID, PWSTR* ppsz)
{
    if (!ppsz)
    {
        return E_POINTER;
    }
    *ppsz = nullptr;

    switch (dwFieldID)
    {
    case VPFI_LABEL:
        return SHStrDupW(_szLabel, ppsz);

    case VPFI_STATUS:
        return SHStrDupW(_szStatus, ppsz);

    case VPFI_SUBMIT:
        return SHStrDupW(_szSubmit, ppsz);

    default:
        return E_INVALIDARG;
    }
}

HRESULT VoiceCredential::GetBitmapValue(DWORD dwFieldID, HBITMAP* phbmp)
{
    if (!phbmp)
    {
        return E_POINTER;
    }
    *phbmp = nullptr;

    if (dwFieldID == VPFI_TILEIMAGE)
    {
        HDC hdcScreen = GetDC(nullptr);
        HDC hdcMem = CreateCompatibleDC(hdcScreen);
        HBITMAP hbmp = CreateCompatibleBitmap(hdcScreen, 64, 64);
        HGDIOBJ hOld = SelectObject(hdcMem, hbmp);

        HBRUSH hBrushBg = CreateSolidBrush(RGB(30, 41, 59));
        RECT rc = { 0, 0, 64, 64 };
        FillRect(hdcMem, &rc, hBrushBg);
        DeleteObject(hBrushBg);

        HBRUSH hBrushMic = CreateSolidBrush(RGB(59, 130, 246));
        SelectObject(hdcMem, hBrushMic);
        Ellipse(hdcMem, 22, 14, 42, 38);
        DeleteObject(hBrushMic);

        SelectObject(hdcMem, hOld);
        DeleteDC(hdcMem);
        ReleaseDC(nullptr, hdcScreen);

        *phbmp = hbmp;
        return S_OK;
    }

    return E_INVALIDARG;
}

HRESULT VoiceCredential::GetCheckboxValue(DWORD dwFieldID, BOOL* pbChecked, PWSTR* ppszLabel)
{
    UNREFERENCED_PARAMETER(dwFieldID);
    UNREFERENCED_PARAMETER(pbChecked);
    UNREFERENCED_PARAMETER(ppszLabel);
    return E_NOTIMPL;
}

HRESULT VoiceCredential::GetSubmitButtonValue(DWORD dwFieldID, DWORD* pdwAdjacentTo)
{
    if (dwFieldID == VPFI_SUBMIT)
    {
        if (pdwAdjacentTo)
        {
            *pdwAdjacentTo = VPFI_STATUS;
        }
        return S_OK;
    }
    return E_INVALIDARG;
}

HRESULT VoiceCredential::GetComboBoxValueCount(DWORD dwFieldID, DWORD* pcItems, DWORD* pdwSelectedItem)
{
    UNREFERENCED_PARAMETER(dwFieldID);
    UNREFERENCED_PARAMETER(pcItems);
    UNREFERENCED_PARAMETER(pdwSelectedItem);
    return E_NOTIMPL;
}

HRESULT VoiceCredential::GetComboBoxValueAt(DWORD dwFieldID, DWORD dwItem, PWSTR* ppszItem)
{
    UNREFERENCED_PARAMETER(dwFieldID);
    UNREFERENCED_PARAMETER(dwItem);
    UNREFERENCED_PARAMETER(ppszItem);
    return E_NOTIMPL;
}

HRESULT VoiceCredential::SetStringValue(DWORD dwFieldID, PCWSTR psz)
{
    if (dwFieldID == VPFI_STATUS && psz)
    {
        SetStatusText(psz);
        return S_OK;
    }
    return E_NOTIMPL;
}

HRESULT VoiceCredential::SetCheckboxValue(DWORD dwFieldID, BOOL bChecked)
{
    UNREFERENCED_PARAMETER(dwFieldID);
    UNREFERENCED_PARAMETER(bChecked);
    return E_NOTIMPL;
}

HRESULT VoiceCredential::SetComboBoxSelectedValue(DWORD dwFieldID, DWORD dwSelectedItem)
{
    UNREFERENCED_PARAMETER(dwFieldID);
    UNREFERENCED_PARAMETER(dwSelectedItem);
    return E_NOTIMPL;
}

HRESULT VoiceCredential::CommandLinkClicked(DWORD dwFieldID)
{
    UNREFERENCED_PARAMETER(dwFieldID);
    return E_NOTIMPL;
}

// Issue 11: LSA MSV1_0_INTERACTIVE_LOGON Serialization Packaging
HRESULT VoiceCredential::PackageLogonData(
    PCWSTR pszDomain,
    PCWSTR pszUsername,
    PCWSTR pszPassword,
    CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION* pcpcs)
{
    if (!pcpcs)
    {
        return E_POINTER;
    }

    size_t cchDomain = pszDomain ? wcslen(pszDomain) : 0;
    size_t cchUser = pszUsername ? wcslen(pszUsername) : 0;
    size_t cchPassword = pszPassword ? wcslen(pszPassword) : 0;

    DWORD cbDomain = (DWORD)(cchDomain * sizeof(WCHAR));
    DWORD cbUser = (DWORD)(cchUser * sizeof(WCHAR));
    DWORD cbPassword = (DWORD)(cchPassword * sizeof(WCHAR));

    DWORD cbLogonStruct = sizeof(MSV1_0_INTERACTIVE_LOGON);
    DWORD cbTotal = cbLogonStruct + cbDomain + cbUser + cbPassword;

    BYTE* pBuffer = (BYTE*)CoTaskMemAlloc(cbTotal);
    if (!pBuffer)
    {
        return E_OUTOFMEMORY;
    }
    ZeroMemory(pBuffer, cbTotal);

    PMSV1_0_INTERACTIVE_LOGON pLogon = (PMSV1_0_INTERACTIVE_LOGON)pBuffer;
    pLogon->MessageType = (_cpus == CPUS_UNLOCK_WORKSTATION) ?
        MsV1_0WorkstationUnlockLogon : MsV1_0InteractiveLogon;

    BYTE* pCursor = pBuffer + cbLogonStruct;

    // Domain
    pLogon->LogonDomainName.Length = (USHORT)cbDomain;
    pLogon->LogonDomainName.MaximumLength = (USHORT)cbDomain;
    pLogon->LogonDomainName.Buffer = (PWSTR)pCursor;
    if (cbDomain > 0)
    {
        CopyMemory(pCursor, pszDomain, cbDomain);
        pCursor += cbDomain;
    }

    // Username
    pLogon->UserName.Length = (USHORT)cbUser;
    pLogon->UserName.MaximumLength = (USHORT)cbUser;
    pLogon->UserName.Buffer = (PWSTR)pCursor;
    if (cbUser > 0)
    {
        CopyMemory(pCursor, pszUsername, cbUser);
        pCursor += cbUser;
    }

    // Password
    pLogon->Password.Length = (USHORT)cbPassword;
    pLogon->Password.MaximumLength = (USHORT)cbPassword;
    pLogon->Password.Buffer = (PWSTR)pCursor;
    if (cbPassword > 0)
    {
        CopyMemory(pCursor, pszPassword, cbPassword);
        pCursor += cbPassword;
    }

    pcpcs->ulAuthenticationPackage = LookupMsv10PackageId();
    pcpcs->clsidCredentialProvider = CLSID_VoiceCredentialProvider;
    pcpcs->cbSerialization = cbTotal;
    pcpcs->rgbSerialization = pBuffer;

    return S_OK;
}

HRESULT VoiceCredential::GetSerialization(
    CREDENTIAL_PROVIDER_GET_SERIALIZATION_RESPONSE* pcpgsr,
    CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION* pcpcs,
    PWSTR* ppszOptionalStatusText,
    CREDENTIAL_PROVIDER_STATUS_ICON* pcpsiOptionalStatusIcon)
{
    if (!pcpgsr || !pcpcs)
    {
        return E_POINTER;
    }

    if (ppszOptionalStatusText)
    {
        *ppszOptionalStatusText = nullptr;
    }
    if (pcpsiOptionalStatusIcon)
    {
        *pcpsiOptionalStatusIcon = CPSI_NONE;
    }

    if (_bAuthenticated && !_bLockedOut)
    {
        HRESULT hr = PackageLogonData(_szDomain, _szUsername, _szPassword, pcpcs);
        if (SUCCEEDED(hr))
        {
            *pcpgsr = CPGSR_RETURN_CREDENTIAL_FINISHED;
            return S_OK;
        }
    }

    *pcpgsr = CPGSR_NO_CREDENTIAL_FINISHED;
    pcpcs->ulAuthenticationPackage = 0;
    pcpcs->cbSerialization = 0;
    pcpcs->rgbSerialization = nullptr;

    return S_OK;
}

HRESULT VoiceCredential::ReportResult(
    NTSTATUS ntsStatus,
    NTSTATUS ntsSubstatus,
    PWSTR* ppszOptionalStatusText,
    CREDENTIAL_PROVIDER_STATUS_ICON* pcpsiOptionalStatusIcon)
{
    UNREFERENCED_PARAMETER(ntsSubstatus);

    if (ppszOptionalStatusText)
    {
        *ppszOptionalStatusText = nullptr;
    }
    if (pcpsiOptionalStatusIcon)
    {
        *pcpsiOptionalStatusIcon = CPSI_NONE;
    }

    if (ntsStatus == 0) // STATUS_SUCCESS
    {
        _dwFailureCount = 0;
        _bLockedOut = FALSE;
        SetStatusText(L"Welcome! Unlocked.");
        if (pcpsiOptionalStatusIcon)
        {
            *pcpsiOptionalStatusIcon = CPSI_SUCCESS;
        }
    }
    else
    {
        _dwFailureCount++;
        if (_dwFailureCount >= MAX_FAILED_ATTEMPTS)
        {
            _bLockedOut = TRUE;
            SetStatusText(L"Voice lockout: 3 failed attempts. Please use PIN or Password.");
        }
        else
        {
            SetStatusText(L"Windows logon failed. Please use your backup PIN/Password.");
        }
        if (pcpsiOptionalStatusIcon)
        {
            *pcpsiOptionalStatusIcon = CPSI_ERROR;
        }
    }

    // Securely wipe sensitive password from memory
    SecureZeroMemory(_szPassword, sizeof(_szPassword));
    _bAuthenticated = FALSE;

    return S_OK;
}

void VoiceCredential::SetUserSid(PCWSTR pszSid)
{
    if (pszSid && *pszSid)
    {
        StringCchCopyW(_szUserSid, ARRAYSIZE(_szUserSid), pszSid);
    }
}

HRESULT VoiceCredential::GetUserSid(PWSTR* ppszSid)
{
    if (!ppszSid)
    {
        return E_POINTER;
    }
    *ppszSid = nullptr;

    if (_szUserSid[0] != L'\0')
    {
        if (SUCCEEDED(SHStrDupW(_szUserSid, ppszSid)))
        {
            return S_OK;
        }
    }

    if (_szUsername[0] != L'\0')
    {
        BYTE sidBuffer[SECURITY_MAX_SID_SIZE];
        DWORD cbSid = sizeof(sidBuffer);
        WCHAR szDomainName[128] = { 0 };
        DWORD cchDomain = ARRAYSIZE(szDomainName);
        SID_NAME_USE sidUse = SidTypeUser;

        if (LookupAccountNameW(nullptr, _szUsername, sidBuffer, &cbSid, szDomainName, &cchDomain, &sidUse))
        {
            LPWSTR pszStringSid = nullptr;
            if (ConvertSidToStringSidW(sidBuffer, &pszStringSid) && pszStringSid != nullptr)
            {
                HRESULT hr = SHStrDupW(pszStringSid, ppszSid);
                LocalFree(pszStringSid);
                if (SUCCEEDED(hr))
                {
                    return S_OK;
                }
            }
        }
    }

    // Return S_FALSE (not E_NOTIMPL) per Windows 11 LogonUI Credential Provider V2 spec
    return S_FALSE;
}
