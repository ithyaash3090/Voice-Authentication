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
    setStatus('MIC OPEN (2-tone chime) - Speak NOW: "hello welcome back"', "listening");
    timerIds.push(setTimeout(() => setStatus("Hearing voice... Keep speaking...", "listening"), 1100));
    timerIds.push(setTimeout(() => setStatus("Verifying exact phrase & multi-modulation voiceprint...", "listening"), 2200));
    timerIds.push(setTimeout(() => setStatus("Voice verified! Unlocking Windows desktop via CredPack LSA...", "verified"), 3200));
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

async function fetchGitHubReleaseAndIssues() {
  const releaseTagEl = document.getElementById("release-version");
  const releaseSizeEl = document.getElementById("release-size");
  const exeBtn = document.getElementById("download-exe-btn");
  const zipBtn = document.getElementById("download-win11-btn");
  const shaLink = document.getElementById("sha-link");

  if (releaseTagEl && (exeBtn || zipBtn)) {
    try {
      const res = await fetch(`https://api.github.com/repos/${REPO}/releases/latest`);
      if (res.ok) {
        const data = await res.json();
        const assets = data.assets || [];
        if (data.tag_name) {
          releaseTagEl.textContent = `Current Release: ${data.tag_name}`;
        }
        const exeAsset = assets.find((a) => /VoiceAuth-Setup\.exe$/i.test(a.name) || a.name.endsWith(".exe"));
        const zipAsset = assets.find((a) => a.name.endsWith(".zip"));
        const shaAsset = assets.find((a) => a.name === "SHA256SUMS.txt");

        if (exeAsset && exeBtn) {
          exeBtn.href = exeAsset.browser_download_url;
          exeBtn.setAttribute("download", exeAsset.name);
        }
        if (zipAsset && zipBtn) {
          zipBtn.href = zipAsset.browser_download_url;
          zipBtn.setAttribute("download", zipAsset.name);
        }
        const primaryAsset = exeAsset || zipAsset;
        if (primaryAsset && releaseSizeEl) {
          const mb = (primaryAsset.size / (1024 * 1024)).toFixed(2);
          releaseSizeEl.textContent = `${primaryAsset.name} (${mb} MB) | Windows 11 x64`;
        }
        if (shaAsset && shaLink) {
          shaLink.href = shaAsset.browser_download_url;
          shaLink.setAttribute("download", "SHA256SUMS.txt");
        }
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

document.addEventListener("DOMContentLoaded", () => {
  initPipelineExplorer();
  initLockScreenSimulator();
  initCopyButtons();
  fetchGitHubRepoStats();
  fetchGitHubReleaseAndIssues();
});
