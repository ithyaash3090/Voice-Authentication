// NamedPipeClient.cpp - Non-blocking overlapped Win32 Named Pipe client for VoiceAuthService IPC
#include "NamedPipeClient.h"
#include <mmsystem.h>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

namespace {

bool WritePcm16MonoWavFile(const std::string& path, const std::vector<unsigned char>& pcmBytes, DWORD sampleRate)
{
    FILE* fp = fopen(path.c_str(), "wb");
    if (!fp) return false;

    DWORD dataLen = (DWORD)pcmBytes.size();
    DWORD riffSize = 36 + dataLen;
    DWORD fmtChunkSize = 16;
    WORD audioFmt = 1;
    WORD channels = 1;
    DWORD byteRate = sampleRate * 2;
    WORD blockAlign = 2;
    WORD bitsPerSample = 16;

    fwrite("RIFF", 1, 4, fp);
    fwrite(&riffSize, 4, 1, fp);
    fwrite("WAVE", 1, 4, fp);
    fwrite("fmt ", 1, 4, fp);
    fwrite(&fmtChunkSize, 4, 1, fp);
    fwrite(&audioFmt, 2, 1, fp);
    fwrite(&channels, 2, 1, fp);
    fwrite(&sampleRate, 4, 1, fp);
    fwrite(&byteRate, 4, 1, fp);
    fwrite(&blockAlign, 2, 1, fp);
    fwrite(&bitsPerSample, 2, 1, fp);
    fwrite("data", 1, 4, fp);
    fwrite(&dataLen, 4, 1, fp);
    if (dataLen > 0)
    {
        fwrite(pcmBytes.data(), 1, dataLen, fp);
    }
    fclose(fp);
    return true;
}

bool CaptureLocalConsoleMicToWav(
    std::string& outWavPath,
    INamedPipeCallback* pCallback,
    volatile LONG* pbListening,
    HANDLE hStopEvent)
{
    const int kBufCount = 4;
    const DWORD kBufBytes = 1280; // 40ms @ 16kHz 16-bit mono
    const DWORD kSampleRate = 16000;

    WAVEFORMATEX wfx = {};
    wfx.wFormatTag = WAVE_FORMAT_PCM;
    wfx.nChannels = 1;
    wfx.nSamplesPerSec = kSampleRate;
    wfx.wBitsPerSample = 16;
    wfx.nBlockAlign = 2;
    wfx.nAvgBytesPerSec = kSampleRate * 2;
    wfx.cbSize = 0;

    UINT devCount = waveInGetNumDevs();
    std::vector<UINT> candidates;
    candidates.push_back(WAVE_MAPPER);
    for (UINT d = 0; d < devCount; d++)
    {
        candidates.push_back(d);
    }

    for (size_t c = 0; c < candidates.size(); c++)
    {
        if (!*pbListening || (hStopEvent && WaitForSingleObject(hStopEvent, 0) == WAIT_OBJECT_0))
        {
            return false;
        }

        HWAVEIN hWaveIn = nullptr;
        if (waveInOpen(&hWaveIn, candidates[c], &wfx, 0, 0, CALLBACK_NULL) != MMSYSERR_NOERROR || !hWaveIn)
        {
            continue;
        }

        std::vector<std::vector<unsigned char>> rawBufs(kBufCount, std::vector<unsigned char>(kBufBytes, 0));
        WAVEHDR hdrs[kBufCount];
        ZeroMemory(hdrs, sizeof(hdrs));

        for (int i = 0; i < kBufCount; i++)
        {
            hdrs[i].lpData = (LPSTR)rawBufs[i].data();
            hdrs[i].dwBufferLength = kBufBytes;
            waveInPrepareHeader(hWaveIn, &hdrs[i], sizeof(WAVEHDR));
            waveInAddBuffer(hWaveIn, &hdrs[i], sizeof(WAVEHDR));
        }

        waveInStart(hWaveIn);

        std::vector<unsigned char> pcmAccum;
        pcmAccum.reserve(kSampleRate * 2 * 5);

        int baselineChunks = 0;
        double baselineRmsSum = 0.0;
        int consecutiveVoiced = 0;
        bool speechDetected = false;
        bool notifiedSpeech = false;
        bool hadNonZero = false;
        ULONGLONG startTick = GetTickCount64();
        ULONGLONG firstSpeechTick = 0;
        ULONGLONG lastSpeechTick = 0;
        bool tryNextDevice = false;

        while (*pbListening && (!hStopEvent || WaitForSingleObject(hStopEvent, 0) != WAIT_OBJECT_0))
        {
            bool anyReady = false;
            for (int i = 0; i < kBufCount; i++)
            {
                if (hdrs[i].dwFlags & WHDR_DONE)
                {
                    anyReady = true;
                    DWORD rec = hdrs[i].dwBytesRecorded;
                    if (rec >= 2)
                    {
                        const unsigned char* chunk = rawBufs[i].data();
                        if (pcmAccum.size() + rec <= kSampleRate * 2 * 6)
                        {
                            pcmAccum.insert(pcmAccum.end(), chunk, chunk + rec);
                        }

                        double sumSq = 0.0;
                        DWORD samples = rec / 2;
                        for (DWORD sIdx = 0; sIdx + 1 < rec; sIdx += 2)
                        {
                            short smp = (short)(chunk[sIdx] | (chunk[sIdx + 1] << 8));
                            if (abs((int)smp) >= 32) hadNonZero = true;
                            double norm = smp / 32768.0;
                            sumSq += norm * norm;
                        }
                        double rms = (samples > 0) ? sqrt(sumSq / samples) : 0.0;

                        if (baselineChunks < 4)
                        {
                            baselineChunks++;
                            baselineRmsSum += rms;
                        }
                        else
                        {
                            double noiseFloor = baselineRmsSum / baselineChunks;
                            double triggerRms = noiseFloor * 2.5;
                            if (noiseFloor + 0.003 > triggerRms) triggerRms = noiseFloor + 0.003;
                            if (triggerRms < 0.0035) triggerRms = 0.0035;
                            if (triggerRms > 0.035) triggerRms = 0.035;

                            if (rms >= triggerRms)
                            {
                                consecutiveVoiced++;
                                if (speechDetected || consecutiveVoiced >= 2)
                                {
                                    ULONGLONG now = GetTickCount64();
                                    if (!speechDetected)
                                    {
                                        speechDetected = true;
                                        firstSpeechTick = now;
                                    }
                                    lastSpeechTick = now;
                                }
                            }
                            else
                            {
                                consecutiveVoiced = 0;
                            }
                        }
                    }

                    hdrs[i].dwFlags &= ~WHDR_DONE;
                    hdrs[i].dwBytesRecorded = 0;
                    waveInAddBuffer(hWaveIn, &hdrs[i], sizeof(WAVEHDR));
                }
            }

            if (speechDetected && !notifiedSpeech && pCallback)
            {
                notifiedSpeech = true;
                pCallback->OnStatusChanged(L"Hearing your voice... Keep speaking...");
            }

            ULONGLONG elapsed = GetTickCount64() - startTick;
            if (!hadNonZero && elapsed >= 600 && c + 1 < candidates.size())
            {
                tryNextDevice = true;
                break;
            }
            if (speechDetected)
            {
                ULONGLONG speechDur = GetTickCount64() - firstSpeechTick;
                ULONGLONG silenceMs = GetTickCount64() - lastSpeechTick;
                if (speechDur >= 1300 && silenceMs >= 700)
                {
                    break;
                }
            }
            if (elapsed >= 5000)
            {
                break;
            }
            if (!anyReady)
            {
                Sleep(15);
            }
        }

        waveInStop(hWaveIn);
        waveInReset(hWaveIn);
        for (int i = 0; i < kBufCount; i++)
        {
            waveInUnprepareHeader(hWaveIn, &hdrs[i], sizeof(WAVEHDR));
        }
        waveInClose(hWaveIn);

        if (tryNextDevice)
        {
            continue;
        }

        if (!*pbListening || (hStopEvent && WaitForSingleObject(hStopEvent, 0) == WAIT_OBJECT_0))
        {
            return false;
        }
        if (pcmAccum.size() < 3200 || (!speechDetected && pcmAccum.size() < 16000))
        {
            return false;
        }

        char tempDir[MAX_PATH] = { 0 };
        DWORD len = GetTempPathA(ARRAYSIZE(tempDir), tempDir);
        if (len == 0 || len >= MAX_PATH)
        {
            strcpy_s(tempDir, "C:\\Windows\\Temp\\");
        }
        char wavBuf[MAX_PATH] = { 0 };
        snprintf(wavBuf, ARRAYSIZE(wavBuf), "%svc_local_%lu_%llu.wav",
            tempDir, (unsigned long)GetCurrentProcessId(), (unsigned long long)GetTickCount64());
        outWavPath = wavBuf;
        return WritePcm16MonoWavFile(outWavPath, pcmAccum, kSampleRate);
    }

    return false;
}

} // namespace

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

    // Allow up to 6s on cold boot/restart while VoiceAuthService binds \\.\pipe\VoiceAuthPipe
    // (exits immediately if _hStopEvent is signaled when switching to PIN/Password).
    if (!Connect(6000))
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

        // Loop reading STATUS:TEXT:... / CMD:CAPTURE_LOCAL until AUTH:SUCCESS or AUTH:FAILED arrives
        ULONGLONG listenStart = GetTickCount64();
        const ULONGLONG maxListenMs = 20000;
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

            if (_strnicmp(szResp, "CMD:CAPTURE_LOCAL", 17) == 0)
            {
                std::string localWav;
                if (!CaptureLocalConsoleMicToWav(localWav, pCallback, &_bListening, _hStopEvent))
                {
                    if (_bListening && pCallback && (!_hStopEvent || WaitForSingleObject(_hStopEvent, 0) != WAIT_OBJECT_0))
                    {
                        pCallback->OnAuthFailed(L"NO_SPEECH");
                    }
                    Disconnect();
                    InterlockedExchange(&_bListening, 0);
                    return;
                }

                std::string verifyCmd = "CMD:VERIFY_WAV:" + localWav;
                if (!WriteLineOverlapped(hPipe, verifyCmd.c_str(), 1500))
                {
                    DeleteFileA(localWav.c_str());
                    if (_bListening && pCallback)
                    {
                        pCallback->OnAuthFailed(L"PIPE_ERROR");
                    }
                    Disconnect();
                    InterlockedExchange(&_bListening, 0);
                    return;
                }
                listenStart = GetTickCount64();
                continue;
            }

            if (_strnicmp(szResp, "STATUS:VERIFYING", 16) == 0)
            {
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
