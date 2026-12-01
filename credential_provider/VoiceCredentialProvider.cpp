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
    _pEvents(nullptr),
    _upAdviseContext(0),
    _pCredential(nullptr),
    _bUserArraySet(FALSE),
    _bHasUsers(TRUE)
{
}

VoiceCredentialProvider::~VoiceCredentialProvider()
{
    if (_pCredential)
    {
        _pCredential->SetProviderEvents(nullptr, 0);
        _pCredential->Release();
        _pCredential = nullptr;
    }
    if (_pEvents)
    {
        _pEvents->Release();
        _pEvents = nullptr;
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
        if (!_pCredential)
        {
            _pCredential = new VoiceCredential();
            if (!_pCredential)
            {
                return E_OUTOFMEMORY;
            }
            _pCredential->Initialize(cpus);
            if (_pEvents)
            {
                _pCredential->SetProviderEvents(_pEvents, _upAdviseContext);
            }
        }
        else
        {
            _pCredential->Initialize(cpus);
        }
        return S_OK;

    default:
        return E_NOTIMPL;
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
    if (_pCredential)
    {
        _pCredential->SetProviderEvents(_pEvents, _upAdviseContext);
    }
    return S_OK;
}

HRESULT VoiceCredentialProvider::UnAdvise()
{
    if (_pCredential)
    {
        _pCredential->SetProviderEvents(nullptr, 0);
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

    _bUserArraySet = TRUE;
    DWORD dwUserCount = 0;
    HRESULT hr = users->GetCount(&dwUserCount);
    if (FAILED(hr) || dwUserCount == 0)
    {
        _bHasUsers = FALSE;
        return S_OK;
    }

    _bHasUsers = TRUE;
    if (!_pCredential)
    {
        return S_OK;
    }

    PCWSTR pszEnrolledUser = _pCredential->GetEnrolledUsername();
    WCHAR szBestSid[128] = { 0 };
    WCHAR szBestDomain[128] = { 0 };
    WCHAR szBestUser[128] = { 0 };
    BOOL bMatchedEnrolled = FALSE;

    for (DWORD i = 0; i < dwUserCount; ++i)
    {
        ICredentialProviderUser* pUser = nullptr;
        if (FAILED(users->GetAt(i, &pUser)) || !pUser)
        {
            continue;
        }

        LPWSTR pszSid = nullptr;
        if (SUCCEEDED(pUser->GetSid(&pszSid)) && pszSid)
        {
            WCHAR szAccount[128] = { 0 };
            WCHAR szDomain[128] = { 0 };
            PSID pSid = nullptr;
            if (ConvertStringSidToSidW(pszSid, &pSid) && pSid)
            {
                DWORD cchAccount = ARRAYSIZE(szAccount);
                DWORD cchDomain = ARRAYSIZE(szDomain);
                SID_NAME_USE sidUse = SidTypeUnknown;
                LookupAccountSidW(nullptr, pSid, szAccount, &cchAccount, szDomain, &cchDomain, &sidUse);
                LocalFree(pSid);
            }

            BOOL isMatch = (pszEnrolledUser && *pszEnrolledUser && szAccount[0] != L'\0' &&
                            _wcsicmp(szAccount, pszEnrolledUser) == 0);

            if (isMatch || szBestSid[0] == L'\0')
            {
                StringCchCopyW(szBestSid, ARRAYSIZE(szBestSid), pszSid);
                StringCchCopyW(szBestDomain, ARRAYSIZE(szBestDomain), szDomain);
                StringCchCopyW(szBestUser, ARRAYSIZE(szBestUser), szAccount);
                if (isMatch)
                {
                    bMatchedEnrolled = TRUE;
                }
            }

            CoTaskMemFree(pszSid);
        }
        pUser->Release();

        if (bMatchedEnrolled)
        {
            break;
        }
    }

    if (szBestSid[0] != L'\0')
    {
        _pCredential->SetUserIdentity(szBestSid, szBestDomain, szBestUser);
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
    if (dwIndex >= VPFI_NUM_FIELDS)
    {
        return E_INVALIDARG;
    }

    *ppcpfd = const_cast<CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR*>(&s_rgFieldDescriptors[dwIndex]);
    return S_OK;
}

HRESULT VoiceCredentialProvider::GetCredentialCount(DWORD* pdwCount, DWORD* pdwDefault, BOOL* pbAutoLogonWithDefault)
{
    if (!pdwCount || !pdwDefault || !pbAutoLogonWithDefault)
    {
        return E_POINTER;
    }

    if (_pCredential && (_cpus == CPUS_LOGON || _cpus == CPUS_UNLOCK_WORKSTATION) &&
        (!_bUserArraySet || _bHasUsers))
    {
        *pdwCount = 1;
        if (_pCredential->IsAutoLogonPending())
        {
            *pdwDefault = 0;
            *pbAutoLogonWithDefault = TRUE;
        }
        else
        {
            // Keep Windows PIN/Password as the safe default tile; never lock screen into Voice tile on boot
            *pdwDefault = CREDENTIAL_PROVIDER_NO_DEFAULT;
            *pbAutoLogonWithDefault = FALSE;
        }
    }
    else
    {
        *pdwCount = 0;
        *pdwDefault = CREDENTIAL_PROVIDER_NO_DEFAULT;
        *pbAutoLogonWithDefault = FALSE;
    }

    return S_OK;
}

HRESULT VoiceCredentialProvider::GetCredentialAt(DWORD dwIndex, ICredentialProviderCredential** ppcpc)
{
    if (!ppcpc)
    {
        return E_POINTER;
    }

    if (dwIndex == 0 && _pCredential)
    {
        *ppcpc = _pCredential;
        (*ppcpc)->AddRef();
        return S_OK;
    }

    *ppcpc = nullptr;
    return E_INVALIDARG;
}
