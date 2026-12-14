using System;
using System.IO;
using System.IO.Pipes;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Text;
using System.Threading;

namespace VoiceAuth.Service
{
    /// <summary>
    /// Delegate for handling incoming commands from the Named Pipe.
    /// </summary>
    public delegate string CommandHandler(string command);

    /// <summary>
    /// High-performance asynchronous Named Pipe IPC Server listening on \\.\pipe\VoiceAuthPipe.
    /// Supports low-latency (<5ms) client connections from Windows Credential Provider (Lock Screen).
    /// </summary>
    public class NamedPipeServer : IDisposable
    {
        public const string DefaultPipeName = "VoiceAuthPipe";
        private const int ConcurrentListeners = 4;
        private readonly string _pipeName;
        private readonly CommandHandler _commandHandler;
        private CancellationTokenSource _cts;
        private Thread[] _listenerThreads;
        private bool _isDisposed;

        public bool IsRunning { get; private set; }

        public event Action<string> OnLogMessage;
        public event Action<string> OnCommandReceived;
        public event Action<Action<string>, CancellationToken> OnListenSessionRequested;
        public event Action<string, Action<string>, CancellationToken> OnVerifyWavRequested;

        public NamedPipeServer(string pipeName = DefaultPipeName, CommandHandler commandHandler = null)
        {
            _pipeName = pipeName;
            _commandHandler = commandHandler ?? DefaultCommandHandler;
        }

        private void Log(string message)
        {
            string formatted = string.Format("[{0:HH:mm:ss.fff}] [NamedPipeServer] {1}", DateTime.Now, message);
            if (OnLogMessage != null)
            {
                OnLogMessage(formatted);
            }
            else
            {
                Console.WriteLine(formatted);
            }
        }

        /// <summary>
        /// Create explicit security configuration allowing NT AUTHORITY\SYSTEM, LOCAL SERVICE,
        /// Interactive / LogonUI, and Everyone access across Session 0 boundaries.
        /// </summary>
        private PipeSecurity CreatePipeSecurity()
        {
            PipeSecurity ps = new PipeSecurity();

            // Grant Full Control to Current Process User (Owner) to ensure CreateNewInstance permissions
            try
            {
                ps.AddAccessRule(new PipeAccessRule(WindowsIdentity.GetCurrent().User, PipeAccessRights.FullControl, AccessControlType.Allow));
            }
            catch { }

            // Grant Full Control to LocalSystem (NT AUTHORITY\SYSTEM)
            SecurityIdentifier localSystemSid = new SecurityIdentifier(WellKnownSidType.LocalSystemSid, null);
            ps.AddAccessRule(new PipeAccessRule(localSystemSid, PipeAccessRights.FullControl, AccessControlType.Allow));

            // Grant Full Control to Builtin Administrators
            SecurityIdentifier adminSid = new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid, null);
            ps.AddAccessRule(new PipeAccessRule(adminSid, PipeAccessRights.FullControl, AccessControlType.Allow));

            // Grant Read/Write to LOCAL SERVICE (NT AUTHORITY\LOCAL SERVICE)
            SecurityIdentifier localServiceSid = new SecurityIdentifier(WellKnownSidType.LocalServiceSid, null);
            ps.AddAccessRule(new PipeAccessRule(localServiceSid, PipeAccessRights.ReadWrite, AccessControlType.Allow));

            // Grant Read/Write to Interactive sessions (LogonUI / Winlogon desktop)
            SecurityIdentifier interactiveSid = new SecurityIdentifier(WellKnownSidType.InteractiveSid, null);
            ps.AddAccessRule(new PipeAccessRule(interactiveSid, PipeAccessRights.ReadWrite, AccessControlType.Allow));

            // Grant Read/Write to Authenticated Users
            SecurityIdentifier authUsersSid = new SecurityIdentifier(WellKnownSidType.AuthenticatedUserSid, null);
            ps.AddAccessRule(new PipeAccessRule(authUsersSid, PipeAccessRights.ReadWrite, AccessControlType.Allow));

            // Grant Read/Write access to World (Everyone) so pre-logon LogonUI can always connect
            SecurityIdentifier everyoneSid = new SecurityIdentifier(WellKnownSidType.WorldSid, null);
            ps.AddAccessRule(new PipeAccessRule(everyoneSid, PipeAccessRights.ReadWrite, AccessControlType.Allow));

            return ps;
        }

        /// <summary>
        /// Start accepting client connections asynchronously across concurrent worker slots.
        /// </summary>
        public void Start()
        {
            if (IsRunning) return;

            _cts = new CancellationTokenSource();
            IsRunning = true;
            Log(string.Format("Starting IPC Named Pipe Server on \\\\.\\pipe\\{0} with {1} listener slots", _pipeName, ConcurrentListeners));

            _listenerThreads = new Thread[ConcurrentListeners];
            for (int i = 0; i < ConcurrentListeners; i++)
            {
                int workerId = i;
                _listenerThreads[i] = new Thread(() => WorkerLoop(workerId))
                {
                    IsBackground = true,
                    Name = string.Format("VoiceAuthPipeWorker_{0}", workerId)
                };
                _listenerThreads[i].Start();
            }
        }

        /// <summary>
        /// Worker loop that maintains an active NamedPipeServerStream instance.
        /// </summary>
        private void WorkerLoop(int workerId)
        {
            while (IsRunning && !_cts.IsCancellationRequested)
            {
                NamedPipeServerStream serverStream = null;
                try
                {
                    PipeSecurity ps = CreatePipeSecurity();
                    serverStream = new NamedPipeServerStream(
                        _pipeName,
                        PipeDirection.InOut,
                        NamedPipeServerStream.MaxAllowedServerInstances,
                        PipeTransmissionMode.Byte,
                        PipeOptions.Asynchronous,
                        4096,
                        4096,
                        ps
                    );

                    IAsyncResult asyncResult = serverStream.BeginWaitForConnection(null, null);
                    WaitHandle[] waitHandles = new WaitHandle[] { asyncResult.AsyncWaitHandle, _cts.Token.WaitHandle };
                    int index = WaitHandle.WaitAny(waitHandles);

                    if (index == 1 || _cts.IsCancellationRequested)
                    {
                        serverStream.Close();
                        break;
                    }

                    try
                    {
                        serverStream.EndWaitForConnection(asyncResult);
                    }
                    catch (IOException)
                    {
                        // Client connected and closed before handshake completed; recycle cleanly
                        serverStream.Dispose();
                        serverStream = null;
                        continue;
                    }

                    // Process connected client
                    ProcessClient(serverStream);
                }
                catch (ObjectDisposedException)
                {
                    break;
                }
                catch (Exception ex)
                {
                    if (IsRunning && !_cts.IsCancellationRequested)
                    {
                        if (!(ex is IOException && (ex.Message.Contains("closed") || ex.Message.Contains("broken"))))
                        {
                            Log(string.Format("Worker {0} notice: {1}", workerId, ex.Message));
                        }
                        Thread.Sleep(10);
                    }
                }
                finally
                {
                    if (serverStream != null)
                    {
                        try { serverStream.Dispose(); } catch { }
                    }
                }
            }
        }

        /// <summary>
        /// Handle an active connected client stream. Reads line-delimited commands and sends responses.
        /// Supports asynchronous push responses for CMD:START_LISTEN sessions.
        /// </summary>
        private void ProcessClient(NamedPipeServerStream stream)
        {
            using (stream)
            {
                CancellationTokenSource sessionCts = null;
                object writeLock = new object();
                bool streamDisposed = false;

                try
                {
                    UTF8Encoding utf8NoBom = new UTF8Encoding(false);
                    using (StreamReader reader = new StreamReader(stream, utf8NoBom))
                    using (StreamWriter writer = new StreamWriter(stream, utf8NoBom) { AutoFlush = true })
                    {
                        Action<string> safeWriteLine = line =>
                        {
                            lock (writeLock)
                            {
                                if (!streamDisposed && stream.IsConnected && !string.IsNullOrEmpty(line))
                                {
                                    try
                                    {
                                        writer.WriteLine(line);
                                        writer.Flush();
                                    }
                                    catch (IOException) { }
                                    catch (ObjectDisposedException) { }
                                }
                            }
                        };

                        while (stream.IsConnected && !_cts.IsCancellationRequested)
                        {
                            string commandLine = reader.ReadLine();
                            if (commandLine == null)
                            {
                                // Client closed connection
                                break;
                            }

                            commandLine = commandLine.Trim();
                            if (string.IsNullOrEmpty(commandLine))
                            {
                                continue;
                            }

                            if (OnCommandReceived != null)
                            {
                                OnCommandReceived(commandLine);
                            }

                            string upper = commandLine.ToUpperInvariant();
                            if (upper == "CMD:CANCEL" && sessionCts != null)
                            {
                                try { sessionCts.Cancel(); } catch { }
                            }

                            // Process command through handler
                            string response = _commandHandler(commandLine);

                            // Send synchronous response followed by newline
                            safeWriteLine(response);

                            // Trigger asynchronous biometric listen session if subscribed
                            if (upper == "CMD:START_LISTEN" && OnListenSessionRequested != null)
                            {
                                if (sessionCts != null)
                                {
                                    try { sessionCts.Cancel(); sessionCts.Dispose(); } catch { }
                                }
                                sessionCts = CancellationTokenSource.CreateLinkedTokenSource(_cts.Token);
                                CancellationToken sessionToken = sessionCts.Token;
                                Action<string> sessionPush = line =>
                                {
                                    if (!sessionToken.IsCancellationRequested)
                                    {
                                        safeWriteLine(line);
                                    }
                                };
                                OnListenSessionRequested(sessionPush, sessionToken);
                            }
                            else if (upper.StartsWith("CMD:VERIFY_WAV:") && OnVerifyWavRequested != null)
                            {
                                if (sessionCts != null)
                                {
                                    try { sessionCts.Cancel(); sessionCts.Dispose(); } catch { }
                                }
                                sessionCts = CancellationTokenSource.CreateLinkedTokenSource(_cts.Token);
                                CancellationToken sessionToken = sessionCts.Token;
                                string wavPath = commandLine.Substring("CMD:VERIFY_WAV:".Length).Trim();
                                Action<string> sessionPush = line =>
                                {
                                    if (!sessionToken.IsCancellationRequested)
                                    {
                                        safeWriteLine(line);
                                    }
                                };
                                OnVerifyWavRequested(wavPath, sessionPush, sessionToken);
                            }
                        }
                    }
                }
                catch (IOException)
                {
                    // Client disconnected or pipe broke - normal lifecycle
                }
                catch (Exception ex)
                {
                    Log(string.Format("Client handler exception: {0}", ex.Message));
                }
                finally
                {
                    streamDisposed = true;
                    if (sessionCts != null)
                    {
                        try { sessionCts.Cancel(); sessionCts.Dispose(); } catch { }
                    }
                }
            }
        }

        /// <summary>
        /// Default command processor following the system architecture contract.
        /// </summary>
        public static string DefaultCommandHandler(string command)
        {
            if (string.IsNullOrEmpty(command))
            {
                return "STATUS:ERROR:EMPTY_COMMAND";
            }

            string upper = command.ToUpperInvariant();

            if (upper == "CMD:START_LISTEN")
            {
                // Informs Credential Provider that the service has entered active listening state
                return "STATUS:LISTENING";
            }
            else if (upper == "CMD:CANCEL")
            {
                // Cancels any in-progress listening or verification session
                return "STATUS:READY";
            }
            else if (upper == "CMD:STATUS" || upper == "CMD:PING")
            {
                // Healthcheck ping
                return "STATUS:READY";
            }
            else if (upper == "CMD:START_ENROLLMENT")
            {
                // Prepares service for enrollment mode
                return "STATUS:READY";
            }
            else if (upper.StartsWith("CMD:STORE_CREDENTIAL:"))
            {
                // Format: CMD:STORE_CREDENTIAL:<USERNAME>:<BASE64_PASSWORD> or <USERNAME>:<DOMAIN>:<BASE64_PASSWORD>
                try
                {
                    string rest = command.Substring("CMD:STORE_CREDENTIAL:".Length);
                    string[] parts = rest.Split(':');
                    if (parts.Length >= 2)
                    {
                        string user = parts[0];
                        string domain = parts.Length >= 3 ? parts[1] : string.Empty;
                        string b64Pass = parts.Length >= 3 ? parts[2] : parts[1];
                        byte[] passBytes = Convert.FromBase64String(b64Pass);
                        string plainPass = Encoding.UTF8.GetString(passBytes);
                        Array.Clear(passBytes, 0, passBytes.Length);

                        CredentialVault.StoreCredential(user, plainPass, domain);
                        return "STATUS:VAULT_STORED";
                    }
                    return "STATUS:ERROR:INVALID_CREDENTIAL_FORMAT";
                }
                catch (Exception ex)
                {
                    return "STATUS:ERROR:VAULT_STORE_FAILED:" + ex.Message;
                }
            }
            else if (upper.StartsWith("CMD:VAULT_STATUS:"))
            {
                try
                {
                    string user = command.Substring("CMD:VAULT_STATUS:".Length).Trim();
                    bool exists = CredentialVault.HasCredential(user);
                    return exists ? "STATUS:VAULT_EXISTS" : "STATUS:VAULT_EMPTY";
                }
                catch (Exception ex)
                {
                    return "STATUS:ERROR:" + ex.Message;
                }
            }
            else
            {
                return "STATUS:ERROR:UNKNOWN_COMMAND";
            }
        }

        /// <summary>
        /// Stop the pipe server.
        /// </summary>
        public void Stop()
        {
            if (!IsRunning) return;

            Log("Stopping IPC Named Pipe Server...");
            IsRunning = false;

            if (_cts != null)
            {
                _cts.Cancel();
            }

            if (_listenerThreads != null)
            {
                foreach (Thread t in _listenerThreads)
                {
                    if (t != null && t.IsAlive)
                    {
                        t.Join(200);
                    }
                }
            }

            Log("IPC Named Pipe Server stopped successfully.");
        }

        public void Dispose()
        {
            if (!_isDisposed)
            {
                Stop();
                if (_cts != null)
                {
                    _cts.Dispose();
                }
                _isDisposed = true;
            }
        }
    }
}
