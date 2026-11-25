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

// Field indices displayed on the logon tile
enum VOICE_PROVIDER_FIELD_ID
{
    VPFI_TILEIMAGE = 0,
    VPFI_LABEL     = 1,
    VPFI_STATUS    = 2,
    VPFI_SUBMIT    = 3,
    VPFI_NUM_FIELDS = 4
};
