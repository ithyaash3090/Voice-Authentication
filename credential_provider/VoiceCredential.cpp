// VoiceCredential.cpp - Implementation of ICredentialProviderCredential2
#include "VoiceCredential.h"

VoiceCredential::VoiceCredential() :
    _cRef(1),
    _cpus(CPUS_LOGON),
    _pEvents(nullptr),
    _bSelected(FALSE)
{
    StringCchCopyW(_szLabel, ARRAYSIZE(_szLabel), L"Voice Authentication");
    StringCchCopyW(_szStatus, ARRAYSIZE(_szStatus), L"Ready. Click to speak your passphrase.");
    StringCchCopyW(_szSubmit, ARRAYSIZE(_szSubmit), L"Authenticate");
}

VoiceCredential::~VoiceCredential()
{
    if (_pEvents)
    {
        _pEvents->Release();
        _pEvents = nullptr;
    }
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
        if (_pEvents)
        {
            _pEvents->SetFieldString(this, VPFI_STATUS, _szStatus);
        }
    }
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
    }
    return S_OK;
}

HRESULT VoiceCredential::UnAdvise()
{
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
        *pbAutoLogon = FALSE;
    }
    SetStatusText(L"Listening for passphrase...");
    return S_OK;
}

HRESULT VoiceCredential::SetDeselected()
{
    _bSelected = FALSE;
    SetStatusText(L"Ready. Click to speak your passphrase.");
    return S_OK;
}

HRESULT VoiceCredential::GetFieldState(DWORD dwFieldID, CREDENTIAL_PROVIDER_FIELD_STATE* pcpfs, CREDENTIAL_PROVIDER_FIELD_INTERACTIVE_STATE* pcpfis)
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
        return S_OK;

    case VPFI_LABEL:
        *pcpfs = CPFS_DISPLAY_IN_BOTH;
        *pcpfis = CPFIS_NONE;
        return S_OK;

    case VPFI_STATUS:
        *pcpfs = CPFS_DISPLAY_IN_SELECTED_TILE;
        *pcpfis = CPFIS_NONE;
        return S_OK;

    case VPFI_SUBMIT:
        *pcpfs = CPFS_DISPLAY_IN_SELECTED_TILE;
        *pcpfis = CPFIS_FOCUSED;
        return S_OK;

    default:
        *pcpfs = CPFS_HIDDEN;
        *pcpfis = CPFIS_NONE;
        return E_INVALIDARG;
    }
}

HRESULT VoiceCredential::GetStringValue(DWORD dwFieldID, PWSTR* ppsz)
{
    if (!ppsz)
    {
        return E_POINTER;
    }

    *ppsz = nullptr;
    PCWSTR pszSource = nullptr;

    switch (dwFieldID)
    {
    case VPFI_LABEL:
        pszSource = _szLabel;
        break;

    case VPFI_STATUS:
        pszSource = _szStatus;
        break;

    case VPFI_SUBMIT:
        pszSource = _szSubmit;
        break;

    default:
        return E_INVALIDARG;
    }

    return SHStrDupW(pszSource, ppsz);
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
        // Generate a 64x64 standard 32-bit ARGB biometric tile icon
        HDC hdcScreen = GetDC(nullptr);
        HDC hdcMem = CreateCompatibleDC(hdcScreen);
        HBITMAP hbmp = CreateCompatibleBitmap(hdcScreen, 64, 64);
        HGDIOBJ hOld = SelectObject(hdcMem, hbmp);

        HBRUSH hBrushBg = CreateSolidBrush(RGB(30, 41, 59)); // Slate dark background
        RECT rc = { 0, 0, 64, 64 };
        FillRect(hdcMem, &rc, hBrushBg);
        DeleteObject(hBrushBg);

        // Draw microphone ellipse icon
        HBRUSH hBrushMic = CreateSolidBrush(RGB(59, 130, 246)); // Vibrant blue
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

    *pcpgsr = CPGSR_NO_CREDENTIAL_FINISHED;
    pcpcs->ulAuthenticationPackage = 0;
    pcpcs->cbSerialization = 0;
    pcpcs->rgbSerialization = nullptr;

    if (ppszOptionalStatusText)
    {
        *ppszOptionalStatusText = nullptr;
    }
    if (pcpsiOptionalStatusIcon)
    {
        *pcpsiOptionalStatusIcon = CPSI_NONE;
    }

    return S_OK;
}

HRESULT VoiceCredential::ReportResult(
    NTSTATUS ntsStatus,
    NTSTATUS ntsSubstatus,
    PWSTR* ppszOptionalStatusText,
    CREDENTIAL_PROVIDER_STATUS_ICON* pcpsiOptionalStatusIcon)
{
    UNREFERENCED_PARAMETER(ntsStatus);
    UNREFERENCED_PARAMETER(ntsSubstatus);
    UNREFERENCED_PARAMETER(ppszOptionalStatusText);
    UNREFERENCED_PARAMETER(pcpsiOptionalStatusIcon);
    return S_OK;
}

HRESULT VoiceCredential::GetUserSid(PWSTR* ppszSid)
{
    if (!ppszSid)
    {
        return E_POINTER;
    }
    *ppszSid = nullptr;
    return E_NOTIMPL;
}
