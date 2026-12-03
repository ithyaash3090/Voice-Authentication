// NamedPipeClient.cpp - Non-blocking overlapped Win32 Named Pipe client for VoiceAuthService IPC
#include "NamedPipeClient.h"
#include <cstdio>
#include <cstring>

const WCHAR NamedPipeClient::PipeName[] = L"\\\\.\\pipe\\VoiceAuthPipe";

NamedPipeClient::NamedPipeClient() :
    _hPipe(INVALID_HANDLE_VALUE),
    _hThread(nullptr),
    _hStopEvent(nullptr),
    _pCallback(nullptr),
    _bListening(0)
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
    LeaveCriticalSection(&_cs);

    // Exponential retry backoff so Win + L never fails transiently while service binds/recycles
    DWORD elapsedMs = 0;
    DWORD backoffMs = 25;
    DWORD attempt = 0;
    HANDLE hPipe = INVALID_HANDLE_VALUE;
    DWORD lastErr = ERROR_SUCCESS;

    while (TRUE)
    {
        attempt++;
        if (_hStopEvent && WaitForSingleObject(_hStopEvent, 0) == WAIT_OBJECT_0)
        {
            return FALSE;
        }

        hPipe = CreateFileW(
            PipeName,
            GENERIC_READ | GENERIC_WRITE,
            0,
            nullptr,
            OPEN_EXISTING,
            FILE_FLAG_OVERLAPPED,
            nullptr
        );

        if (hPipe != INVALID_HANDLE_VALUE)
        {
            break;
        }

        lastErr = GetLastError();
        if (lastErr == ERROR_ACCESS_DENIED)
        {
            OutputDebugStringW(L"[VoiceAuth][NamedPipeClient] Connect failed: ERROR_ACCESS_DENIED (check PipeSecurity ACLs).\n");
            break;
        }

        if (elapsedMs >= dwTimeoutMs)
        {
            WCHAR szDbg[160];
            StringCchPrintfW(szDbg, ARRAYSIZE(szDbg),
                L"[VoiceAuth][NamedPipeClient] Connect timed out after %lu attempts (%lu ms). LastError=%lu\n",
                attempt, elapsedMs, lastErr);
            OutputDebugStringW(szDbg);
            break;
        }

        if (lastErr == ERROR_PIPE_BUSY)
        {
            DWORD waitSlice = (backoffMs > 200) ? 200 : backoffMs;
            WaitNamedPipeW(PipeName, waitSlice);
        }
        else
        {
            DWORD sleepSlice = (elapsedMs + backoffMs > dwTimeoutMs) ? (dwTimeoutMs - elapsedMs) : backoffMs;
            if (_hStopEvent)
            {
                if (WaitForSingleObject(_hStopEvent, sleepSlice) == WAIT_OBJECT_0)
                {
                    return FALSE;
                }
            }
            else
            {
                Sleep(sleepSlice);
            }
        }

        elapsedMs += backoffMs;
        if (backoffMs < 400)
        {
            backoffMs *= 2;
        }
    }

    if (hPipe == INVALID_HANDLE_VALUE)
    {
        return FALSE;
    }

    EnterCriticalSection(&_cs);
    if (_hPipe != INVALID_HANDLE_VALUE && _hPipe != nullptr)
    {
        CloseHandle(hPipe);
    }
    else
    {
        _hPipe = hPipe;
    }
    LeaveCriticalSection(&_cs);
    return TRUE;
}

void NamedPipeClient::Disconnect()
{
    HANDLE hToClose = INVALID_HANDLE_VALUE;
    EnterCriticalSection(&_cs);
    if (_hPipe != INVALID_HANDLE_VALUE && _hPipe != nullptr)
    {
        hToClose = _hPipe;
        _hPipe = INVALID_HANDLE_VALUE;
    }
    LeaveCriticalSection(&_cs);

    if (hToClose != INVALID_HANDLE_VALUE && hToClose != nullptr)
    {
        CancelIoEx(hToClose, nullptr);
        CloseHandle(hToClose);
    }
}

BOOL NamedPipeClient::WriteLineOverlapped(HANDLE hPipe, const char* pszLine, DWORD dwTimeoutMs)
{
    if (hPipe == INVALID_HANDLE_VALUE || !pszLine)
    {
        return FALSE;
    }

    char sendBuffer[512];
    if (FAILED(StringCbPrintfA(sendBuffer, sizeof(sendBuffer), "%s\n", pszLine)))
    {
        return FALSE;
    }

    OVERLAPPED ov = { 0 };
    ov.hEvent = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    if (!ov.hEvent)
    {
        return FALSE;
    }

    DWORD cbToSend = (DWORD)strlen(sendBuffer);
    DWORD cbWritten = 0;
    BOOL ok = WriteFile(hPipe, sendBuffer, cbToSend, &cbWritten, &ov);

    if (!ok)
    {
        DWORD err = GetLastError();
        if (err == ERROR_IO_PENDING)
        {
            HANDLE waitHandles[2] = { _hStopEvent, ov.hEvent };
            DWORD waitCount = _hStopEvent ? 2 : 1;
            HANDLE* pHandles = _hStopEvent ? waitHandles : &ov.hEvent;
            DWORD dwWait = WaitForMultipleObjects(waitCount, pHandles, FALSE, dwTimeoutMs);

            if ((_hStopEvent && dwWait == WAIT_OBJECT_0) || dwWait == WAIT_TIMEOUT || dwWait == WAIT_FAILED)
            {
                CancelIoEx(hPipe, &ov);
                GetOverlappedResult(hPipe, &ov, &cbWritten, TRUE);
                CloseHandle(ov.hEvent);
                return FALSE;
            }
            ok = GetOverlappedResult(hPipe, &ov, &cbWritten, FALSE);
        }
    }

    CloseHandle(ov.hEvent);
    return ok && (cbWritten == cbToSend);
}

BOOL NamedPipeClient::ReadLineOverlapped(HANDLE hPipe, char* pszOut, DWORD cbOut, DWORD dwTimeoutMs)
{
    if (hPipe == INVALID_HANDLE_VALUE || !pszOut || cbOut < 2)
    {
        return FALSE;
    }

    ZeroMemory(pszOut, cbOut);
    DWORD cbReadTotal = 0;
    ULONGLONG startTick = GetTickCount64();

    OVERLAPPED ov = { 0 };
    ov.hEvent = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    if (!ov.hEvent)
    {
        return FALSE;
    }

    BOOL result = FALSE;
    while (cbReadTotal + 1 < cbOut)
    {
        if (_hStopEvent && WaitForSingleObject(_hStopEvent, 0) == WAIT_OBJECT_0)
        {
            break;
        }

        ULONGLONG elapsed = GetTickCount64() - startTick;
        if (elapsed >= dwTimeoutMs)
        {
            break;
        }
        DWORD remaining = (DWORD)(dwTimeoutMs - elapsed);

        ResetEvent(ov.hEvent);
        char ch = 0;
        DWORD dwRead = 0;
        BOOL ok = ReadFile(hPipe, &ch, 1, &dwRead, &ov);

        if (!ok)
        {
            DWORD err = GetLastError();
            if (err == ERROR_IO_PENDING)
            {
                HANDLE waitHandles[2] = { _hStopEvent, ov.hEvent };
                DWORD waitCount = _hStopEvent ? 2 : 1;
                HANDLE* pHandles = _hStopEvent ? waitHandles : &ov.hEvent;
                DWORD dwWait = WaitForMultipleObjects(waitCount, pHandles, FALSE, remaining);

                if ((_hStopEvent && dwWait == WAIT_OBJECT_0) || dwWait == WAIT_TIMEOUT || dwWait == WAIT_FAILED)
                {
                    CancelIoEx(hPipe, &ov);
                    GetOverlappedResult(hPipe, &ov, &dwRead, TRUE);
                    break;
                }
                if (!GetOverlappedResult(hPipe, &ov, &dwRead, FALSE) || dwRead == 0)
                {
                    break;
                }
            }
            else
            {
                break;
            }
        }
        else if (dwRead == 0)
        {
            break;
        }

        if (ch == '\r')
        {
            continue;
        }
        if (ch == '\n')
        {
            result = TRUE;
            break;
        }
        pszOut[cbReadTotal++] = ch;
    }

    pszOut[cbReadTotal] = '\0';
    CloseHandle(ov.hEvent);
    return result && cbReadTotal > 0;
}

BOOL NamedPipeClient::SendCommand(const char* pszCommand, char* pszResponse, DWORD cbResponse, DWORD dwTimeoutMs)
{
    if (!Connect(300))
    {
        return FALSE;
    }

    EnterCriticalSection(&_cs);
    HANDLE hPipe = _hPipe;
    LeaveCriticalSection(&_cs);

    if (!WriteLineOverlapped(hPipe, pszCommand, dwTimeoutMs))
    {
        Disconnect();
        return FALSE;
    }

    if (pszResponse && cbResponse > 0)
    {
        if (!ReadLineOverlapped(hPipe, pszResponse, cbResponse, dwTimeoutMs))
        {
            return FALSE;
        }
    }

    return TRUE;
}

BOOL NamedPipeClient::StartListening(INamedPipeCallback* pCallback)
{
    StopListening();

    _pCallback = pCallback;
    InterlockedExchange(&_bListening, 1);
    if (_hStopEvent)
    {
        ResetEvent(_hStopEvent);
    }

    _hThread = CreateThread(
        nullptr,
        0,
        ListenerThreadProc,
        this,
        0,
        nullptr
    );

    if (!_hThread)
    {
        InterlockedExchange(&_bListening, 0);
        return FALSE;
    }

    return TRUE;
}

void NamedPipeClient::StopListening()
{
    if (InterlockedCompareExchange(&_bListening, 0, 1) == 0 && !_hThread)
    {
        return;
    }

    if (_hStopEvent)
    {
        SetEvent(_hStopEvent);
    }

    // Cancel any pending overlapped I/O immediately without blocking UI thread
    EnterCriticalSection(&_cs);
    HANDLE hPipe = _hPipe;
    LeaveCriticalSection(&_cs);
    if (hPipe != INVALID_HANDLE_VALUE && hPipe != nullptr)
    {
        CancelIoEx(hPipe, nullptr);
    }

    if (_hThread)
    {
        WaitForSingleObject(_hThread, 1500);
        CloseHandle(_hThread);
        _hThread = nullptr;
    }

    Disconnect();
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
    INamedPipeCallback* pCallback = _pCallback;
    if (pCallback)
    {
        pCallback->OnStatusChanged(L"Connecting to voice service...");
    }

    if (!Connect(300))
    {
        if (_bListening && pCallback)
        {
            pCallback->OnStatusChanged(L"Voice service offline. Click Windows PIN or Password.");
            pCallback->OnAuthFailed(L"SERVICE_OFFLINE");
        }
        InterlockedExchange(&_bListening, 0);
        return;
    }

    EnterCriticalSection(&_cs);
    HANDLE hPipe = _hPipe;
    LeaveCriticalSection(&_cs);

    if (!WriteLineOverlapped(hPipe, "CMD:START_LISTEN", 1000))
    {
        if (_bListening && pCallback)
        {
            pCallback->OnStatusChanged(L"Voice service connection lost. Use PIN or retry.");
            pCallback->OnAuthFailed(L"PIPE_ERROR");
        }
        Disconnect();
        InterlockedExchange(&_bListening, 0);
        return;
    }

    char szResp[512] = { 0 };
    if (!ReadLineOverlapped(hPipe, szResp, sizeof(szResp), 2000))
    {
        if (_bListening && pCallback)
        {
            pCallback->OnStatusChanged(L"Voice service did not respond. Use PIN or retry.");
            pCallback->OnAuthFailed(L"PIPE_ERROR");
        }
        Disconnect();
        InterlockedExchange(&_bListening, 0);
        return;
    }

    if (_strnicmp(szResp, "STATUS:LISTENING", 16) == 0)
    {
        if (_bListening && pCallback)
        {
            pCallback->OnStatusChanged(L"MIC_OPEN");
        }

        // Loop reading STATUS:TEXT:... progress lines until AUTH:SUCCESS or AUTH:FAILED arrives
        ULONGLONG listenStart = GetTickCount64();
        const ULONGLONG maxListenMs = 15000;
        while (TRUE)
        {
            if (!_bListening || (_hStopEvent && WaitForSingleObject(_hStopEvent, 0) == WAIT_OBJECT_0))
            {
                Disconnect();
                InterlockedExchange(&_bListening, 0);
                return;
            }

            ULONGLONG elapsed = GetTickCount64() - listenStart;
            if (elapsed >= maxListenMs)
            {
                if (_bListening && pCallback)
                {
                    pCallback->OnAuthFailed(L"TIMEOUT");
                }
                Disconnect();
                InterlockedExchange(&_bListening, 0);
                return;
            }

            DWORD waitSlice = (DWORD)(maxListenMs - elapsed);
            ZeroMemory(szResp, sizeof(szResp));
            if (!ReadLineOverlapped(hPipe, szResp, sizeof(szResp), waitSlice))
            {
                if (_bListening && pCallback && WaitForSingleObject(_hStopEvent, 0) != WAIT_OBJECT_0)
                {
                    pCallback->OnAuthFailed(L"TIMEOUT");
                }
                Disconnect();
                InterlockedExchange(&_bListening, 0);
                return;
            }

            if (_strnicmp(szResp, "STATUS:TEXT:", 12) == 0)
            {
                WCHAR wszStatus[256] = { 0 };
                MultiByteToWideChar(CP_UTF8, 0, szResp + 12, -1, wszStatus, ARRAYSIZE(wszStatus));
                if (_bListening && pCallback && wszStatus[0] != L'\0')
                {
                    pCallback->OnStatusChanged(wszStatus);
                }
                continue;
            }

            // Received terminal AUTH:SUCCESS / AUTH:FAILED / error line
            break;
        }
    }

    if (!_bListening || (_hStopEvent && WaitForSingleObject(_hStopEvent, 0) == WAIT_OBJECT_0))
    {
        Disconnect();
        InterlockedExchange(&_bListening, 0);
        return;
    }

    if (_strnicmp(szResp, "AUTH:SUCCESS", 12) == 0)
    {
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

        if (pCallback)
        {
            pCallback->OnAuthSuccess(wszUser, wszSecret);
        }
        SecureZeroMemory(wszSecret, sizeof(wszSecret));
        SecureZeroMemory(szResp, sizeof(szResp));
    }
    else if (_strnicmp(szResp, "AUTH:FAILED", 11) == 0)
    {
        WCHAR wszReason[128] = { 0 };
        if (szResp[11] == ':')
        {
            MultiByteToWideChar(CP_UTF8, 0, szResp + 12, -1, wszReason, ARRAYSIZE(wszReason));
        }

        if (pCallback)
        {
            pCallback->OnAuthFailed(wszReason);
        }
    }
    else
    {
        if (pCallback)
        {
            pCallback->OnAuthFailed(L"PIPE_ERROR");
        }
    }

    Disconnect();
    InterlockedExchange(&_bListening, 0);
}
