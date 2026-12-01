// VoiceCredential.h - Interface declaration for ICredentialProviderCredential2
#pragma once

#include "common.h"
#include "NamedPipeClient.h"

// Issue 14: Biometric sensitivity profiles
enum SensitivityProfile
{
    PROFILE_RELAXED = 0,   // Match Threshold: 0.70 (tolerant to ambient noise/acoustics)
    PROFILE_BALANCED = 1,  // Match Threshold: 0.78 (balanced security and usability - default)
    PROFILE_STRICT = 2     // Match Threshold: 0.85 (high security, strictly rejects variations)
};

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
    void SetUserSid(PCWSTR pszSid);

    // Issue 14: Multi-Factor Authentication Fallback and Lockout Policy
    static const DWORD MAX_FAILED_ATTEMPTS = 3;
    BOOL IsLockedOut() const { return _bLockedOut; }
    DWORD GetFailureCount() const { return _dwFailureCount; }
    void ResetLockout();
    void SetSensitivityProfile(SensitivityProfile profile);
    SensitivityProfile GetSensitivityProfile() const { return _sensitivityProfile; }
    float GetSensitivityThreshold() const { return _fSensitivityThreshold; }

    // Testing and injection helpers
    void SimulateAuthSuccess(PCWSTR pszUsername, PCWSTR pszPassword);
    void SimulateAuthFailure(PCWSTR pszReason);
    HRESULT PackageLogonData(PCWSTR pszDomain, PCWSTR pszUsername, PCWSTR pszPassword, CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION* pcpcs);

private:
    virtual ~VoiceCredential();

    void LoadEnrolledIdentity();
    static ULONG LookupMsv10PackageId();

    LONG _cRef;
    DWORD _cpus;
    CRITICAL_SECTION _csEvents;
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
    WCHAR _szUserSid[128];
    BOOL _bAuthenticated;

    // Issue 14: Lockout Policy and Sensitivity Threshold State
    DWORD _dwFailureCount;
    BOOL _bLockedOut;
    SensitivityProfile _sensitivityProfile;
    float _fSensitivityThreshold;
};
