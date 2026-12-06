// Interactive Portal Logic: Direct Release Assets, Pipeline Explorer, Lock Screen Simulator, and GitHub Issues
const REPO = "ithyaash3090/Voice-Authentication";

const PIPELINE_STAGES = [
  {
    title: "1. Windows 11 LogonUI Tile",
    file: "credential_provider/VoiceCredentialProvider.cpp",
    latency: "< 1 ms COM activation",
    description:
      "Registers as a V2 Windows Credential Provider (ICredentialProviderSetUserArray + ICredentialProviderCredential2) with CREDENTIAL_PROVIDER_NO_DEFAULT so Windows Hello Face, PIN, and Password stay active alongside the monochrome Fluent microphone tile."
  },
  {
    title: "2. Non-Blocking Named Pipe IPC",
    file: "credential_provider/NamedPipeClient.cpp -> \\\\.\\pipe\\VoiceAuthPipe",
    latency: "0.12 ms median connect",
    description:
      "Opens the pipe with FILE_FLAG_OVERLAPPED and marshals all UI updates safely onto LogonUI's STA thread via a hidden message-only window, ensuring tile switches never hang or crash Windows LogonUI."
  },
  {
    title: "3. Session 0 WASAPI Capture",
    file: "service/AudioSessionCapture.cs",
    latency: "16 kHz 16-bit Mono PCM",
    description:
      "Captures microphone streams under NT AUTHORITY\\LocalSystem before user desktop logon. Automatically selects active microphone array channels and resamples native 44.1/48 kHz frames into clean 16 kHz mono PCM."
  },
  {
    title: "4. Offline Local AI Verification",
    file: "scripts/service_auth_worker.py & core_engine/",
    latency: "~280 ms end-to-end CPU",
    description:
      "Runs WebRTC VAD trimming, utterance gain normalization, strict Vosk offline exact-phrase matching (>= 0.82), quantized ECAPA-TDNN multi-modulation template scoring, and spectral liveness anti-replay filtering."
  },
  {
    title: "5. Hardware DPAPI Vault",
    file: "service/CredentialVault.cs",
    latency: "LocalMachine CryptProtectData",
    description:
      "Retrieves encrypted Windows account secrets from service/vault.dat bound to local hardware entropy (MachineGuid, MachineName, OS version) strictly after biometric verification succeeds."
  },
  {
    title: "6. CredPack LSA Unlock",
    file: "credential_provider/VoiceCredential.cpp",
    latency: "CredPackAuthenticationBufferW",
    description:
      "Packages the verified credential with cross-process relative offsets via CredPackAuthenticationBufferW for Windows LSA, clears plaintext buffers immediately with SecureZeroMemory, and unlocks the desktop."
  }
];

const FALLBACK_OPEN_ISSUES = [
  { number: 134, title: "Issue 43: End-to-End Customer Flow QA (Website -> Installer -> GUI -> Lock Screen)", assignee: "rohitravi24" },
  { number: 135, title: "Issue 67: Session 0 Service WASAPI Fallback Sync With Tested User Microphone", assignee: "rohitravi24" },
  { number: 136, title: "Issue 69: Pre-Logon Lock Screen Status Telemetry & Latency Benchmark Harness", assignee: "rohitravi24" },
  { number: 137, title: "Issue 70: Offline Vosk Grammar Hint Mode for Strict Passphrase Precision", assignee: "rohitravi24" }
];

function initPipelineExplorer() {
  const buttons = document.querySelectorAll(".pipe-btn");
  const titleEl = document.getElementById("pipe-title");
  const metaEl = document.getElementById("pipe-meta");
  const descEl = document.getElementById("pipe-desc");
  if (!buttons.length || !titleEl || !metaEl || !descEl) return;

  function renderStage(index) {
    const stage = PIPELINE_STAGES[index];
    if (!stage) return;
    buttons.forEach((b, i) => b.classList.toggle("active", i === index));
    titleEl.textContent = stage.title;
    metaEl.textContent = `${stage.file} | ${stage.latency}`;
    descEl.textContent = stage.description;
  }

  buttons.forEach((btn, idx) => {
    btn.addEventListener("click", () => renderStage(idx));
  });
  renderStage(0);
}

function initLockScreenSimulator() {
  const statusEl = document.getElementById("sim-status");
  const simBtn = document.getElementById("sim-voice-btn");
  const optionBtns = document.querySelectorAll(".signin-option-btn");
  if (!statusEl || !simBtn) return;

  let timerIds = [];

  function clearTimers() {
    timerIds.forEach((id) => clearTimeout(id));
    timerIds = [];
  }

  function setStatus(text, mode) {
    statusEl.textContent = text;
    statusEl.className = "lock-status" + (mode ? " " + mode : "");
  }

  optionBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      clearTimers();
      optionBtns.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const mode = btn.dataset.mode;
      if (mode === "voice") {
        startVoiceDemo();
      } else if (mode === "face") {
        setStatus("Windows Hello Face active. Switch back to Microphone anytime.", "");
      } else if (mode === "pin") {
        setStatus("Windows Hello PIN ready. Voice runs as a coexisting Sign-in option.", "");
      } else {
        setStatus("Password fallback ready. 3 failed voice checks fall back safely to PIN/Password.", "");
      }
    });
  });

  function startVoiceDemo() {
    clearTimers();
    const eqEl = document.getElementById("hero-eq");
    if (eqEl) eqEl.classList.add("active");
    setStatus('MIC OPEN (2-tone chime) - Speak NOW: "hello welcome back"', "listening");
    timerIds.push(setTimeout(() => setStatus("Hearing voice... Keep speaking...", "listening"), 1100));
    timerIds.push(setTimeout(() => setStatus("Verifying exact phrase & multi-modulation voiceprint...", "listening"), 2200));
    timerIds.push(
      setTimeout(() => {
        if (eqEl) eqEl.classList.remove("active");
        setStatus("Voice verified! Unlocking Windows desktop via CredPack LSA...", "verified");
      }, 3200)
    );
  }

  simBtn.addEventListener("click", () => {
    optionBtns.forEach((b) => b.classList.toggle("active", b.dataset.mode === "voice"));
    startVoiceDemo();
  });
}

function initCopyButtons() {
  document.querySelectorAll(".copy-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const targetId = btn.getAttribute("data-copy-target");
      const target = document.getElementById(targetId);
      if (!target) return;
      try {
        await navigator.clipboard.writeText(target.textContent.trim());
        const old = btn.textContent;
        btn.textContent = "Copied";
        setTimeout(() => {
          btn.textContent = old;
        }, 1600);
      } catch (_) {
        btn.textContent = "Copy manually";
      }
    });
  });
}

async function fetchGitHubRepoStats() {
  const starsEl = document.getElementById("stat-stars");
  const forksEl = document.getElementById("stat-forks");
  const issuesEl = document.getElementById("stat-issues");
  if (!starsEl && !forksEl && !issuesEl) return;

  try {
    const res = await fetch(`https://api.github.com/repos/${REPO}`);
    if (res.ok) {
      const repo = await res.json();
      if (starsEl) starsEl.textContent = String(repo.stargazers_count ?? 0);
      if (forksEl) forksEl.textContent = String(repo.forks_count ?? 0);
      if (issuesEl) issuesEl.textContent = String(repo.open_issues_count ?? 0);
    }
  } catch (_) {
    // Keep '--' gracefully offline
  }
}

function applyAssetTargets({ exeUrl, exeName, zipUrl, zipName, shaUrl, releaseLabel, sizeLabel }) {
  const releaseTagEl = document.getElementById("release-version");
  const releaseSizeEl = document.getElementById("release-size");
  const primaryUrl = exeUrl || zipUrl;
  const primaryName = exeUrl ? (exeName || "VoiceAuth-Setup.exe") : (zipName || "VoiceAuth-Win11-Setup.zip");

  document.querySelectorAll('#download-exe-btn, [data-latest-asset="exe"]').forEach((btn) => {
    if (!primaryUrl) return;
    btn.href = primaryUrl;
    btn.setAttribute("download", primaryName);
    if (!exeUrl && zipUrl && btn.id === "download-exe-btn") {
      btn.textContent = "Download for Windows 11 (Portable ZIP)";
    }
  });

  document.querySelectorAll('#download-win11-btn, [data-latest-asset="zip"]').forEach((btn) => {
    if (!zipUrl) return;
    btn.href = zipUrl;
    btn.setAttribute("download", zipName || "VoiceAuth-Win11-Setup.zip");
  });

  document.querySelectorAll('#sha-link, [data-latest-asset="sha"]').forEach((shaLink) => {
    if (!shaUrl) return;
    shaLink.href = shaUrl;
    shaLink.setAttribute("download", "SHA256SUMS.txt");
  });

  if (releaseTagEl && releaseLabel) {
    releaseTagEl.textContent = releaseLabel;
  }
  if (releaseSizeEl && sizeLabel) {
    releaseSizeEl.textContent = sizeLabel;
  }
}

async function fetchGitHubReleaseAndIssues() {
  const isLocalHost = ["127.0.0.1", "localhost"].includes(window.location.hostname);

  if (isLocalHost) {
    try {
      const localRes = await fetch("/downloads/manifest.json");
      if (localRes.ok) {
        const manifest = await localRes.json();
        const exeUrl = manifest.exe ? manifest.exe.url : null;
        const zipUrl = manifest.zip ? manifest.zip.url : null;
        const shaUrl = manifest.sha ? manifest.sha.url : null;
        const activeAsset = manifest.exe || manifest.zip;
        const sizeLabel = activeAsset
          ? `${activeAsset.name} (${(activeAsset.size / (1024 * 1024)).toFixed(2)} MB) | Ready for Local Download`
          : "Local Package Ready";
        applyAssetTargets({
          exeUrl,
          exeName: manifest.exe ? manifest.exe.name : null,
          zipUrl,
          zipName: manifest.zip ? manifest.zip.name : null,
          shaUrl,
          releaseLabel: `Current Build: ${manifest.tag || "local-main"}`,
          sizeLabel,
        });
      }
    } catch (_) {
      // Continue to GitHub release fallback if running simple static server without /downloads/manifest.json
    }
  }

  const exeBtn = document.getElementById("download-exe-btn");
  const zipBtn = document.getElementById("download-win11-btn");

  if (!isLocalHost && (exeBtn || zipBtn)) {
    try {
      const res = await fetch(`https://api.github.com/repos/${REPO}/releases/latest`);
      if (res.ok) {
        const data = await res.json();
        const assets = data.assets || [];
        const exeAsset = assets.find((a) => /VoiceAuth-Setup\.exe$/i.test(a.name) || a.name.endsWith(".exe"));
        const zipAsset = assets.find((a) => a.name.endsWith(".zip"));
        const shaAsset = assets.find((a) => a.name === "SHA256SUMS.txt");
        const primaryAsset = exeAsset || zipAsset;
        applyAssetTargets({
          exeUrl: exeAsset ? exeAsset.browser_download_url : null,
          exeName: exeAsset ? exeAsset.name : null,
          zipUrl: zipAsset ? zipAsset.browser_download_url : null,
          zipName: zipAsset ? zipAsset.name : null,
          shaUrl: shaAsset ? shaAsset.browser_download_url : null,
          releaseLabel: data.tag_name ? `Current Release: ${data.tag_name}` : null,
          sizeLabel: primaryAsset
            ? `${primaryAsset.name} (${(primaryAsset.size / (1024 * 1024)).toFixed(2)} MB) | Windows 11 x64`
            : null,
        });
      }
    } catch (_) {
      // Keep direct /releases/latest/download/* fallback URLs offline
    }
  }

  const issueContainer = document.getElementById("open-issues-grid");
  if (!issueContainer) return;

  let issues = null;
  try {
    const res = await fetch(`https://api.github.com/repos/${REPO}/issues?state=open&per_page=8`);
    if (res.ok) {
      const live = await res.json();
      issues = live
        .filter((item) => !item.pull_request)
        .map((i) => ({
          number: i.number,
          title: i.title,
          assignee: i.assignee ? i.assignee.login : "open",
          url: i.html_url
        }));
    }
  } catch (_) {
    issues = FALLBACK_OPEN_ISSUES;
  }

  if (!issues || issues.length === 0) {
    issueContainer.innerHTML = `
      <div class="issue-card" style="grid-column: 1 / -1;">
        <div class="issue-card-meta">
          <span>Active Sprint Up to Date</span>
          <span>Open for Community Proposals</span>
        </div>
        <a href="https://github.com/${REPO}/issues/new/choose" target="_blank" rel="noopener noreferrer">
          No open backlog items right now — open a Feature Request or Bug Report on GitHub to contribute.
        </a>
      </div>
    `;
    return;
  }

  issueContainer.innerHTML = issues
    .map((issue) => {
      const url = issue.url || `https://github.com/${REPO}/issues/${issue.number}`;
      return `
        <div class="issue-card">
          <div class="issue-card-meta">
            <span>Issue #${issue.number}</span>
            <span>Assignee: @${issue.assignee}</span>
          </div>
          <a href="${url}" target="_blank" rel="noopener noreferrer">${issue.title}</a>
        </div>
      `;
    })
    .join("");
}

function initFaqAccordion() {
  document.querySelectorAll(".accordion-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const item = btn.closest(".accordion-item");
      if (!item) return;
      item.classList.toggle("open");
    });
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initPipelineExplorer();
  initLockScreenSimulator();
  initCopyButtons();
  initFaqAccordion();
  fetchGitHubRepoStats();
  fetchGitHubReleaseAndIssues();
});
