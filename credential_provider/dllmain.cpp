// dllmain.cpp - COM ClassFactory and DLL entry points for VoiceCredentialProvider
#include "VoiceCredentialProvider.h"
#include <olectl.h>

static LONG g_cDllRef = 0;
static HINSTANCE g_hInst = nullptr;

class CClassFactory : public IClassFactory
{
public:
    // IUnknown
    IFACEMETHODIMP QueryInterface(REFIID riid, void** ppv)
    {
        if (!ppv)
        {
            return E_POINTER;
        }
        if (riid == IID_IUnknown || riid == IID_IClassFactory)
        {
            *ppv = static_cast<IClassFactory*>(this);
            AddRef();
            return S_OK;
        }
        *ppv = nullptr;
        return E_NOINTERFACE;
    }

    IFACEMETHODIMP_(ULONG) AddRef()
    {
        return InterlockedIncrement(&_cRef);
    }

    IFACEMETHODIMP_(ULONG) Release()
    {
        LONG cRef = InterlockedDecrement(&_cRef);
        if (!cRef)
        {
            delete this;
        }
        return cRef;
    }

    // IClassFactory
    IFACEMETHODIMP CreateInstance(IUnknown* pUnkOuter, REFIID riid, void** ppv)
    {
        if (pUnkOuter)
        {
            return CLASS_E_NOAGGREGATION;
        }

        VoiceCredentialProvider* pProvider = new VoiceCredentialProvider();
        if (!pProvider)
        {
            return E_OUTOFMEMORY;
        }

        HRESULT hr = pProvider->QueryInterface(riid, ppv);
        pProvider->Release();
        return hr;
    }

    IFACEMETHODIMP LockServer(BOOL fLock)
    {
        if (fLock)
        {
            InterlockedIncrement(&g_cDllRef);
        }
        else
        {
            InterlockedDecrement(&g_cDllRef);
        }
        return S_OK;
    }

    CClassFactory() : _cRef(1)
    {
        InterlockedIncrement(&g_cDllRef);
    }

private:
    virtual ~CClassFactory()
    {
        InterlockedDecrement(&g_cDllRef);
    }

    LONG _cRef;
};

BOOL WINAPI DllMain(HINSTANCE hInstance, DWORD dwReason, LPVOID lpReserved)
{
    UNREFERENCED_PARAMETER(lpReserved);
    if (dwReason == DLL_PROCESS_ATTACH)
    {
        g_hInst = hInstance;
        DisableThreadLibraryCalls(hInstance);
    }
    return TRUE;
}

STDAPI DllCanUnloadNow()
{
    return (g_cDllRef == 0) ? S_OK : S_FALSE;
}

STDAPI DllGetClassObject(REFCLSID rclsid, REFIID riid, void** ppv)
{
    if (!ppv)
    {
        return E_POINTER;
    }
    *ppv = nullptr;

    if (IsEqualCLSID(rclsid, CLSID_VoiceCredentialProvider))
    {
        CClassFactory* pFactory = new CClassFactory();
        if (!pFactory)
        {
            return E_OUTOFMEMORY;
        }
        HRESULT hr = pFactory->QueryInterface(riid, ppv);
        pFactory->Release();
        return hr;
    }

    return CLASS_E_CLASSNOTAVAILABLE;
}

static const WCHAR c_szCLSID[] = L"{B8A4620A-82E5-4C3D-88F4-44F4E25518D0}";
static const WCHAR c_szProviderName[] = L"Voice Authentication Credential Provider";

STDAPI DllRegisterServer()
{
    HKEY hKey;
    WCHAR szPath[MAX_PATH];
    GetModuleFileNameW(g_hInst, szPath, ARRAYSIZE(szPath));

    // Register CLSID
    WCHAR szSubKey[256];
    StringCchPrintfW(szSubKey, ARRAYSIZE(szSubKey), L"CLSID\\%s", c_szCLSID);

    if (RegCreateKeyExW(HKEY_CLASSES_ROOT, szSubKey, 0, nullptr, REG_OPTION_NON_VOLATILE, KEY_WRITE, nullptr, &hKey, nullptr) == ERROR_SUCCESS)
    {
        RegSetValueExW(hKey, nullptr, 0, REG_SZ, reinterpret_cast<const BYTE*>(c_szProviderName), (DWORD)((wcslen(c_szProviderName) + 1) * sizeof(WCHAR)));
        RegCloseKey(hKey);
    }

    StringCchPrintfW(szSubKey, ARRAYSIZE(szSubKey), L"CLSID\\%s\\InprocServer32", c_szCLSID);
    if (RegCreateKeyExW(HKEY_CLASSES_ROOT, szSubKey, 0, nullptr, REG_OPTION_NON_VOLATILE, KEY_WRITE, nullptr, &hKey, nullptr) == ERROR_SUCCESS)
    {
        RegSetValueExW(hKey, nullptr, 0, REG_SZ, reinterpret_cast<const BYTE*>(szPath), (DWORD)((wcslen(szPath) + 1) * sizeof(WCHAR)));
        static const WCHAR szModel[] = L"Apartment";
        RegSetValueExW(hKey, L"ThreadingModel", 0, REG_SZ, reinterpret_cast<const BYTE*>(szModel), (DWORD)((wcslen(szModel) + 1) * sizeof(WCHAR)));
        RegCloseKey(hKey);
    }

    // Register with Windows Credential Providers registry
    StringCchPrintfW(szSubKey, ARRAYSIZE(szSubKey), L"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Authentication\\Credential Providers\\%s", c_szCLSID);
    if (RegCreateKeyExW(HKEY_LOCAL_MACHINE, szSubKey, 0, nullptr, REG_OPTION_NON_VOLATILE, KEY_WRITE, nullptr, &hKey, nullptr) == ERROR_SUCCESS)
    {
        RegSetValueExW(hKey, nullptr, 0, REG_SZ, reinterpret_cast<const BYTE*>(c_szProviderName), (DWORD)((wcslen(c_szProviderName) + 1) * sizeof(WCHAR)));
        RegCloseKey(hKey);
    }

    return S_OK;
}

STDAPI DllUnregisterServer()
{
    WCHAR szSubKey[256];
    StringCchPrintfW(szSubKey, ARRAYSIZE(szSubKey), L"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Authentication\\Credential Providers\\%s", c_szCLSID);
    RegDeleteKeyW(HKEY_LOCAL_MACHINE, szSubKey);

    StringCchPrintfW(szSubKey, ARRAYSIZE(szSubKey), L"CLSID\\%s\\InprocServer32", c_szCLSID);
    RegDeleteKeyW(HKEY_CLASSES_ROOT, szSubKey);

    StringCchPrintfW(szSubKey, ARRAYSIZE(szSubKey), L"CLSID\\%s", c_szCLSID);
    RegDeleteKeyW(HKEY_CLASSES_ROOT, szSubKey);

    return S_OK;
}
