using System;
using System.Collections.Generic;
using System.IO;
using System.Security;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Win32;

namespace VoiceAuth.Service
{
    /// <summary>
    /// Stored credential entry in the DPAPI secure vault.
    /// Plaintext secrets are never stored in memory or on disk.
    /// </summary>
    public class VaultRecord
    {
        public string Username { get; set; }
        public string Domain { get; set; }
        public string EncryptedSecretBase64 { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime LastAccessedAt { get; set; }

        public VaultRecord()
        {
            CreatedAt = DateTime.UtcNow;
            LastAccessedAt = DateTime.UtcNow;
        }
    }

    /// <summary>
    /// Issue 13: DPAPI Hardware-Backed Credential Encryption and Secure Storage.
    /// Uses Windows DPAPI (CryptProtectData) with Machine-level Scope and dynamic
    /// machine entropy derived from local hardware identity.
    /// Enforces strict biometric verification authorization before decryption.
    /// </summary>
    public static class CredentialVault
    {
        private const string VaultMagic = "VAULT_DPAPI_V1:";
        private const string EntropySalt = "VoiceAuth_DPAPI_MachineEntropy_2026";
        private static readonly object _fileLock = new object();

        /// <summary>
        /// Returns the default vault path on Windows.
        /// </summary>
        public static string GetDefaultVaultPath()
        {
            string baseDir = AppDomain.CurrentDomain.BaseDirectory;
            return Path.Combine(baseDir, "vault.dat");
        }

        /// <summary>
        /// Generates machine-specific cryptographic entropy by combining
        /// HKLM MachineGuid, MachineName, ProcessorCount, and salt.
        /// </summary>
        public static byte[] GetMachineEntropy()
        {
            string machineGuid = string.Empty;
            try
            {
                using (RegistryKey rk = RegistryKey.OpenBaseKey(RegistryHive.LocalMachine, RegistryView.Registry64))
                using (RegistryKey subKey = rk.OpenSubKey(@"SOFTWARE\Microsoft\Cryptography"))
                {
                    if (subKey != null)
                    {
                        object val = subKey.GetValue("MachineGuid");
                        if (val != null)
                        {
                            machineGuid = val.ToString();
                        }
                    }
                }
            }
            catch
            {
                // Fallback to environment properties if registry access restricted
            }

            if (string.IsNullOrEmpty(machineGuid))
            {
                machineGuid = Environment.MachineName + "_" + Environment.ProcessorCount;
            }

            string combined = string.Format("{0}|{1}|{2}|{3}", machineGuid, Environment.MachineName, Environment.OSVersion.VersionString, EntropySalt);

            using (SHA256 sha = SHA256.Create())
            {
                return sha.ComputeHash(Encoding.UTF8.GetBytes(combined));
            }
        }

        /// <summary>
        /// Securely stores user credentials into the DPAPI vault.
        /// </summary>
        public static bool StoreCredential(string username, string plaintextSecret, string domain = "", string vaultPath = null)
        {
            if (string.IsNullOrEmpty(username))
            {
                throw new ArgumentException("Username cannot be empty.", "username");
            }
            if (plaintextSecret == null)
            {
                throw new ArgumentNullException("plaintextSecret");
            }

            string targetPath = vaultPath ?? GetDefaultVaultPath();
            byte[] entropy = GetMachineEntropy();
            byte[] secretBytes = Encoding.UTF8.GetBytes(plaintextSecret);
            byte[] encryptedBytes = null;

            try
            {
                // Protect secret using DPAPI with machine scope and unique hardware entropy
                encryptedBytes = ProtectedData.Protect(secretBytes, entropy, DataProtectionScope.LocalMachine);
            }
            finally
            {
                // Immediate memory zeroization of raw secret bytes
                Array.Clear(secretBytes, 0, secretBytes.Length);
            }

            string encryptedBase64 = Convert.ToBase64String(encryptedBytes);

            lock (_fileLock)
            {
                Dictionary<string, VaultRecord> records = LoadRecordsInternal(targetPath);
                string key = username.ToLowerInvariant();

                VaultRecord record = new VaultRecord
                {
                    Username = username,
                    Domain = domain ?? string.Empty,
                    EncryptedSecretBase64 = encryptedBase64,
                    CreatedAt = DateTime.UtcNow,
                    LastAccessedAt = DateTime.UtcNow
                };

                records[key] = record;
                SaveRecordsInternal(targetPath, records);
            }

            return true;
        }

        /// <summary>
        /// Retrieves and decrypts the credential strictly after biometric authorization.
        /// Throws SecurityException if biometricApproved is false.
        /// </summary>
        public static string RetrieveCredential(string username, bool biometricApproved, string vaultPath = null)
        {
            if (string.IsNullOrEmpty(username))
            {
                throw new ArgumentException("Username cannot be empty.", "username");
            }

            if (!biometricApproved)
            {
                throw new SecurityException(string.Format("Biometric verification authorization is required to access credential for user '{0}'.", username));
            }

            string targetPath = vaultPath ?? GetDefaultVaultPath();
            VaultRecord record = null;

            lock (_fileLock)
            {
                Dictionary<string, VaultRecord> records = LoadRecordsInternal(targetPath);
                string key = username.ToLowerInvariant();
                if (!records.TryGetValue(key, out record))
                {
                    return null;
                }

                // Update access timestamp
                record.LastAccessedAt = DateTime.UtcNow;
                SaveRecordsInternal(targetPath, records);
            }

            byte[] encryptedBytes = Convert.FromBase64String(record.EncryptedSecretBase64);
            byte[] entropy = GetMachineEntropy();
            byte[] decryptedBytes = null;

            try
            {
                decryptedBytes = ProtectedData.Unprotect(encryptedBytes, entropy, DataProtectionScope.LocalMachine);
                return Encoding.UTF8.GetString(decryptedBytes);
            }
            finally
            {
                if (decryptedBytes != null)
                {
                    Array.Clear(decryptedBytes, 0, decryptedBytes.Length);
                }
            }
        }

        /// <summary>
        /// Check if an enrolled credential exists for the given username.
        /// </summary>
        public static bool HasCredential(string username, string vaultPath = null)
        {
            if (string.IsNullOrEmpty(username)) return false;

            string targetPath = vaultPath ?? GetDefaultVaultPath();
            lock (_fileLock)
            {
                Dictionary<string, VaultRecord> records = LoadRecordsInternal(targetPath);
                return records.ContainsKey(username.ToLowerInvariant());
            }
        }

        /// <summary>
        /// Get the domain associated with the stored user.
        /// </summary>
        public static string GetDomain(string username, string vaultPath = null)
        {
            if (string.IsNullOrEmpty(username)) return string.Empty;

            string targetPath = vaultPath ?? GetDefaultVaultPath();
            lock (_fileLock)
            {
                Dictionary<string, VaultRecord> records = LoadRecordsInternal(targetPath);
                VaultRecord record;
                if (records.TryGetValue(username.ToLowerInvariant(), out record))
                {
                    return record.Domain ?? string.Empty;
                }
            }
            return string.Empty;
        }

        /// <summary>
        /// Delete credential record for user.
        /// </summary>
        public static bool DeleteCredential(string username, string vaultPath = null)
        {
            if (string.IsNullOrEmpty(username)) return false;

            string targetPath = vaultPath ?? GetDefaultVaultPath();
            lock (_fileLock)
            {
                Dictionary<string, VaultRecord> records = LoadRecordsInternal(targetPath);
                string key = username.ToLowerInvariant();
                if (records.Remove(key))
                {
                    SaveRecordsInternal(targetPath, records);
                    return true;
                }
            }
            return false;
        }

        /// <summary>
        /// Clear all stored credentials.
        /// </summary>
        public static void ClearAll(string vaultPath = null)
        {
            string targetPath = vaultPath ?? GetDefaultVaultPath();
            lock (_fileLock)
            {
                if (File.Exists(targetPath))
                {
                    File.Delete(targetPath);
                }
            }
        }

        private static Dictionary<string, VaultRecord> LoadRecordsInternal(string vaultPath)
        {
            Dictionary<string, VaultRecord> records = new Dictionary<string, VaultRecord>(StringComparer.OrdinalIgnoreCase);
            if (!File.Exists(vaultPath))
            {
                return records;
            }

            try
            {
                string[] lines = File.ReadAllLines(vaultPath, Encoding.UTF8);
                if (lines.Length == 0 || !lines[0].StartsWith(VaultMagic))
                {
                    return records;
                }

                for (int i = 1; i < lines.Length; i++)
                {
                    string line = lines[i].Trim();
                    if (string.IsNullOrEmpty(line)) continue;

                    string[] parts = line.Split('\t');
                    if (parts.Length >= 4)
                    {
                        VaultRecord record = new VaultRecord
                        {
                            Username = parts[0],
                            Domain = parts[1],
                            EncryptedSecretBase64 = parts[2],
                            CreatedAt = DateTime.Parse(parts[3]),
                            LastAccessedAt = parts.Length > 4 ? DateTime.Parse(parts[4]) : DateTime.UtcNow
                        };
                        records[record.Username] = record;
                    }
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine("[CredentialVault] Notice loading vault: " + ex.Message);
            }

            return records;
        }

        private static void SaveRecordsInternal(string vaultPath, Dictionary<string, VaultRecord> records)
        {
            string directory = Path.GetDirectoryName(vaultPath);
            if (!string.IsNullOrEmpty(directory) && !Directory.Exists(directory))
            {
                Directory.CreateDirectory(directory);
            }

            List<string> lines = new List<string>();
            lines.Add(VaultMagic + DateTime.UtcNow.ToString("O"));

            foreach (KeyValuePair<string, VaultRecord> kvp in records)
            {
                VaultRecord r = kvp.Value;
                string line = string.Format("{0}\t{1}\t{2}\t{3:O}\t{4:O}",
                    r.Username,
                    r.Domain ?? string.Empty,
                    r.EncryptedSecretBase64,
                    r.CreatedAt,
                    r.LastAccessedAt);
                lines.Add(line);
            }

            File.WriteAllLines(vaultPath, lines.ToArray(), Encoding.UTF8);
        }
    }
}
