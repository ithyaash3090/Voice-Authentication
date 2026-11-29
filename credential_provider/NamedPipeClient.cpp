// NamedPipeClient.cpp - Win32 Named Pipe client implementation for VoiceAuthService IPC
#include "NamedPipeClient.h"
#include <cstdio>
#include <cstring>

const WCHAR NamedPipeClient::PipeName[] = L"\\\\.\\pipe\\VoiceAuthPipe";

NamedPipeClient::NamedPipeClient() :
    _hPipe(INVALID_HANDLE_VALUE),
    _hThread(nullptr),
    _hStopEvent(nullptr),
    _pCallback(nullptr),
    _bListening(FALSE)
{
    InitializeCriticalSection(&_cs);
    _hStopEvent = CreateEventW(nullptr, TRUE, FALSE, nullptr);
}

NamedPipeClient::~NamedPipeClient()
{
    StopListening();
    Disconnect();

    if (_hStopEvent)
    {
        CloseHandle(_hStopEvent);
        _hStopEvent = nullptr;
    }
    DeleteCriticalSection(&_cs);
}

BOOL NamedPipeClient::Connect(DWORD dwTimeoutMs)
{
    EnterCriticalSection(&_cs);

    if (_hPipe != INVALID_HANDLE_VALUE && _hPipe != nullptr)
    {
        LeaveCriticalSection(&_cs);
        return TRUE;
    }

    // Wait for pipe availability if busy
    if (!WaitNamedPipeW(PipeName, dwTimeoutMs))
    {
        // Try direct open once before failing
    }

    _hPipe = CreateFileW(
        PipeName,
        GENERIC_READ | GENERIC_WRITE,
        0,
        nullptr,
        OPEN_EXISTING,
        0,
        nullptr
    );

    BOOL bSuccess = (_hPipe != INVALID_HANDLE_VALUE);
    LeaveCriticalSection(&_cs);
    return bSuccess;
}

void NamedPipeClient::Disconnect()
{
    EnterCriticalSection(&_cs);
    if (_hPipe != INVALID_HANDLE_VALUE && _hPipe != nullptr)
    {
        CloseHandle(_hPipe);
        _hPipe = INVALID_HANDLE_VALUE;
    }
    LeaveCriticalSection(&_cs);
}

BOOL NamedPipeClient::SendCommand(const char* pszCommand, char* pszResponse, DWORD cbResponse, DWORD dwTimeoutMs)
{
    UNREFERENCED_PARAMETER(dwTimeoutMs);

    EnterCriticalSection(&_cs);
    if (!Connect(1000))
    {
        LeaveCriticalSection(&_cs);
        return FALSE;
    }

    char sendBuffer[512];
    StringCbPrintfA(sendBuffer, sizeof(sendBuffer), "%s\n", pszCommand);
    DWORD cbToSend = (DWORD)strlen(sendBuffer);
    DWORD cbWritten = 0;

    BOOL bWrite = WriteFile(_hPipe, sendBuffer, cbToSend, &cbWritten, nullptr);
    if (!bWrite || cbWritten != cbToSend)
    {
        Disconnect();
        LeaveCriticalSection(&_cs);
        return FALSE;
    }

    if (pszResponse && cbResponse > 0)
    {
        ZeroMemory(pszResponse, cbResponse);
        DWORD cbReadTotal = 0;

        while (cbReadTotal + 1 < cbResponse)
        {
            char ch = 0;
            DWORD dwRead = 0;
            if (!ReadFile(_hPipe, &ch, 1, &dwRead, nullptr) || dwRead == 0)
            {
                break;
            }
            if (ch == '\r')
            {
                continue;
            }
            if (ch == '\n')
            {
                break;
            }
            pszResponse[cbReadTotal++] = ch;
        }
        pszResponse[cbReadTotal] = '\0';
    }

    LeaveCriticalSection(&_cs);
    return TRUE;
}

BOOL NamedPipeClient::StartListening(INamedPipeCallback* pCallback)
{
    StopListening();

    _pCallback = pCallback;
    _bListening = TRUE;
    ResetEvent(_hStopEvent);

    _hThread = CreateThread(
        nullptr,
        0,
        ListenerThreadProc,
        this,
        0,
        nullptr
    );

    return (_hThread != nullptr);
}

void NamedPipeClient::StopListening()
{
    if (!_bListening)
    {
        return;
    }

    _bListening = FALSE;
    if (_hStopEvent)
    {
        SetEvent(_hStopEvent);
    }

    // Send cancel command to reset background service
    SendCommand("CMD:CANCEL", nullptr, 0, 500);
    Disconnect();

    if (_hThread)
    {
        WaitForSingleObject(_hThread, 800);
        CloseHandle(_hThread);
        _hThread = nullptr;
    }

    _pCallback = nullptr;
}

DWORD WINAPI NamedPipeClient::ListenerThreadProc(LPVOID lpParam)
{
    NamedPipeClient* pThis = static_cast<NamedPipeClient*>(lpParam);
    if (pThis)
    {
        pThis->ListenerLoop();
    }
    return 0;
}

void NamedPipeClient::ListenerLoop()
{
    if (_pCallback)
    {
        _pCallback->OnStatusChanged(L"Connecting to voice service...");
    }

    // Connect to named pipe
    if (!Connect(2000))
    {
        if (_pCallback)
        {
            _pCallback->OnStatusChanged(L"Voice service unavailable. Click Windows PIN.");
            _pCallback->OnAuthFailed(L"SERVICE_OFFLINE");
        }
        _bListening = FALSE;
        return;
    }

    // Send CMD:START_LISTEN
    char szResp[256] = { 0 };
    if (!SendCommand("CMD:START_LISTEN", szResp, sizeof(szResp), 2000))
    {
        if (_pCallback)
        {
            _pCallback->OnStatusChanged(L"Voice service connection lost. Please retry.");
            _pCallback->OnAuthFailed(L"PIPE_ERROR");
        }
        _bListening = FALSE;
        return;
    }

    // Handle initial state acknowledgment
    if (_strnicmp(szResp, "STATUS:LISTENING", 16) == 0)
    {
        if (_pCallback)
        {
            _pCallback->OnStatusChanged(L"Listening for passphrase... Speak now.");
        }
    }
    else if (_strnicmp(szResp, "AUTH:SUCCESS", 12) == 0)
    {
        // Immediate auth result returned
        goto HandleAuthResult;
    }

    // Await authentication result stream line
    ZeroMemory(szResp, sizeof(szResp));
    {
        DWORD cbReadTotal = 0;
        while (_bListening && WaitForSingleObject(_hStopEvent, 0) == WAIT_TIMEOUT && cbReadTotal + 1 < sizeof(szResp))
        {
            char ch = 0;
            DWORD dwRead = 0;
            if (!ReadFile(_hPipe, &ch, 1, &dwRead, nullptr) || dwRead == 0)
            {
                break;
            }
            if (ch == '\r')
            {
                continue;
            }
            if (ch == '\n')
            {
                break;
            }
            szResp[cbReadTotal++] = ch;
        }
        szResp[cbReadTotal] = '\0';
    }

HandleAuthResult:
    if (!_bListening || WaitForSingleObject(_hStopEvent, 0) != WAIT_TIMEOUT)
    {
        return;
    }

    if (_strnicmp(szResp, "AUTH:SUCCESS", 12) == 0)
    {
        // Parse format: AUTH:SUCCESS[:username[:secret]]
        WCHAR wszUser[128] = { 0 };
        WCHAR wszSecret[128] = { 0 };

        char* pToken = szResp + 12;
        if (*pToken == ':')
        {
            pToken++;
            char* pNext = strchr(pToken, ':');
            if (pNext)
            {
                *pNext = '\0';
                MultiByteToWideChar(CP_UTF8, 0, pToken, -1, wszUser, ARRAYSIZE(wszUser));
                MultiByteToWideChar(CP_UTF8, 0, pNext + 1, -1, wszSecret, ARRAYSIZE(wszSecret));
            }
            else
            {
                MultiByteToWideChar(CP_UTF8, 0, pToken, -1, wszUser, ARRAYSIZE(wszUser));
            }
        }

        if (_pCallback)
        {
            _pCallback->OnStatusChanged(L"Voice verified! Unlocking desktop...");
            _pCallback->OnAuthSuccess(wszUser, wszSecret);
        }
    }
    else if (_strnicmp(szResp, "AUTH:FAILED", 11) == 0)
    {
        WCHAR wszReason[128] = { 0 };
        if (szResp[11] == ':')
        {
            MultiByteToWideChar(CP_UTF8, 0, szResp + 12, -1, wszReason, ARRAYSIZE(wszReason));
        }

        if (_pCallback)
        {
            _pCallback->OnStatusChanged(L"Voice not recognized. Please retry or click Windows PIN.");
            _pCallback->OnAuthFailed(wszReason);
        }
    }

    _bListening = FALSE;
}
