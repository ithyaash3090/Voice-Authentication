// VoiceCredentialProvider.cpp - Implementation of ICredentialProvider interface
#include "VoiceCredentialProvider.h"

static CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR s_rgFieldDescriptors[] =
{
    { VPFI_TILEIMAGE, CPFT_TILE_IMAGE, const_cast<PWSTR>(L"Microphone") },
    { VPFI_LABEL,     CPFT_LARGE_TEXT, const_cast<PWSTR>(L"Voice Authentication") },
    { VPFI_STATUS,    CPFT_SMALL_TEXT, const_cast<PWSTR>(L"Status") },
    { VPFI_SUBMIT,    CPFT_SUBMIT_BUTTON, const_cast<PWSTR>(L"Authenticate") },
};

VoiceCredentialProvider::VoiceCredentialProvider() :
    _cRef(1),
    _cpus(CPUS_LOGON),
    _dwFlags(0),
    _pEvents(nullptr),
    _upAdviseContext(0),
    _pCredential(nullptr)
{
}

VoiceCredentialProvider::~VoiceCredentialProvider()
{
    if (_pCredential)
    {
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

    // Support Windows Unlock and Logon scenarios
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
    return S_OK;
}

HRESULT VoiceCredentialProvider::UnAdvise()
{
    if (_pEvents)
    {
        _pEvents->Release();
        _pEvents = nullptr;
    }
    _upAdviseContext = 0;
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

    if (_pCredential && (_cpus == CPUS_LOGON || _cpus == CPUS_UNLOCK_WORKSTATION))
    {
        *pdwCount = 1;
        *pdwDefault = 0;
        *pbAutoLogonWithDefault = FALSE;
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
