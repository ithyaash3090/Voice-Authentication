// NamedPipeClient.h - Win32 Named Pipe client for VoiceAuthService IPC
#pragma once

#include "common.h"

class INamedPipeCallback
{
public:
    virtual void OnStatusChanged(PCWSTR pszStatus) = 0;
    virtual void OnAuthSuccess(PCWSTR pszUsername, PCWSTR pszSecret) = 0;
    virtual void OnAuthFailed(PCWSTR pszReason) = 0;
};

class NamedPipeClient
{
public:
    static const WCHAR PipeName[];

    NamedPipeClient();
    ~NamedPipeClient();

    BOOL Connect(DWORD dwTimeoutMs = 1500);
    void Disconnect();

    BOOL SendCommand(const char* pszCommand, char* pszResponse, DWORD cbResponse, DWORD dwTimeoutMs = 3000);

    BOOL StartListening(INamedPipeCallback* pCallback);
    void StopListening();

    BOOL IsListening() const { return _bListening; }
    BOOL IsConnected() const { return _hPipe != INVALID_HANDLE_VALUE && _hPipe != nullptr; }

private:
    static DWORD WINAPI ListenerThreadProc(LPVOID lpParam);
    void ListenerLoop();

    HANDLE _hPipe;
    HANDLE _hThread;
    HANDLE _hStopEvent;
    INamedPipeCallback* _pCallback;
    BOOL _bListening;
    CRITICAL_SECTION _cs;
};
