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

const RELEASE_NOTES_DATA = {
  "v3.0.0": {
    title: "v3.0.0 (Latest)",
    badge: "Latest Recommended",
    highlights: [
      "Standalone GUI installer (VoiceAuth-Setup.exe) and clean portable archive (VoiceAuth-Win11-Setup.zip) with SHA256SUMS.txt.",
      "Fixed 0.60 speaker verification threshold (sensitivity mode dropdown removed) alongside strict >= 0.82 exact passphrase matching.",
      "Windows 11 Lock Screen enlarged 128x128 RGBA PNG microphone tile icon via ICredentialProviderCredential3::GetBitmapBufferValue with transparent background.",
      "Mandatory 2-second mic VU pre-test, one-click Auto-Detect Mic, multi-modulation 5-6 take enrollment, and in-app Repair & Settings updater.",
      "Protected main branch governance with @ithyaash3090 and @rohitravi24 as designated Co-Owners in .github/CODEOWNERS."
    ],
    exeUrl: "https://github.com/ithyaash3090/Voice-Authentication/releases/download/v3.0.0/VoiceAuth-Setup.exe",
    zipUrl: "https://github.com/ithyaash3090/Voice-Authentication/releases/download/v3.0.0/VoiceAuth-Win11-Setup.zip",
    shaUrl: "https://github.com/ithyaash3090/Voice-Authentication/releases/download/v3.0.0/SHA256SUMS.txt",
    ghUrl: "https://github.com/ithyaash3090/Voice-Authentication/releases/tag/v3.0.0"
  },
  "v2.0.1": {
    title: "v2.0.1 (Previous Stable)",
    badge: "Previous Stable",
    highlights: [
      "Standalone VoiceAuth-Setup.exe installer and portable VoiceAuth-Win11-Setup.zip with updated SHA256SUMS.txt.",
      "Monochrome white microphone tile icon rendered in 32-bit BGRA for Windows 11 Sign-in options.",
      "Official download website, customer guide, and contributor portal under docs/.",
      "Eliminated MSYS2 nul artifact issue from credential_provider/Makefile clean target.",
      "Automated Windows 11 CI build and release packaging workflow with SHA256SUMS.txt."
    ],
    exeUrl: "https://github.com/ithyaash3090/Voice-Authentication/releases/download/v2.0.1/VoiceAuth-Setup.exe",
    zipUrl: "https://github.com/ithyaash3090/Voice-Authentication/releases/download/v2.0.1/VoiceAuth-Win11-Setup.zip",
    shaUrl: "https://github.com/ithyaash3090/Voice-Authentication/releases/download/v2.0.1/SHA256SUMS.txt",
    ghUrl: "https://github.com/ithyaash3090/Voice-Authentication/releases/tag/v2.0.1"
  },
  "v2.0.0": {
    title: "v2.0.0 (Initial Win11)",
    badge: "Initial Win11 Release",
    highlights: [
      "Offline dual-factor biometric engine: WebRTC VAD, Vosk speech recognizer, ECAPA-TDNN speaker verifier, and spectral liveness filter.",
      "LocalSystem Windows background daemon (VoiceAuthService.exe) with Session 0 WASAPI capture and hardware-bound DPAPI vault.",
      "Native C++ V2 Credential Provider (VoiceCredentialProvider.dll) coexisting with Windows Hello Face, PIN, and Password.",
      "Desktop enrollment wizard with cross-take consistency checks."
    ],
    zipUrl: "https://github.com/ithyaash3090/Voice-Authentication/releases/download/v2.0.0/VoiceAuth-Win11-Setup.zip",
    shaUrl: "https://github.com/ithyaash3090/Voice-Authentication/releases/download/v2.0.0/SHA256SUMS.txt",
    ghUrl: "https://github.com/ithyaash3090/Voice-Authentication/releases/tag/v2.0.0"
  }
};

function showToast(msg) {
  const toast = document.getElementById("portal-toast");
  if (!toast) return;
  toast.textContent = msg;
  toast.classList.add("show");
  clearTimeout(toast._tid);
  toast._tid = setTimeout(() => toast.classList.remove("show"), 2600);
}

function initVoiceAuraBackground() {
  let canvas = document.getElementById("voice-aura-canvas");
  if (!canvas) {
    canvas = document.createElement("canvas");
    canvas.id = "voice-aura-canvas";
    canvas.className = "site-aura-canvas";
    canvas.setAttribute("aria-hidden", "true");
    document.body.prepend(canvas);
  }
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  let width = 0;
  let height = 0;
  let dpr = 1;
  let tick = 0;

  // Deterministic 192-dim speaker embedding constellation particles across the full website
  const nodes = Array.from({ length: 42 }, (_, idx) => {
    const seed = (idx + 1) * 1.6180339;
    return {
      x: ((seed * 37.3) % 1),
      y: ((seed * 73.7) % 1),
      vx: ((idx % 2 === 0 ? 1 : -1) * (0.00018 + (idx % 5) * 0.00004)),
      vy: ((idx % 3 === 0 ? -1 : 1) * (0.00014 + (idx % 4) * 0.00003)),
      radius: 1.5 + (idx % 3) * 0.85,
      hue: idx % 3 === 0 ? "94, 230, 156" : idx % 3 === 1 ? "76, 194, 255" : "129, 140, 248"
    };
  });

  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  resize();
  window.addEventListener("resize", resize);

  function draw() {
    ctx.clearRect(0, 0, width, height);
    tick += 0.012;
    const isLight = document.documentElement.dataset.theme === "light";

    // 1. Concentric Voiceprint Harmonic Orbits pulsing subtly behind the viewport
    const focusX = width * 0.68;
    const focusY = Math.min(height * 0.36, 320);
    for (let ring = 0; ring < 5; ring++) {
      const baseR = 90 + ring * 78 + ((tick * 24 + ring * 38) % 78);
      const fade = Math.max(0.03, (isLight ? 0.16 : 0.14) - (baseR / 560) * 0.11);
      ctx.beginPath();
      for (let a = 0; a <= Math.PI * 2 + 0.12; a += 0.1) {
        const mod = Math.sin(a * (4 + (ring % 3)) + tick * (1.2 + ring * 0.25)) * (8 + ring * 2.5);
        const rx = focusX + Math.cos(a) * (baseR + mod) * 1.15;
        const ry = focusY + Math.sin(a) * (baseR + mod) * 0.72;
        if (a === 0) ctx.moveTo(rx, ry);
        else ctx.lineTo(rx, ry);
      }
      if (isLight) {
        ctx.strokeStyle = ring % 2 === 0 ? `rgba(11, 110, 138, ${fade.toFixed(3)})` : `rgba(201, 120, 28, ${fade.toFixed(3)})`;
      } else {
        ctx.strokeStyle = ring % 2 === 0 ? `rgba(76, 194, 255, ${fade.toFixed(3)})` : `rgba(94, 230, 156, ${fade.toFixed(3)})`;
      }
      ctx.lineWidth = 1.15;
      ctx.stroke();
    }

    // 2. Gentle full-viewport biometric constellation links + nodes
    for (let i = 0; i < nodes.length; i++) {
      const n = nodes[i];
      n.x = (n.x + n.vx + 1) % 1;
      n.y = (n.y + n.vy + 1) % 1;
    }

    const maxDist = 175;
    for (let i = 0; i < nodes.length; i++) {
      const a = nodes[i];
      const ax = a.x * width;
      const ay = a.y * height;
      for (let j = i + 1; j < nodes.length; j++) {
        const b = nodes[j];
        const bx = b.x * width;
        const by = b.y * height;
        const dist = Math.hypot(ax - bx, ay - by);
        if (dist < maxDist) {
          const alpha = (1 - dist / maxDist) * (isLight ? 0.14 : 0.16);
          ctx.beginPath();
          ctx.moveTo(ax, ay);
          ctx.lineTo(bx, by);
          ctx.strokeStyle = isLight ? `rgba(11, 110, 138, ${alpha.toFixed(3)})` : `rgba(108, 224, 255, ${alpha.toFixed(3)})`;
          ctx.lineWidth = 0.85;
          ctx.stroke();
        }
      }
      ctx.beginPath();
      ctx.arc(ax, ay, a.radius, 0, Math.PI * 2);
      const lightHue = i % 3 === 0 ? "22, 156, 101" : i % 3 === 1 ? "11, 110, 138" : "201, 120, 28";
      ctx.fillStyle = isLight ? `rgba(${lightHue}, 0.45)` : `rgba(${a.hue}, 0.52)`;
      ctx.fill();
    }

    requestAnimationFrame(draw);
  }

  requestAnimationFrame(draw);
}

function initInfiniteHeroTelemetry() {
  const pill = document.getElementById("hero-live-stage");
  if (!pill) return;
  const stages = [
    "16 kHz WASAPI Active",
    "Vosk Phrase >= 0.82 Gate",
    "ECAPA-TDNN >= 0.60 Match",
    "Spectral Liveness Validated",
    "CredPack LSA Ready"
  ];
  let idx = 0;
  setInterval(() => {
    idx = (idx + 1) % stages.length;
    pill.textContent = stages[idx];
  }, 2000);
}

function initLockScreenSimulator() {
  const statusEl = document.getElementById("sim-status");
  const simBtn = document.getElementById("sim-voice-btn");
  const loopBadge = document.getElementById("sim-loop-badge");
  const optionBtns = document.querySelectorAll(".signin-option-btn");
  if (!statusEl || !simBtn) return;

  let timerIds = [];
  let autoLoopTimer = null;

  function clearTimers() {
    timerIds.forEach((id) => clearTimeout(id));
    timerIds = [];
    if (autoLoopTimer) {
      clearTimeout(autoLoopTimer);
      autoLoopTimer = null;
    }
  }

  function setStatus(text, mode) {
    statusEl.textContent = text;
    statusEl.className = "lock-status" + (mode ? " " + mode : "");
  }

  function runVoiceSequence(fromAutoLoop) {
    clearTimers();
    optionBtns.forEach((b) => b.classList.toggle("active", b.dataset.mode === "voice"));
    if (loopBadge) loopBadge.textContent = fromAutoLoop ? "Live Loop" : "Interactive";
    const eqEl = document.getElementById("hero-eq");
    if (eqEl) eqEl.classList.add("active");
    setStatus('MIC OPEN - Speak NOW: "hello welcome back"', "listening");
    timerIds.push(setTimeout(() => setStatus("Vosk Phrase Matched (0.94 >= 0.82)...", "listening"), 1300));
    timerIds.push(setTimeout(() => setStatus("ECAPA-TDNN Score 0.69 >= 0.60 Threshold", "listening"), 2600));
    timerIds.push(
      setTimeout(() => {
        if (eqEl) eqEl.classList.remove("active");
        setStatus("Voice verified! Unlocking Windows via CredPack LSA...", "verified");
        autoLoopTimer = setTimeout(() => runVoiceSequence(true), 3000);
      }, 3900)
    );
  }

  optionBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      clearTimers();
      optionBtns.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      if (loopBadge) loopBadge.textContent = "Interactive";
      const mode = btn.dataset.mode;
      if (mode === "voice") {
        runVoiceSequence(false);
      } else {
        if (mode === "face") {
          setStatus("Windows Hello Face active. Switch back to Microphone anytime.", "");
        } else if (mode === "pin") {
          setStatus("Windows Hello PIN ready. Voice runs as a coexisting Sign-in option.", "");
        } else {
          setStatus("Password fallback ready. 3 failed voice checks fall back safely to PIN/Password.", "");
        }
        autoLoopTimer = setTimeout(() => runVoiceSequence(true), 5500);
      }
    });
  });

  simBtn.addEventListener("click", () => runVoiceSequence(false));

  // Start infinite G-Helper-style live lock screen loop immediately on load
  runVoiceSequence(true);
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
        const resolvedUrls = manifest.versions || {};
        document.querySelectorAll('[data-version-asset]').forEach((el) => {
          const spec = (el.getAttribute("data-version-asset") || "").split(":");
          const ver = spec[0];
          const kind = spec[1];
          const asset = resolvedUrls[ver] && resolvedUrls[ver][kind];
          if (asset && asset.url) {
            el.href = asset.url;
          }
        });
        if (manifest.versions) {
          Object.keys(manifest.versions).forEach((v) => {
            if (RELEASE_NOTES_DATA[v]) {
              if (manifest.versions[v].exe) RELEASE_NOTES_DATA[v].exeUrl = manifest.versions[v].exe.url;
              if (manifest.versions[v].zip) RELEASE_NOTES_DATA[v].zipUrl = manifest.versions[v].zip.url;
              if (manifest.versions[v].sha) RELEASE_NOTES_DATA[v].shaUrl = manifest.versions[v].sha.url;
            }
          });
        }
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

function initPortalModalsAndActions() {
  const modal = document.getElementById("portal-modal");
  const titleEl = document.getElementById("portal-modal-title");
  const bodyEl = document.getElementById("portal-modal-body");
  const footEl = document.getElementById("portal-modal-foot");
  const closeBtn = document.getElementById("portal-modal-close");

  function closeModal() {
    if (modal) modal.classList.remove("open");
  }

  function openModal(title, bodyHtml, footHtml) {
    if (!modal || !titleEl || !bodyEl || !footEl) return;
    titleEl.textContent = title;
    bodyEl.innerHTML = bodyHtml;
    footEl.innerHTML = footHtml;
    modal.classList.add("open");
  }

  if (closeBtn) closeBtn.addEventListener("click", closeModal);
  if (modal) {
    modal.addEventListener("click", (e) => {
      if (e.target === modal) closeModal();
    });
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeModal();
  });

  document.querySelectorAll("[data-release-notes]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const ver = btn.getAttribute("data-release-notes");
      const rel = RELEASE_NOTES_DATA[ver];
      if (!rel) return;
      const items = rel.highlights.map((h) => `<li>${h}</li>`).join("");
      const primaryUrl = rel.exeUrl || rel.zipUrl;
      const primaryLabel = rel.exeUrl ? `Download ${ver} Setup (.exe)` : `Download ${ver} (.zip)`;
      const primaryDownload = rel.exeUrl ? `VoiceAuth-Setup-${ver}.exe` : `VoiceAuth-Win11-Setup-${ver}.zip`;
      const bodyHtml = `
        <p style="margin-bottom:10px;"><strong>Status:</strong> ${rel.badge}</p>
        <p style="margin-bottom:6px; font-weight:650;">What changed in ${ver}:</p>
        <ul>${items}</ul>
        <p style="font-size:0.84rem; color:var(--muted);">Verify downloads against <strong>SHA256SUMS.txt</strong> after downloading.</p>
      `;
      const footHtml = `
        <a class="btn btn-secondary btn-sm" href="${rel.shaUrl}" download="SHA256SUMS-${ver}.txt">Download SHA256SUMS.txt</a>
        ${rel.exeUrl && rel.zipUrl ? `<a class="btn btn-secondary btn-sm" href="${rel.zipUrl}" download="VoiceAuth-Win11-Setup-${ver}.zip">Portable ZIP</a>` : ""}
        <a class="btn btn-primary btn-sm" href="${primaryUrl}" download="${primaryDownload}">${primaryLabel}</a>
      `;
      openModal(`Release Notes — ${rel.title}`, bodyHtml, footHtml);
    });
  });

  document.querySelectorAll("[data-doc-modal]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const key = btn.getAttribute("data-doc-modal");
      if (key === "BRANCH_CONTRIBUTE") {
        openModal(
          "Branch-Only Contribution Policy",
          `<p style="margin-bottom:10px;">Direct pushes to <strong>main</strong> are blocked for everyone (including admins). Create a branch, run tests, and open a Pull Request for Co-Owner approval (<strong>@ithyaash3090</strong> or <strong>@rohitravi24</strong>).</p>
           <pre>git checkout -b feat/your-change
python -m unittest discover -s enrollment_app -p "test_*.py"
git commit -am "feat: describe change"
git push -u origin feat/your-change</pre>`,
          `<button class="btn btn-primary btn-sm" type="button" id="copy-branch-cmd-btn">Copy Branch Command</button>`
        );
        const cp = document.getElementById("copy-branch-cmd-btn");
        if (cp) {
          cp.addEventListener("click", async () => {
            try {
              await navigator.clipboard.writeText("git checkout -b feat/your-change");
              showToast("Copied branch command!");
            } catch (_) {
              showToast("Select and copy command manually.");
            }
          });
        }
        return;
      }

      let content = "";
      try {
        const res = await fetch(`/api/docs/${encodeURIComponent(key)}`);
        if (res.ok) content = await res.text();
      } catch (_) {}

      if (!content) {
        if (key === "CODEOWNERS") {
          content = "# Repository Co-Owners\n* @ithyaash3090 @rohitravi24\n";
        } else if (key === "CONTRIBUTING.md") {
          content = "Direct pushes to main are blocked for all accounts. Create a feature branch and open a Pull Request approved by @ithyaash3090 or @rohitravi24.";
        } else {
          content = "100% offline processing. Credentials stored only inside hardware-bound Windows DPAPI vault (service/vault.dat).";
        }
      }
      const escaped = content.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
      openModal(key, `<pre>${escaped}</pre>`, `<button class="btn btn-secondary btn-sm" type="button" id="modal-done-btn">Done</button>`);
      const doneBtn = document.getElementById("modal-done-btn");
      if (doneBtn) doneBtn.addEventListener("click", closeModal);
    });
  });

  document.querySelectorAll('a[download]').forEach((link) => {
    link.addEventListener("click", () => {
      const name = link.getAttribute("download") || "package";
      showToast(`Starting download: ${name}`);
    });
  });
}

function applyTheme(theme) {
  const mode = theme === "light" ? "light" : "dark";
  document.documentElement.dataset.theme = mode;
  try {
    localStorage.setItem("voiceauth-theme", mode);
  } catch (_) {}

  const btn = document.getElementById("lantern-theme-btn");
  if (!btn) return;
  const isLight = mode === "light";
  btn.setAttribute("aria-pressed", String(isLight));
  btn.title = isLight ? "Pull lantern for Dark Mode" : "Pull lantern for Light Mode";
  const tag = btn.querySelector(".lantern-tag");
  if (tag) tag.textContent = isLight ? "Light" : "Dark";
  const glass = btn.querySelector(".lantern-glow-core");
  if (glass) glass.setAttribute("fill", isLight ? "#fbbf24" : "#38bdf8");
  const bulb = btn.querySelector(".lantern-bulb-halo");
  if (bulb) bulb.setAttribute("fill", isLight ? "rgba(251, 191, 36, 0.42)" : "rgba(56, 189, 248, 0.28)");
}

function initLanternThemeToggle() {
  let saved = "dark";
  try {
    saved = localStorage.getItem("voiceauth-theme") || "dark";
  } catch (_) {}

  if (!document.getElementById("lantern-theme-btn")) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "lantern-theme-btn";
    btn.className = "lantern-pull-btn";
    btn.setAttribute("aria-label", "Pull hanging lantern to switch Light or Dark mode");
    btn.innerHTML = `
      <svg class="lantern-cord" width="48" height="128" viewBox="0 0 48 128" fill="none" aria-hidden="true">
        <line x1="24" y1="0" x2="24" y2="33" stroke="#94a3b8" stroke-width="2" stroke-linecap="round"/>
        <rect x="17" y="32" width="14" height="4" rx="2" fill="#64748b"/>
        <circle class="lantern-bulb-halo" cx="24" cy="47" r="15" fill="rgba(56, 189, 248, 0.28)"/>
        <g class="lantern-glass">
          <path d="M16 36h16l3 10-3 12H16l-3-12 3-10z" fill="#1e293b" stroke="#94a3b8" stroke-width="1.8"/>
          <path class="lantern-glow-core" d="M18 38h12l2 8-2 9H18l-2-9 2-8z" fill="#38bdf8"/>
          <line x1="24" y1="36" x2="24" y2="58" stroke="rgba(15,23,42,0.45)" stroke-width="1.4"/>
        </g>
        <g class="lantern-thread-group">
          <path id="lantern-thread-path" d="M 24 58 Q 22 85 24 112" stroke="#94a3b8" stroke-width="1.9" stroke-linecap="round" fill="none"/>
          <circle id="lantern-thread-bead" cx="24" cy="114" r="4.2" fill="#cbd5e1" stroke="#64748b" stroke-width="1.4"/>
          <path id="lantern-thread-tassel" d="M 24 118 L 21.5 125 M 24 118 L 24 126 M 24 118 L 26.5 125" stroke="#94a3b8" stroke-width="1.3" stroke-linecap="round"/>
        </g>
      </svg>
      <span class="lantern-tag">Dark</span>
    `;
    document.body.appendChild(btn);

    const threadPath = btn.querySelector("#lantern-thread-path");
    const threadBead = btn.querySelector("#lantern-thread-bead");
    const threadTassel = btn.querySelector("#lantern-thread-tassel");
    let startX = null;
    let startY = null;
    let dragged = false;

    function resetThreadGeometry() {
      if (threadPath) threadPath.setAttribute("d", "M 24 58 Q 22 85 24 112");
      if (threadBead) {
        threadBead.setAttribute("cx", "24");
        threadBead.setAttribute("cy", "114");
      }
      if (threadTassel) threadTassel.setAttribute("d", "M 24 118 L 21.5 125 M 24 118 L 24 126 M 24 118 L 26.5 125");
    }

    btn.addEventListener("pointerdown", (e) => {
      startX = e.clientX;
      startY = e.clientY;
      dragged = false;
      btn.setPointerCapture(e.pointerId);
    });

    btn.addEventListener("pointermove", (e) => {
      if (startY === null || startX === null) return;
      const dy = Math.max(0, Math.min(40, e.clientY - startY));
      const dx = Math.max(-16, Math.min(16, e.clientX - startX));
      if (dy > 5 || Math.abs(dx) > 5) dragged = true;
      btn.style.transform = `translateY(${(dy * 0.45).toFixed(1)}px) rotate(${(-dx * 0.45).toFixed(2)}deg)`;
      const endX = 24 + dx * 0.4;
      const endY = 112 + dy * 0.55;
      const ctrlX = 24 - dx * 0.6;
      const ctrlY = 58 + (endY - 58) * 0.52;
      if (threadPath) threadPath.setAttribute("d", `M 24 58 Q ${ctrlX.toFixed(1)} ${ctrlY.toFixed(1)} ${endX.toFixed(1)} ${endY.toFixed(1)}`);
      if (threadBead) {
        threadBead.setAttribute("cx", endX.toFixed(1));
        threadBead.setAttribute("cy", (endY + 2).toFixed(1));
      }
      if (threadTassel) {
        const ty = endY + 6;
        threadTassel.setAttribute("d", `M ${endX.toFixed(1)} ${ty.toFixed(1)} L ${(endX - 2.5).toFixed(1)} ${(ty + 7).toFixed(1)} M ${endX.toFixed(1)} ${ty.toFixed(1)} L ${endX.toFixed(1)} ${(ty + 8).toFixed(1)} M ${endX.toFixed(1)} ${ty.toFixed(1)} L ${(endX + 2.5).toFixed(1)} ${(ty + 7).toFixed(1)}`);
      }
    });

    function releasePull(e) {
      if (startY === null) return;
      const dy = Math.max(0, e.clientY - startY);
      startX = null;
      startY = null;
      btn.style.transform = "";
      resetThreadGeometry();
      if (!dragged || dy >= 10) {
        triggerToggle();
      }
    }

    btn.addEventListener("pointerup", releasePull);
    btn.addEventListener("pointercancel", () => {
      startX = null;
      startY = null;
      btn.style.transform = "";
      resetThreadGeometry();
    });
    btn.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        triggerToggle();
      }
    });

    function triggerToggle() {
      btn.classList.remove("pulling");
      void btn.offsetWidth;
      btn.classList.add("pulling");
      const cur = document.documentElement.dataset.theme === "light" ? "light" : "dark";
      const next = cur === "light" ? "dark" : "light";
      applyTheme(next);
      showToast(next === "light" ? "Lantern pulled: Light Mode active" : "Lantern pulled: Dark Mode active");
    }
  }

  applyTheme(saved);
}

document.addEventListener("DOMContentLoaded", () => {
  initLanternThemeToggle();
  initVoiceAuraBackground();
  initPipelineExplorer();
  initInfiniteHeroTelemetry();
  initLockScreenSimulator();
  initCopyButtons();
  initFaqAccordion();
  initPortalModalsAndActions();
  fetchGitHubRepoStats();
  fetchGitHubReleaseAndIssues();
});
