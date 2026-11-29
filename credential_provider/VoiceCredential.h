// VoiceCredential.h - Interface declaration for ICredentialProviderCredential2
#pragma once

#include "common.h"
#include "NamedPipeClient.h"

class VoiceCredential : public ICredentialProviderCredential2, public INamedPipeCallback
{
public:
    // IUnknown
    IFACEMETHODIMP QueryInterface(REFIID riid, void** ppv);
    IFACEMETHODIMP_(ULONG) AddRef();
    IFACEMETHODIMP_(ULONG) Release();

    // ICredentialProviderCredential
    IFACEMETHODIMP Advise(ICredentialProviderCredentialEvents* pcpce);
    IFACEMETHODIMP UnAdvise();
    IFACEMETHODIMP SetSelected(BOOL* pbAutoLogon);
    IFACEMETHODIMP SetDeselected();
    IFACEMETHODIMP GetFieldState(DWORD dwFieldID, CREDENTIAL_PROVIDER_FIELD_STATE* pcpfs, CREDENTIAL_PROVIDER_FIELD_INTERACTIVE_STATE* pcpfis);
    IFACEMETHODIMP GetStringValue(DWORD dwFieldID, PWSTR* ppsz);
    IFACEMETHODIMP GetBitmapValue(DWORD dwFieldID, HBITMAP* phbmp);
    IFACEMETHODIMP GetCheckboxValue(DWORD dwFieldID, BOOL* pbChecked, PWSTR* ppszLabel);
    IFACEMETHODIMP GetSubmitButtonValue(DWORD dwFieldID, DWORD* pdwAdjacentTo);
    IFACEMETHODIMP GetComboBoxValueCount(DWORD dwFieldID, DWORD* pcItems, DWORD* pdwSelectedItem);
    IFACEMETHODIMP GetComboBoxValueAt(DWORD dwFieldID, DWORD dwItem, PWSTR* ppszItem);
    IFACEMETHODIMP SetStringValue(DWORD dwFieldID, PCWSTR psz);
    IFACEMETHODIMP SetCheckboxValue(DWORD dwFieldID, BOOL bChecked);
    IFACEMETHODIMP SetComboBoxSelectedValue(DWORD dwFieldID, DWORD dwSelectedItem);
    IFACEMETHODIMP CommandLinkClicked(DWORD dwFieldID);
    IFACEMETHODIMP GetSerialization(CREDENTIAL_PROVIDER_GET_SERIALIZATION_RESPONSE* pcpgsr, CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION* pcpcs, PWSTR* ppszOptionalStatusText, CREDENTIAL_PROVIDER_STATUS_ICON* pcpsiOptionalStatusIcon);
    IFACEMETHODIMP ReportResult(NTSTATUS ntsStatus, NTSTATUS ntsSubstatus, PWSTR* ppszOptionalStatusText, CREDENTIAL_PROVIDER_STATUS_ICON* pcpsiOptionalStatusIcon);

    // ICredentialProviderCredential2
    IFACEMETHODIMP GetUserSid(PWSTR* ppszSid);

    // INamedPipeCallback
    virtual void OnStatusChanged(PCWSTR pszStatus) override;
    virtual void OnAuthSuccess(PCWSTR pszUsername, PCWSTR pszSecret) override;
    virtual void OnAuthFailed(PCWSTR pszReason) override;

    VoiceCredential();
    HRESULT Initialize(DWORD cpus);
    void SetStatusText(PCWSTR pszStatus);

    // Testing and injection helpers
    void SimulateAuthSuccess(PCWSTR pszUsername, PCWSTR pszPassword);
    HRESULT PackageLogonData(PCWSTR pszDomain, PCWSTR pszUsername, PCWSTR pszPassword, CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION* pcpcs);

private:
    virtual ~VoiceCredential();

    void LoadEnrolledIdentity();
    static ULONG LookupMsv10PackageId();

    LONG _cRef;
    DWORD _cpus;
    ICredentialProviderCredentialEvents* _pEvents;
    WCHAR _szStatus[256];
    WCHAR _szLabel[64];
    WCHAR _szSubmit[32];
    BOOL _bSelected;

    // Biometric authentication state & LSA credentials
    NamedPipeClient _pipeClient;
    WCHAR _szUsername[128];
    WCHAR _szDomain[128];
    WCHAR _szPassword[128];
    BOOL _bAuthenticated;
};
