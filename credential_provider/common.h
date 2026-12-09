// Common definitions and GUIDs for Voice Authentication Credential Provider
#pragma once

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif

#include <windows.h>
#include <unknwn.h>
#include <credentialprovider.h>
#include <ntsecapi.h>
#include <shlwapi.h>
#include <strsafe.h>

// CLSID for VoiceCredentialProvider: {B8A4620A-82E5-4C3D-88F4-44F4E25518D0}
// Defined in Windows Registry under HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\Credential Providers
static const GUID CLSID_VoiceCredentialProvider =
{ 0xb8a4620a, 0x82e5, 0x4c3d, { 0x88, 0xf4, 0x44, 0xf4, 0xe2, 0x55, 0x18, 0xd0 } };

// Windows 8/10/11 Credential Provider field type GUIDs for Sign-in options icon & tooltip
// CPFG_CREDENTIAL_PROVIDER_LOGO: {2d837775-f6cd-464e-a745-482fd0b3f493}
static const GUID CPFG_VOICE_PROVIDER_LOGO =
{ 0x2d837775, 0xf6cd, 0x464e, { 0xa7, 0x45, 0x48, 0x2f, 0xd0, 0xb3, 0xf4, 0x93 } };

// CPFG_CREDENTIAL_PROVIDER_LABEL: {286bbff3-bad4-438f-b007-79b7267c3d48}
static const GUID CPFG_VOICE_PROVIDER_LABEL =
{ 0x286bbff3, 0xbad4, 0x438f, { 0xb0, 0x07, 0x79, 0xb7, 0x26, 0x7c, 0x3d, 0x48 } };

// PKEY_Identity_QualifiedUserName: {DA520E51-F4E9-4739-AC82-02E0A95C9030}, pid 100
static const PROPERTYKEY VP_PKEY_Identity_QualifiedUserName =
{ { 0xda520e51, 0xf4e9, 0x4739, { 0xac, 0x82, 0x02, 0xe0, 0xa9, 0x5c, 0x90, 0x30 } }, 100 };

// IID_ICredentialProviderCredential3: {64A5010E-4363-41F8-9738-19045C20DABC}
static const GUID IID_VoiceCredential3 =
{ 0x64a5010e, 0x4363, 0x41f8, { 0x97, 0x38, 0x19, 0x04, 0x5c, 0x20, 0xda, 0xbc } };

#ifndef __ICredentialProviderCredential3_INTERFACE_DEFINED__
#define __ICredentialProviderCredential3_INTERFACE_DEFINED__
struct ICredentialProviderCredential3 : public ICredentialProviderCredential2
{
public:
    virtual HRESULT STDMETHODCALLTYPE GetBitmapBufferValue(
        DWORD dwFieldID,
        DWORD* pImageBufferSize,
        BYTE** ppImageBuffer) = 0;
};
#endif

// Field indices displayed on the logon tile and Sign-in options list
enum VOICE_PROVIDER_FIELD_ID
{
    VPFI_TILEIMAGE  = 0,
    VPFI_LABEL      = 1,
    VPFI_STATUS     = 2,
    VPFI_SUBMIT     = 3,
    VPFI_TOOLTIP    = 4,
    VPFI_NUM_FIELDS = 5
};
