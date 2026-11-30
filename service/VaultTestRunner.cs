using System;
using System.IO;
using System.Security;
using System.Text;

namespace VoiceAuth.Service
{
    public class VaultTestRunner
    {
        public static int Main(string[] args)
        {
            if (args.Length >= 3 && args[0].Equals("store", StringComparison.OrdinalIgnoreCase))
            {
                string user = args[1];
                string pass = args[2];
                string domain = args.Length >= 4 ? args[3] : "";
                string targetPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "vault.dat");
                try
                {
                    CredentialVault.StoreCredential(user, pass, domain, targetPath);
                    Console.WriteLine("[SUCCESS] Credential stored securely in DPAPI vault for user: " + user);
                    return 0;
                }
                catch (Exception ex)
                {
                    Console.WriteLine("[ERROR] Failed to store credential: " + ex.Message);
                    return 1;
                }
            }

            Console.WriteLine("==================================================");
            Console.WriteLine("CREDENTIAL VAULT DPAPI TEST HARNESS");
            Console.WriteLine("==================================================");

            string tempVault = Path.Combine(Path.GetTempPath(), "test_vault_" + Guid.NewGuid().ToString("N") + ".dat");
            int passed = 0;
            int total = 7;

            try
            {
                // Test 1: Store and verify encrypted file does not contain plaintext
                Console.Write("[1/7] Testing DPAPI encryption & ciphertext isolation... ");
                string testUser = "Ithyaash";
                string testDomain = "CONTOSO";
                string testPass = "SuperSecretPassword123!";

                CredentialVault.StoreCredential(testUser, testPass, testDomain, tempVault);

                string fileContent = File.ReadAllText(tempVault);
                if (fileContent.Contains(testPass))
                {
                    Console.WriteLine("FAILED! Plaintext leaked into vault file.");
                    return 1;
                }
                Console.WriteLine("PASSED");
                passed++;

                // Test 2: Decryption without biometric approval must be rejected
                Console.Write("[2/7] Testing biometric authorization enforcement... ");
                bool blocked = false;
                try
                {
                    CredentialVault.RetrieveCredential(testUser, biometricApproved: false, vaultPath: tempVault);
                }
                catch (SecurityException)
                {
                    blocked = true;
                }

                if (!blocked)
                {
                    Console.WriteLine("FAILED! Vault permitted decryption without biometric approval.");
                    return 2;
                }
                Console.WriteLine("PASSED (SecurityException caught)");
                passed++;

                // Test 3: Decryption with biometric approval must succeed
                Console.Write("[3/7] Testing authorized decryption... ");
                string recovered = CredentialVault.RetrieveCredential(testUser, biometricApproved: true, vaultPath: tempVault);
                if (recovered != testPass)
                {
                    Console.WriteLine("FAILED! Recovered password did not match original.");
                    return 3;
                }
                Console.WriteLine("PASSED");
                passed++;

                // Test 4: Existence and domain queries
                Console.Write("[4/7] Testing user existence and domain queries... ");
                if (!CredentialVault.HasCredential(testUser, tempVault))
                {
                    Console.WriteLine("FAILED! HasCredential returned false for existing user.");
                    return 4;
                }
                if (CredentialVault.HasCredential("NonExistentUser", tempVault))
                {
                    Console.WriteLine("FAILED! HasCredential returned true for missing user.");
                    return 4;
                }
                string domain = CredentialVault.GetDomain(testUser, tempVault);
                if (domain != testDomain)
                {
                    Console.WriteLine("FAILED! Domain mismatch.");
                    return 4;
                }
                Console.WriteLine("PASSED");
                passed++;

                // Test 5: Overwrite existing credential
                Console.Write("[5/7] Testing credential update/overwrite... ");
                string newPass = "UpdatedSecretPass456!";
                CredentialVault.StoreCredential(testUser, newPass, testDomain, tempVault);
                string updated = CredentialVault.RetrieveCredential(testUser, biometricApproved: true, vaultPath: tempVault);
                if (updated != newPass)
                {
                    Console.WriteLine("FAILED! Updated password not returned.");
                    return 5;
                }
                Console.WriteLine("PASSED");
                passed++;

                // Test 6: Deletion and vault clearing
                Console.Write("[6/7] Testing credential deletion... ");
                if (!CredentialVault.DeleteCredential(testUser, tempVault))
                {
                    Console.WriteLine("FAILED! DeleteCredential returned false.");
                    return 6;
                }
                if (CredentialVault.HasCredential(testUser, tempVault))
                {
                    Console.WriteLine("FAILED! User still present after deletion.");
                    return 6;
                }
                Console.WriteLine("PASSED");
                passed++;

                // Test 7: ClearAll
                Console.Write("[7/7] Testing vault ClearAll... ");
                CredentialVault.StoreCredential("UserA", "PassA", "", tempVault);
                CredentialVault.ClearAll(tempVault);
                if (File.Exists(tempVault))
                {
                    Console.WriteLine("FAILED! Vault file exists after ClearAll.");
                    return 7;
                }
                Console.WriteLine("PASSED");
                passed++;

                Console.WriteLine("==================================================");
                Console.WriteLine(string.Format("Summary: {0}/{1} tests passed.", passed, total));
                Console.WriteLine("==================================================");
                return 0;
            }
            catch (Exception ex)
            {
                Console.WriteLine("EXCEPTION: " + ex.ToString());
                return 99;
            }
            finally
            {
                if (File.Exists(tempVault))
                {
                    try { File.Delete(tempVault); } catch { }
                }
            }
        }
    }
}
