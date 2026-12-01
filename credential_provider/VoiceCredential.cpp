// VoiceCredential.cpp - Implementation of ICredentialProviderCredential2 and LSA Logon Submission
#include "VoiceCredential.h"
#include <sddl.h>
#include <cstdio>
#include <cstring>

static const UINT WM_VOICE_STATUS = WM_APP + 101;
static const UINT WM_VOICE_RESULT = WM_APP + 102;
static const WCHAR VOICE_NOTIFY_WNDCLASS[] = L"VoiceAuthCredNotifyClass";

VoiceCredential::VoiceCredential() :
    _cRef(1),
    _cpus(CPUS_LOGON),
    _pEvents(nullptr),
    _pProviderEvents(nullptr),
    _upAdviseContext(0),
    _bSelected(FALSE),
    _hwndNotify(nullptr),
    _pendingType(EVENT_NONE),
    _bAuthenticated(FALSE),
    _bAutoLogonPending(FALSE),
    _dwFailureCount(0),
    _bLockedOut(FALSE),
    _sensitivityProfile(PROFILE_BALANCED),
    _fSensitivityThreshold(0.78f)
{
    InitializeCriticalSection(&_csState);

    StringCchCopyW(_szLabel, ARRAYSIZE(_szLabel), L"Voice Authentication");
    StringCchCopyW(_szStatus, ARRAYSIZE(_szStatus), L"Ready. Click to speak your passphrase.");
    StringCchCopyW(_szSubmit, ARRAYSIZE(_szSubmit), L"Authenticate");

    ZeroMemory(_szPendingStatus, sizeof(_szPendingStatus));
    ZeroMemory(_szPendingUser, sizeof(_szPendingUser));
    ZeroMemory(_szPendingSecret, sizeof(_szPendingSecret));
    ZeroMemory(_szPendingReason, sizeof(_szPendingReason));

    ZeroMemory(_szUsername, sizeof(_szUsername));
    ZeroMemory(_szDomain, sizeof(_szDomain));
    ZeroMemory(_szPassword, sizeof(_szPassword));
    ZeroMemory(_szUserSid, sizeof(_szUserSid));

    LoadEnrolledIdentity();
}

VoiceCredential::~VoiceCredential()
{
    _pipeClient.StopListening();
    DestroyNotifyWindow();

    if (_pEvents)
    {
        _pEvents->Release();
        _pEvents = nullptr;
    }
    if (_pProviderEvents)
    {
        _pProviderEvents->Release();
        _pProviderEvents = nullptr;
    }

    SecureZeroMemory(_szPassword, sizeof(_szPassword));
    SecureZeroMemory(_szPendingSecret, sizeof(_szPendingSecret));
    DeleteCriticalSection(&_csState);
}

void VoiceCredential::LoadEnrolledIdentity()
{
    // Retrieve default computer name for local account logon
    DWORD dwDomainLen = ARRAYSIZE(_szDomain);
    if (!GetComputerNameW(_szDomain, &dwDomainLen))
    {
        StringCchCopyW(_szDomain, ARRAYSIZE(_szDomain), L".");
    }

    // Build path to user_voiceprint.dat from registry InstallDir if present, else relative path
    WCHAR szVoiceprintPath[MAX_PATH] = { 0 };
    HKEY hKey = nullptr;
    if (RegOpenKeyExW(HKEY_LOCAL_MACHINE, L"SOFTWARE\\VoiceAuthentication", 0, KEY_READ, &hKey) == ERROR_SUCCESS)
    {
        WCHAR szInstallDir[MAX_PATH] = { 0 };
        DWORD cbData = sizeof(szInstallDir);
        if (RegQueryValueExW(hKey, L"InstallDir", nullptr, nullptr, reinterpret_cast<BYTE*>(szInstallDir), &cbData) == ERROR_SUCCESS)
        {
            size_t len = wcslen(szInstallDir);
            if (len > 0 && szInstallDir[len - 1] != L'\\')
            {
                StringCchPrintfW(szVoiceprintPath, ARRAYSIZE(szVoiceprintPath), L"%s\\user_voiceprint.dat", szInstallDir);
            }
            else
            {
                StringCchPrintfW(szVoiceprintPath, ARRAYSIZE(szVoiceprintPath), L"%suser_voiceprint.dat", szInstallDir);
            }
        }
        RegCloseKey(hKey);
    }

    if (szVoiceprintPath[0] == L'\0')
    {
        StringCchCopyW(szVoiceprintPath, ARRAYSIZE(szVoiceprintPath), L"user_voiceprint.dat");
    }

    BOOL bLoaded = FALSE;
    FILE* fp = nullptr;
    if (_wfopen_s(&fp, szVoiceprintPath, L"r") == 0 && fp != nullptr)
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
        DWORD dwUserLen = ARRAYSIZE(_szUsername);
        if (!GetUserNameW(_szUsername, &dwUserLen))
        {
            StringCchCopyW(_szUsername, ARRAYSIZE(_szUsername), L"user");
        }
    }

    // Attempt best-effort SID lookup for the resolved local username
    BYTE sidBuffer[SECURITY_MAX_SID_SIZE];
    DWORD cbSid = sizeof(sidBuffer);
    WCHAR szRefDomain[128] = { 0 };
    DWORD cchRefDomain = ARRAYSIZE(szRefDomain);
    SID_NAME_USE sidUse = SidTypeUnknown;
    if (LookupAccountNameW(nullptr, _szUsername, sidBuffer, &cbSid, szRefDomain, &cchRefDomain, &sidUse))
    {
        LPWSTR pszSidStr = nullptr;
        if (ConvertSidToStringSidW(sidBuffer, &pszSidStr) && pszSidStr)
        {
            StringCchCopyW(_szUserSid, ARRAYSIZE(_szUserSid), pszSidStr);
            LocalFree(pszSidStr);
        }
    }
}

void VoiceCredential::SetProviderEvents(ICredentialProviderEvents* pProviderEvents, UINT_PTR upAdviseContext)
{
    if (_pProviderEvents)
    {
        _pProviderEvents->Release();
        _pProviderEvents = nullptr;
    }
    _pProviderEvents = pProviderEvents;
    _upAdviseContext = upAdviseContext;
    if (_pProviderEvents)
    {
        _pProviderEvents->AddRef();
    }
}

void VoiceCredential::SetUserIdentity(PCWSTR pszSid, PCWSTR pszDomain, PCWSTR pszUsername)
{
    if (pszSid && *pszSid)
    {
        StringCchCopyW(_szUserSid, ARRAYSIZE(_szUserSid), pszSid);
    }
    if (pszDomain && *pszDomain)
    {
        StringCchCopyW(_szDomain, ARRAYSIZE(_szDomain), pszDomain);
    }
    if (pszUsername && *pszUsername)
    {
        StringCchCopyW(_szUsername, ARRAYSIZE(_szUsername), pszUsername);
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

void VoiceCredential::EnsureNotifyWindow()
{
    if (_hwndNotify && IsWindow(_hwndNotify))
    {
        return;
    }

    HMODULE hMod = nullptr;
    GetModuleHandleExW(
        GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
        reinterpret_cast<LPCWSTR>(&VoiceCredential::NotifyWndProc),
        &hMod
    );

    WNDCLASSEXW wc = { 0 };
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = NotifyWndProc;
    wc.hInstance = hMod;
    wc.lpszClassName = VOICE_NOTIFY_WNDCLASS;
    RegisterClassExW(&wc);

    _hwndNotify = CreateWindowExW(
        0,
        VOICE_NOTIFY_WNDCLASS,
        L"",
        0,
        0, 0, 0, 0,
        HWND_MESSAGE,
        nullptr,
        hMod,
        this
    );
}

void VoiceCredential::DestroyNotifyWindow()
{
    HWND hwnd = nullptr;
    EnterCriticalSection(&_csState);
    hwnd = _hwndNotify;
    _hwndNotify = nullptr;
    LeaveCriticalSection(&_csState);

    if (hwnd && IsWindow(hwnd))
    {
        SetWindowLongPtrW(hwnd, GWLP_USERDATA, 0);
        DestroyWindow(hwnd);
    }
}

LRESULT CALLBACK VoiceCredential::NotifyWndProc(HWND hwnd, UINT uMsg, WPARAM wParam, LPARAM lParam)
{
    if (uMsg == WM_NCCREATE)
    {
        CREATESTRUCTW* pcs = reinterpret_cast<CREATESTRUCTW*>(lParam);
        if (pcs)
        {
            SetWindowLongPtrW(hwnd, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(pcs->lpCreateParams));
        }
        return TRUE;
    }

    VoiceCredential* pThis = reinterpret_cast<VoiceCredential*>(GetWindowLongPtrW(hwnd, GWLP_USERDATA));
    if (pThis && (uMsg == WM_VOICE_STATUS || uMsg == WM_VOICE_RESULT))
    {
        if (uMsg == WM_VOICE_STATUS)
        {
            WCHAR szStatus[256] = { 0 };
            EnterCriticalSection(&pThis->_csState);
            StringCchCopyW(szStatus, ARRAYSIZE(szStatus), pThis->_szPendingStatus);
            LeaveCriticalSection(&pThis->_csState);
            pThis->ApplyStatusTextUi(szStatus);
        }
        else
        {
            pThis->ProcessPendingUiEvent();
        }
        return 0;
    }

    return DefWindowProcW(hwnd, uMsg, wParam, lParam);
}

void VoiceCredential::ProcessPendingUiEvent()
{
    PendingEventType evt = EVENT_NONE;
    WCHAR szUser[128] = { 0 };
    WCHAR szSecret[128] = { 0 };
    WCHAR szReason[128] = { 0 };

    EnterCriticalSection(&_csState);
    evt = _pendingType;
    _pendingType = EVENT_NONE;
    if (evt == EVENT_AUTH_SUCCESS)
    {
        StringCchCopyW(szUser, ARRAYSIZE(szUser), _szPendingUser);
        StringCchCopyW(szSecret, ARRAYSIZE(szSecret), _szPendingSecret);
        SecureZeroMemory(_szPendingSecret, sizeof(_szPendingSecret));
    }
    else if (evt == EVENT_AUTH_FAILED)
    {
        StringCchCopyW(szReason, ARRAYSIZE(szReason), _szPendingReason);
    }
    LeaveCriticalSection(&_csState);

    if (evt == EVENT_AUTH_SUCCESS)
    {
        ApplyAuthSuccessUi(szUser, szSecret);
    }
    else if (evt == EVENT_AUTH_FAILED)
    {
        ApplyAuthFailedUi(szReason);
    }

    SecureZeroMemory(szSecret, sizeof(szSecret));
}

void VoiceCredential::SetStatusText(PCWSTR pszStatus)
{
    ApplyStatusTextUi(pszStatus);
}

void VoiceCredential::ApplyStatusTextUi(PCWSTR pszStatus)
{
    if (pszStatus)
    {
        StringCchCopyW(_szStatus, ARRAYSIZE(_szStatus), pszStatus);
        if (_pEvents)
        {
            _pEvents->SetFieldString(this, VPFI_STATUS, _szStatus);
        }
    }
}

void VoiceCredential::ResetLockout()
{
    _dwFailureCount = 0;
    _bLockedOut = FALSE;
    _bAutoLogonPending = FALSE;
    ApplyStatusTextUi(L"Ready. Click to speak your passphrase.");
    if (_pEvents)
    {
        _pEvents->SetFieldString(this, VPFI_STATUS, _szStatus);
        _pEvents->SetFieldState(this, VPFI_SUBMIT, CPFS_DISPLAY_IN_SELECTED_TILE);
        _pEvents->SetFieldInteractiveState(this, VPFI_SUBMIT, CPFIS_FOCUSED);
    }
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

// INamedPipeCallback Implementation (marshal safely to STA UI thread if NotifyWindow is active)
void VoiceCredential::OnStatusChanged(PCWSTR pszStatus)
{
    if (!pszStatus)
    {
        return;
    }

    EnterCriticalSection(&_csState);
    HWND hwnd = _hwndNotify;
    if (hwnd && IsWindow(hwnd))
    {
        StringCchCopyW(_szPendingStatus, ARRAYSIZE(_szPendingStatus), pszStatus);
        LeaveCriticalSection(&_csState);
        PostMessageW(hwnd, WM_VOICE_STATUS, 0, 0);
        return;
    }
    LeaveCriticalSection(&_csState);

    ApplyStatusTextUi(pszStatus);
}

void VoiceCredential::OnAuthSuccess(PCWSTR pszUsername, PCWSTR pszSecret)
{
    EnterCriticalSection(&_csState);
    HWND hwnd = _hwndNotify;
    if (hwnd && IsWindow(hwnd))
    {
        _pendingType = EVENT_AUTH_SUCCESS;
        ZeroMemory(_szPendingUser, sizeof(_szPendingUser));
        ZeroMemory(_szPendingSecret, sizeof(_szPendingSecret));
        if (pszUsername && *pszUsername)
        {
            StringCchCopyW(_szPendingUser, ARRAYSIZE(_szPendingUser), pszUsername);
        }
        if (pszSecret && *pszSecret)
        {
            StringCchCopyW(_szPendingSecret, ARRAYSIZE(_szPendingSecret), pszSecret);
        }
        LeaveCriticalSection(&_csState);
        PostMessageW(hwnd, WM_VOICE_RESULT, 0, 0);
        return;
    }
    LeaveCriticalSection(&_csState);

    ApplyAuthSuccessUi(pszUsername, pszSecret);
}

void VoiceCredential::OnAuthFailed(PCWSTR pszReason)
{
    EnterCriticalSection(&_csState);
    HWND hwnd = _hwndNotify;
    if (hwnd && IsWindow(hwnd))
    {
        _pendingType = EVENT_AUTH_FAILED;
        ZeroMemory(_szPendingReason, sizeof(_szPendingReason));
        if (pszReason && *pszReason)
        {
            StringCchCopyW(_szPendingReason, ARRAYSIZE(_szPendingReason), pszReason);
        }
        LeaveCriticalSection(&_csState);
        PostMessageW(hwnd, WM_VOICE_RESULT, 0, 0);
        return;
    }
    LeaveCriticalSection(&_csState);

    ApplyAuthFailedUi(pszReason);
}

void VoiceCredential::ApplyAuthSuccessUi(PCWSTR pszUsername, PCWSTR pszSecret)
{
    if (_bLockedOut)
    {
        ApplyStatusTextUi(L"Voice lockout active. Please use Windows PIN or Password.");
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
    _bAutoLogonPending = TRUE;
    ApplyStatusTextUi(L"Voice verified! Unlocking desktop...");

    if (_pEvents)
    {
        _pEvents->SetFieldString(this, VPFI_STATUS, _szStatus);
        _pEvents->SetFieldState(this, VPFI_SUBMIT, CPFS_DISPLAY_IN_SELECTED_TILE);
        _pEvents->SetFieldInteractiveState(this, VPFI_SUBMIT, CPFIS_FOCUSED);
    }

    // Trigger Windows LogonUI to immediately serialize and unlock (one-shot)
    if (_pProviderEvents)
    {
        _pProviderEvents->CredentialsChanged(_upAdviseContext);
    }
}

void VoiceCredential::ApplyAuthFailedUi(PCWSTR pszReason)
{
    _bAuthenticated = FALSE;
    _bAutoLogonPending = FALSE;

    // Non-biometric service/infrastructure errors do not count against user lockout attempts
    if (pszReason && (wcsstr(pszReason, L"SERVICE_OFFLINE") || wcsstr(pszReason, L"PIPE_ERROR") ||
                      wcsstr(pszReason, L"VAULT_EMPTY") || wcsstr(pszReason, L"SERVICE_ERROR") ||
                      wcsstr(pszReason, L"TIMEOUT")))
    {
        if (wcsstr(pszReason, L"VAULT_EMPTY"))
        {
            ApplyStatusTextUi(L"Password not stored in vault. Run store_credential.py or use PIN.");
        }
        else if (wcsstr(pszReason, L"TIMEOUT"))
        {
            ApplyStatusTextUi(L"Listening timed out. Click Authenticate to retry or use PIN.");
        }
        else if (wcsstr(pszReason, L"SERVICE_OFFLINE"))
        {
            ApplyStatusTextUi(L"Voice service offline. Click Windows PIN or Password.");
        }
        else
        {
            ApplyStatusTextUi(L"Voice service unavailable. Please retry or click Windows PIN.");
        }
        return;
    }

    _dwFailureCount++;

    if (_dwFailureCount >= MAX_FAILED_ATTEMPTS)
    {
        _bLockedOut = TRUE;
        ApplyStatusTextUi(L"Voice lockout: 3 failed attempts. Please use PIN or Password.");
        if (_pEvents)
        {
            _pEvents->SetFieldString(this, VPFI_STATUS, _szStatus);
            _pEvents->SetFieldState(this, VPFI_SUBMIT, CPFS_HIDDEN);
            _pEvents->SetFieldInteractiveState(this, VPFI_SUBMIT, CPFIS_NONE);
        }
        return;
    }

    WCHAR szMessage[256];
    if (pszReason && wcsstr(pszReason, L"SPOOF"))
    {
        StringCchPrintfW(szMessage, ARRAYSIZE(szMessage),
            L"Anti-spoof alert: Audio rejected (Attempt %u of %u).",
            _dwFailureCount, MAX_FAILED_ATTEMPTS);
    }
    else if (pszReason && wcsstr(pszReason, L"MULTI_VOICE"))
    {
        StringCchPrintfW(szMessage, ARRAYSIZE(szMessage),
            L"Multiple voices detected (Attempt %u of %u). Speak alone.",
            _dwFailureCount, MAX_FAILED_ATTEMPTS);
    }
    else if (pszReason && wcsstr(pszReason, L"PHRASE_MISMATCH"))
    {
        StringCchPrintfW(szMessage, ARRAYSIZE(szMessage),
            L"Passphrase mismatch (Attempt %u of %u). Retry or use PIN.",
            _dwFailureCount, MAX_FAILED_ATTEMPTS);
    }
    else if (pszReason && wcsstr(pszReason, L"NO_SPEECH"))
    {
        StringCchPrintfW(szMessage, ARRAYSIZE(szMessage),
            L"No speech detected (Attempt %u of %u). Speak louder.",
            _dwFailureCount, MAX_FAILED_ATTEMPTS);
    }
    else
    {
        StringCchPrintfW(szMessage, ARRAYSIZE(szMessage),
            L"Voice mismatch (Attempt %u of %u). Retry or use PIN.",
            _dwFailureCount, MAX_FAILED_ATTEMPTS);
    }
    ApplyStatusTextUi(szMessage);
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
    _bAutoLogonPending = FALSE;
    StringCchCopyW(_szStatus, ARRAYSIZE(_szStatus), L"Voice verified! Unlocking desktop...");
}

void VoiceCredential::SimulateAuthFailure(PCWSTR pszReason)
{
    ApplyAuthFailedUi(pszReason);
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
    if (_pEvents)
    {
        _pEvents->Release();
    }
    _pEvents = pcpce;
    if (_pEvents)
    {
        _pEvents->AddRef();
        EnsureNotifyWindow();
    }
    else
    {
        DestroyNotifyWindow();
    }
    return S_OK;
}

HRESULT VoiceCredential::UnAdvise()
{
    _pipeClient.StopListening();
    DestroyNotifyWindow();
    if (_pEvents)
    {
        _pEvents->Release();
        _pEvents = nullptr;
    }
    return S_OK;
}

HRESULT VoiceCredential::SetSelected(BOOL* pbAutoLogon)
{
    _bSelected = TRUE;
    if (pbAutoLogon)
    {
        *pbAutoLogon = _bAutoLogonPending ? TRUE : FALSE;
    }

    if (_bAutoLogonPending && _bAuthenticated)
    {
        // Auto-logon is about to trigger GetSerialization; do not restart pipe listening
        return S_OK;
    }

    if (_bLockedOut)
    {
        ApplyStatusTextUi(L"Voice lockout: 3 failed attempts. Please use PIN or Password.");
        return S_OK;
    }

    ApplyStatusTextUi(L"Listening for passphrase... Speak now.");

    // Start non-blocking overlapped Named Pipe IPC listener
    _pipeClient.StartListening(this);

    return S_OK;
}

HRESULT VoiceCredential::SetDeselected()
{
    _bSelected = FALSE;
    _bAutoLogonPending = FALSE;
    _pipeClient.StopListening();
    if (!_bLockedOut)
    {
        ApplyStatusTextUi(L"Ready. Click to speak your passphrase.");
    }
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
        if (!hdcScreen)
        {
            return E_FAIL;
        }
        HDC hdcMem = CreateCompatibleDC(hdcScreen);
        HBITMAP hbmp = CreateCompatibleBitmap(hdcScreen, 64, 64);
        if (!hdcMem || !hbmp)
        {
            if (hdcMem) DeleteDC(hdcMem);
            if (hbmp) DeleteObject(hbmp);
            ReleaseDC(nullptr, hdcScreen);
            return E_OUTOFMEMORY;
        }

        HGDIOBJ hOldBmp = SelectObject(hdcMem, hbmp);

        HBRUSH hBrushBg = CreateSolidBrush(RGB(30, 41, 59));
        RECT rc = { 0, 0, 64, 64 };
        FillRect(hdcMem, &rc, hBrushBg);
        DeleteObject(hBrushBg);

        HBRUSH hBrushMic = CreateSolidBrush(RGB(59, 130, 246));
        HGDIOBJ hOldBrush = SelectObject(hdcMem, hBrushMic);
        Ellipse(hdcMem, 22, 14, 42, 38);
        SelectObject(hdcMem, hOldBrush);
        DeleteObject(hBrushMic);

        SelectObject(hdcMem, hOldBmp);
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
        ApplyStatusTextUi(psz);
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

    // Consume one-shot auto-logon flag immediately so serialization can never loop
    _bAutoLogonPending = FALSE;

    if (_bAuthenticated && !_bLockedOut)
    {
        HRESULT hr = PackageLogonData(_szDomain, _szUsername, _szPassword, pcpcs);
        SecureZeroMemory(_szPassword, sizeof(_szPassword));
        _bAuthenticated = FALSE;
        if (SUCCEEDED(hr))
        {
            *pcpgsr = CPGSR_RETURN_CREDENTIAL_FINISHED;
            return S_OK;
        }
    }

    // If user clicked Authenticate while not verified yet, kick off a fresh voice listen attempt
    if (!_bLockedOut && _bSelected && !_pipeClient.IsListening())
    {
        ApplyStatusTextUi(L"Listening for passphrase... Speak now.");
        _pipeClient.StartListening(this);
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
    UNREFERENCED_PARAMETER(ppszOptionalStatusText);

    if (pcpsiOptionalStatusIcon)
    {
        *pcpsiOptionalStatusIcon = CPSI_NONE;
    }

    _bAutoLogonPending = FALSE;

    if (ntsStatus == 0) // STATUS_SUCCESS
    {
        _dwFailureCount = 0;
        _bLockedOut = FALSE;
        ApplyStatusTextUi(L"Welcome! Unlocked.");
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
            ApplyStatusTextUi(L"Voice lockout: 3 failed attempts. Please use PIN or Password.");
        }
        else
        {
            ApplyStatusTextUi(L"Windows logon failed. Please use your backup PIN/Password.");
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

HRESULT VoiceCredential::GetUserSid(PWSTR* ppszSid)
{
    if (!ppszSid)
    {
        return E_POINTER;
    }
    *ppszSid = nullptr;

    if (_szUserSid[0] != L'\0')
    {
        return SHStrDupW(_szUserSid, ppszSid);
    }
    return HRESULT_FROM_WIN32(ERROR_NOT_FOUND);
}
