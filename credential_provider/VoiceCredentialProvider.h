// VoiceCredentialProvider.h - Declaration of ICredentialProvider and ICredentialProviderSetUserArray
#pragma once

#include "common.h"
#include "VoiceCredential.h"

class VoiceCredentialProvider : public ICredentialProvider, public ICredentialProviderSetUserArray
{
public:
    // IUnknown
    IFACEMETHODIMP QueryInterface(REFIID riid, void** ppv);
    IFACEMETHODIMP_(ULONG) AddRef();
    IFACEMETHODIMP_(ULONG) Release();

    // ICredentialProvider
    IFACEMETHODIMP SetUsageScenario(CREDENTIAL_PROVIDER_USAGE_SCENARIO cpus, DWORD dwFlags);
    IFACEMETHODIMP SetSerialization(const CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION* pcpcs);
    IFACEMETHODIMP Advise(ICredentialProviderEvents* pcpe, UINT_PTR upAdviseContext);
    IFACEMETHODIMP UnAdvise();
    IFACEMETHODIMP GetFieldDescriptorCount(DWORD* pdwCount);
    IFACEMETHODIMP GetFieldDescriptorAt(DWORD dwIndex, CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR** ppcpfd);
    IFACEMETHODIMP GetCredentialCount(DWORD* pdwCount, DWORD* pdwDefault, BOOL* pbAutoLogonWithDefault);
    IFACEMETHODIMP GetCredentialAt(DWORD dwIndex, ICredentialProviderCredential** ppcpc);

    // ICredentialProviderSetUserArray (V2 Windows 10/11 LogonUI support)
    IFACEMETHODIMP SetUserArray(ICredentialProviderUserArray* users);

    VoiceCredentialProvider();

private:
    virtual ~VoiceCredentialProvider();
    void ReleaseEnumeratedCredentials();
    void RebuildCredentials();

    static const DWORD MAX_CREDENTIAL_TILES = 16;

    LONG _cRef;
    CREDENTIAL_PROVIDER_USAGE_SCENARIO _cpus;
    DWORD _dwFlags;
    BOOL _bUsageScenarioValid;
    ICredentialProviderEvents* _pEvents;
    UINT_PTR _upAdviseContext;
    ICredentialProviderUserArray* _pUserArray;
    VoiceCredential* _rgCredentials[MAX_CREDENTIAL_TILES];
    DWORD _dwCredentialCount;
    BOOL _bSetUserArrayCalled;
};
