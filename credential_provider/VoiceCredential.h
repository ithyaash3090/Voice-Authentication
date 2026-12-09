// VoiceCredential.h - Interface declaration for ICredentialProviderCredential2 and LSA Logon Submission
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

class VoiceCredential : public ICredentialProviderCredential3, public INamedPipeCallback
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

    // ICredentialProviderCredential3 (Windows 10/11 RGBA PNG tile icon with native transparency)
    IFACEMETHODIMP GetBitmapBufferValue(DWORD dwFieldID, DWORD* pImageBufferSize, BYTE** ppImageBuffer);

    // INamedPipeCallback (invoked from background IPC thread; marshaled safely to STA UI thread)
    virtual void OnStatusChanged(PCWSTR pszStatus) override;
    virtual void OnAuthSuccess(PCWSTR pszUsername, PCWSTR pszSecret) override;
    virtual void OnAuthFailed(PCWSTR pszReason) override;

    VoiceCredential();
    HRESULT Initialize(DWORD cpus);
    void SetProviderEvents(ICredentialProviderEvents* pProviderEvents, UINT_PTR upAdviseContext);
    void SetUserIdentity(PCWSTR pszSid, PCWSTR pszDomain, PCWSTR pszUsername);
    PCWSTR GetEnrolledUsername() const { return _szUsername; }
    BOOL IsAutoLogonPending() const { return _bAutoLogonPending; }
    void SetStatusText(PCWSTR pszStatus);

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

    enum PendingEventType
    {
        EVENT_NONE = 0,
        EVENT_STATUS = 1,
        EVENT_AUTH_SUCCESS = 2,
        EVENT_AUTH_FAILED = 3
    };

    void LoadEnrolledIdentity();
    static ULONG LookupMsv10PackageId(PCWSTR pszDomain = nullptr);
    void EnsureNotifyWindow();
    void DestroyNotifyWindow();
    void ProcessPendingUiEvent();
    void ApplyStatusTextUi(PCWSTR pszStatus);
    void ApplyAuthSuccessUi(PCWSTR pszUsername, PCWSTR pszSecret);
    void ApplyAuthFailedUi(PCWSTR pszReason);
    static LRESULT CALLBACK NotifyWndProc(HWND hwnd, UINT uMsg, WPARAM wParam, LPARAM lParam);

    LONG _cRef;
    DWORD _cpus;
    ICredentialProviderCredentialEvents* _pEvents;
    ICredentialProviderEvents* _pProviderEvents;
    UINT_PTR _upAdviseContext;
    WCHAR _szStatus[256];
    WCHAR _szLabel[64];
    WCHAR _szSubmit[32];
    BOOL _bSelected;

    // STA message-only window and thread-safe IPC event staging
    HWND _hwndNotify;
    CRITICAL_SECTION _csState;
    PendingEventType _pendingType;
    WCHAR _szPendingStatus[256];
    WCHAR _szPendingUser[128];
    WCHAR _szPendingSecret[128];
    WCHAR _szPendingReason[128];

    // Biometric authentication state & LSA credentials
    NamedPipeClient _pipeClient;
    WCHAR _szUsername[128];
    WCHAR _szDomain[128];
    WCHAR _szPassword[128];
    WCHAR _szUserSid[128];
    WCHAR _szPassphrase[128];
    BOOL _bAuthenticated;
    BOOL _bAutoLogonPending;

    // Issue 14: Lockout Policy and Sensitivity Threshold State
    DWORD _dwFailureCount;
    BOOL _bLockedOut;
    SensitivityProfile _sensitivityProfile;
    float _fSensitivityThreshold;
};
