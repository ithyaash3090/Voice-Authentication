// VoiceCredentialProvider.cpp - Implementation of ICredentialProvider and ICredentialProviderSetUserArray
#include "VoiceCredentialProvider.h"
#include <sddl.h>

static CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR s_rgFieldDescriptors[] =
{
    { VPFI_TILEIMAGE, CPFT_TILE_IMAGE,    const_cast<PWSTR>(L"Voice Authentication"), CPFG_VOICE_PROVIDER_LOGO },
    { VPFI_LABEL,     CPFT_LARGE_TEXT,    const_cast<PWSTR>(L"Voice Authentication"), { 0 } },
    { VPFI_STATUS,    CPFT_SMALL_TEXT,    const_cast<PWSTR>(L"Status"),               { 0 } },
    { VPFI_SUBMIT,    CPFT_SUBMIT_BUTTON, const_cast<PWSTR>(L"Authenticate"),         { 0 } },
    { VPFI_TOOLTIP,   CPFT_SMALL_TEXT,    const_cast<PWSTR>(L"Voice Authentication"), CPFG_VOICE_PROVIDER_LABEL },
};

VoiceCredentialProvider::VoiceCredentialProvider() :
    _cRef(1),
    _cpus(CPUS_LOGON),
    _dwFlags(0),
    _bUsageScenarioValid(FALSE),
    _pEvents(nullptr),
    _upAdviseContext(0),
    _pUserArray(nullptr),
    _dwCredentialCount(0),
    _bSetUserArrayCalled(FALSE)
{
    ZeroMemory(_rgCredentials, sizeof(_rgCredentials));
}

VoiceCredentialProvider::~VoiceCredentialProvider()
{
    ReleaseEnumeratedCredentials();
    if (_pUserArray)
    {
        _pUserArray->Release();
        _pUserArray = nullptr;
    }
    if (_pEvents)
    {
        _pEvents->Release();
        _pEvents = nullptr;
    }
}

void VoiceCredentialProvider::ReleaseEnumeratedCredentials()
{
    for (DWORD i = 0; i < _dwCredentialCount; ++i)
    {
        if (_rgCredentials[i])
        {
            _rgCredentials[i]->SetProviderEvents(nullptr, 0);
            _rgCredentials[i]->Release();
            _rgCredentials[i] = nullptr;
        }
    }
    _dwCredentialCount = 0;
}

void VoiceCredentialProvider::RebuildCredentials()
{
    ReleaseEnumeratedCredentials();

    if (!_bUsageScenarioValid)
    {
        return;
    }

    if (_bSetUserArrayCalled)
    {
        if (!_pUserArray)
        {
            return;
        }

        DWORD dwUserCount = 0;
        if (FAILED(_pUserArray->GetCount(&dwUserCount)) || dwUserCount == 0)
        {
            return;
        }

        // Create one VoiceCredential bound to each enumerated user SID so Windows 11 keeps
        // Face, PIN, Password, and Voice Authentication coexisting per user under Sign-in options.
        for (DWORD i = 0; i < dwUserCount && _dwCredentialCount < MAX_CREDENTIAL_TILES; ++i)
        {
            ICredentialProviderUser* pUser = nullptr;
            if (FAILED(_pUserArray->GetAt(i, &pUser)) || !pUser)
            {
                continue;
            }

            LPWSTR pszSid = nullptr;
            if (SUCCEEDED(pUser->GetSid(&pszSid)) && pszSid && *pszSid)
            {
                WCHAR szAccount[128] = { 0 };
                WCHAR szDomain[128] = { 0 };
                BOOL bResolvedSam = FALSE;

                // Resolve the Windows SAM account & domain via SID first so MSV1_0 works on
                // both Local Accounts and Microsoft Accounts (matching LogonUserW / %USERNAME%).
                PSID pSid = nullptr;
                if (ConvertStringSidToSidW(pszSid, &pSid) && pSid)
                {
                    DWORD cchAccount = ARRAYSIZE(szAccount);
                    DWORD cchDomain = ARRAYSIZE(szDomain);
                    SID_NAME_USE sidUse = SidTypeUnknown;
                    if (LookupAccountSidW(nullptr, pSid, szAccount, &cchAccount, szDomain, &cchDomain, &sidUse) &&
                        szAccount[0] != L'\0')
                    {
                        bResolvedSam = TRUE;
                    }
                    LocalFree(pSid);
                }

                if (!bResolvedSam)
                {
                    LPWSTR pszQualified = nullptr;
                    if (SUCCEEDED(pUser->GetStringValue(VP_PKEY_Identity_QualifiedUserName, &pszQualified)) &&
                        pszQualified && *pszQualified)
                    {
                        const WCHAR* pSlash = wcschr(pszQualified, L'\\');
                        if (pSlash && pSlash > pszQualified && *(pSlash + 1))
                        {
                            size_t cchDom = static_cast<size_t>(pSlash - pszQualified);
                            if (cchDom >= ARRAYSIZE(szDomain)) cchDom = ARRAYSIZE(szDomain) - 1;
                            wcsncpy_s(szDomain, ARRAYSIZE(szDomain), pszQualified, cchDom);
                            StringCchCopyW(szAccount, ARRAYSIZE(szAccount), pSlash + 1);
                        }
                        CoTaskMemFree(pszQualified);
                    }
                }

                VoiceCredential* pCred = new VoiceCredential();
                if (pCred)
                {
                    pCred->Initialize(_cpus);
                    pCred->SetUserIdentity(pszSid, szDomain, szAccount);
                    if (_pEvents)
                    {
                        pCred->SetProviderEvents(_pEvents, _upAdviseContext);
                    }
                    _rgCredentials[_dwCredentialCount++] = pCred;
                }
                CoTaskMemFree(pszSid);
            }
            pUser->Release();
        }
        return;
    }

    // Legacy / standalone harness path (when SetUserArray is not invoked)
    VoiceCredential* pCred = new VoiceCredential();
    if (pCred)
    {
        pCred->Initialize(_cpus);
        if (_pEvents)
        {
            pCred->SetProviderEvents(_pEvents, _upAdviseContext);
        }
        _rgCredentials[_dwCredentialCount++] = pCred;
    }
}

// IUnknown
HRESULT VoiceCredentialProvider::QueryInterface(REFIID riid, void** ppv)
{
    if (!ppv)
    {
        return E_POINTER;
    }
    if (riid == IID_IUnknown || riid == IID_ICredentialProvider)
    {
        *ppv = static_cast<ICredentialProvider*>(this);
        AddRef();
        return S_OK;
    }
    if (riid == IID_ICredentialProviderSetUserArray)
    {
        *ppv = static_cast<ICredentialProviderSetUserArray*>(this);
        AddRef();
        return S_OK;
    }
    *ppv = nullptr;
    return E_NOINTERFACE;
}

ULONG VoiceCredentialProvider::AddRef()
{
    return InterlockedIncrement(&_cRef);
}

ULONG VoiceCredentialProvider::Release()
{
    LONG cRef = InterlockedDecrement(&_cRef);
    if (!cRef)
    {
        delete this;
    }
    return cRef;
}

// ICredentialProvider
HRESULT VoiceCredentialProvider::SetUsageScenario(CREDENTIAL_PROVIDER_USAGE_SCENARIO cpus, DWORD dwFlags)
{
    _cpus = cpus;
    _dwFlags = dwFlags;

    switch (cpus)
    {
    case CPUS_LOGON:
    case CPUS_UNLOCK_WORKSTATION:
        _bUsageScenarioValid = TRUE;
        RebuildCredentials();
        return S_OK;

    case CPUS_CHANGE_PASSWORD:
    case CPUS_CREDUI:
        _bUsageScenarioValid = FALSE;
        ReleaseEnumeratedCredentials();
        return E_NOTIMPL;

    default:
        _bUsageScenarioValid = FALSE;
        ReleaseEnumeratedCredentials();
        return E_INVALIDARG;
    }
}

HRESULT VoiceCredentialProvider::SetSerialization(const CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION* pcpcs)
{
    UNREFERENCED_PARAMETER(pcpcs);
    return E_NOTIMPL;
}

HRESULT VoiceCredentialProvider::Advise(ICredentialProviderEvents* pcpe, UINT_PTR upAdviseContext)
{
    if (_pEvents)
    {
        _pEvents->Release();
    }
    _pEvents = pcpe;
    _upAdviseContext = upAdviseContext;
    if (_pEvents)
    {
        _pEvents->AddRef();
    }
    for (DWORD i = 0; i < _dwCredentialCount; ++i)
    {
        if (_rgCredentials[i])
        {
            _rgCredentials[i]->SetProviderEvents(_pEvents, _upAdviseContext);
        }
    }
    return S_OK;
}

HRESULT VoiceCredentialProvider::UnAdvise()
{
    for (DWORD i = 0; i < _dwCredentialCount; ++i)
    {
        if (_rgCredentials[i])
        {
            _rgCredentials[i]->SetProviderEvents(nullptr, 0);
        }
    }
    if (_pEvents)
    {
        _pEvents->Release();
        _pEvents = nullptr;
    }
    _upAdviseContext = 0;
    return S_OK;
}

HRESULT VoiceCredentialProvider::SetUserArray(ICredentialProviderUserArray* users)
{
    if (!users)
    {
        return E_INVALIDARG;
    }

    _bSetUserArrayCalled = TRUE;
    if (_pUserArray)
    {
        _pUserArray->Release();
        _pUserArray = nullptr;
    }
    _pUserArray = users;
    _pUserArray->AddRef();

    if (_bUsageScenarioValid)
    {
        RebuildCredentials();
    }

    return S_OK;
}

HRESULT VoiceCredentialProvider::GetFieldDescriptorCount(DWORD* pdwCount)
{
    if (!pdwCount)
    {
        return E_POINTER;
    }
    *pdwCount = VPFI_NUM_FIELDS;
    return S_OK;
}

HRESULT VoiceCredentialProvider::GetFieldDescriptorAt(DWORD dwIndex, CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR** ppcpfd)
{
    if (!ppcpfd)
    {
        return E_POINTER;
    }
    *ppcpfd = nullptr;

    if (dwIndex >= VPFI_NUM_FIELDS)
    {
        return E_INVALIDARG;
    }

    // Windows LogonUI frees *ppcpfd and (*ppcpfd)->pszLabel via CoTaskMemFree
    CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR* pCopy =
        static_cast<CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR*>(CoTaskMemAlloc(sizeof(CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR)));
    if (!pCopy)
    {
        return E_OUTOFMEMORY;
    }

    *pCopy = s_rgFieldDescriptors[dwIndex];
    pCopy->pszLabel = nullptr;

    if (s_rgFieldDescriptors[dwIndex].pszLabel)
    {
        HRESULT hr = SHStrDupW(s_rgFieldDescriptors[dwIndex].pszLabel, &pCopy->pszLabel);
        if (FAILED(hr))
        {
            CoTaskMemFree(pCopy);
            return hr;
        }
    }

    *ppcpfd = pCopy;
    return S_OK;
}

HRESULT VoiceCredentialProvider::GetCredentialCount(DWORD* pdwCount, DWORD* pdwDefault, BOOL* pbAutoLogonWithDefault)
{
    if (!pdwCount || !pdwDefault || !pbAutoLogonWithDefault)
    {
        return E_POINTER;
    }

    if (!_bUsageScenarioValid || _dwCredentialCount == 0)
    {
        *pdwCount = 0;
        *pdwDefault = CREDENTIAL_PROVIDER_NO_DEFAULT;
        *pbAutoLogonWithDefault = FALSE;
        return S_OK;
    }

    *pdwCount = _dwCredentialCount;
    *pdwDefault = CREDENTIAL_PROVIDER_NO_DEFAULT;
    *pbAutoLogonWithDefault = FALSE;

    // Only auto-select / auto-logon one-shot if a tile just completed live voice verification
    for (DWORD i = 0; i < _dwCredentialCount; ++i)
    {
        if (_rgCredentials[i] && _rgCredentials[i]->IsAutoLogonPending())
        {
            *pdwDefault = i;
            *pbAutoLogonWithDefault = TRUE;
            break;
        }
    }

    return S_OK;
}

HRESULT VoiceCredentialProvider::GetCredentialAt(DWORD dwIndex, ICredentialProviderCredential** ppcpc)
{
    if (!ppcpc)
    {
        return E_POINTER;
    }

    if (dwIndex < _dwCredentialCount && _rgCredentials[dwIndex])
    {
        *ppcpc = _rgCredentials[dwIndex];
        (*ppcpc)->AddRef();
        return S_OK;
    }

    *ppcpc = nullptr;
    return E_INVALIDARG;
}
