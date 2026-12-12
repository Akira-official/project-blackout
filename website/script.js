/* ==========================================================================
   PROJECT BLACKOUT — Official Web Portal Logic & Mobile Engine
   Theme: Vyoma Group Classic Signature Style (Warm Cream Light Mode)
   Author: VYOMA GROUP
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  initNavigation();
  initMobileDrawer();
  initMobileDocsToggle();
  initAnimatedFaq();
  initBlogFilter();
  initDownloadHandlers();
  initP2PCanvas();
  initSimulator();
  initWhyScenarios();
  initFaqTerminal();
  initDocsEngine();
});

// View Navigation & SPA Routing
function initNavigation() {
  const navLinks = document.querySelectorAll('.nav-link, .mobile-nav-link');
  const sections = document.querySelectorAll('.view-section');

  navLinks.forEach(link => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const targetView = link.getAttribute('data-view');

      document.querySelectorAll('.nav-link, .mobile-nav-link').forEach(l => {
        if (l.getAttribute('data-view') === targetView) {
          l.classList.add('active');
        } else {
          l.classList.remove('active');
        }
      });

      sections.forEach(sec => {
        if (sec.id === targetView) {
          sec.classList.add('active');
        } else {
          sec.classList.remove('active');
        }
      });

      closeMobileDrawer();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  });
}

function navigateToView(viewId) {
  const link = document.querySelector(`.nav-link[data-view="${viewId}"]`);
  if (link) link.click();
}

// Mobile Slide-out Drawer Navigation Logic
function initMobileDrawer() {
  const toggleBtn = document.getElementById('mobile-menu-toggle');
  const drawer = document.getElementById('mobile-drawer');

  if (!toggleBtn || !drawer) return;

  toggleBtn.addEventListener('click', () => {
    const isOpen = drawer.classList.contains('open');
    if (isOpen) {
      closeMobileDrawer();
    } else {
      drawer.classList.add('open');
    }
  });
}

function closeMobileDrawer() {
  const drawer = document.getElementById('mobile-drawer');
  if (drawer) {
    drawer.classList.remove('open');
  }
}

// Mobile Documentation Index Sidebar Toggle Logic
function initMobileDocsToggle() {
  const docsBtn = document.getElementById('mobile-docs-toggle-btn');
  const sidebar = document.getElementById('docs-sidebar-left');

  if (!docsBtn || !sidebar) return;

  docsBtn.addEventListener('click', () => {
    sidebar.classList.toggle('mobile-open');
  });
}

// Fluid Animated FAQ Accordion Logic
function initAnimatedFaq() {
  const faqItems = document.querySelectorAll('.faq-item-anim');

  faqItems.forEach(item => {
    const head = item.querySelector('.faq-head');
    if (!head) return;
    head.addEventListener('click', () => {
      const isOpen = item.classList.contains('open');

      faqItems.forEach(i => i.classList.remove('open'));
      if (!isOpen) {
        item.classList.add('open');
      }
    });
  });
}

// Blog Filter Logic
function initBlogFilter() {
  const filterBtns = document.querySelectorAll('.filter-btn');
  const blogCards = document.querySelectorAll('.blog-card');

  filterBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      filterBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');

      const filter = btn.getAttribute('data-filter');
      blogCards.forEach(card => {
        const category = card.getAttribute('data-category');
        if (filter === 'all' || category === filter) {
          card.style.display = 'flex';
        } else {
          card.style.display = 'none';
        }
      });
    });
  });
}

// Download Button Handlers
function initDownloadHandlers() {
  const apkBtn = document.getElementById('btn-download-apk');
  const exeBtn = document.getElementById('btn-download-exe');

  if (apkBtn) {
    apkBtn.addEventListener('click', () => {
      showToast("Downloading BLACKOUT Android APK (Direct Sideload)...");
      setTimeout(() => {
        window.location.href = "../android/app/release/app-release.apk";
      }, 500);
    });
  }

  if (exeBtn) {
    exeBtn.addEventListener('click', () => {
      showToast("Downloading BLACKOUT Receiver Windows Installer...");
      setTimeout(() => {
        window.location.href = "../installer/BLACKOUT-Setup-v1.0.0.exe";
      }, 500);
    });
  }
}

// Fixed Architecture Diagram Canvas (Mobile Responsive Scaling)
function initP2PCanvas() {
  const canvas = document.getElementById('p2p-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');

  function resize() {
    canvas.width = Math.max(300, canvas.parentElement.clientWidth - 40);
    canvas.height = window.innerWidth <= 600 ? 280 : 340;
  }
  resize();
  window.addEventListener('resize', resize);

  function getNodes() {
    const w = canvas.width;
    const h = canvas.height;
    const isSmall = w <= 480;

    return [
      { id: 'mobile', label: isSmall ? 'Mobile' : 'Mobile Seeder (APK)', x: w * 0.15, y: h * 0.5, color: '#E0562D', radius: isSmall ? 10 : 14 },
      { id: 'p2p', label: isSmall ? 'P2P' : 'P2P Local Swarm', x: w * 0.40, y: h * 0.5, color: '#141210', radius: isSmall ? 12 : 18 },
      { id: 'pc', label: isSmall ? 'PC' : 'PC Receiver', x: w * 0.65, y: h * 0.5, color: '#141210', radius: isSmall ? 12 : 16 },
      { id: 'yt', label: isSmall ? 'YT' : 'YouTube API', x: w * 0.88, y: h * 0.3, color: '#15803D', radius: isSmall ? 9 : 12 },
      { id: 'ig', label: isSmall ? 'IG' : 'Instagram API', x: w * 0.88, y: h * 0.7, color: '#15803D', radius: isSmall ? 9 : 12 }
    ];
  }

  const connections = [
    { from: 0, to: 1 },
    { from: 1, to: 2 },
    { from: 2, to: 3 },
    { from: 2, to: 4 }
  ];

  const packets = [];
  function spawnPacket() {
    const conn = connections[Math.floor(Math.random() * connections.length)];
    packets.push({
      conn: conn,
      progress: 0,
      speed: 0.008 + Math.random() * 0.006
    });
  }

  setInterval(spawnPacket, 650);

  function draw() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const nodes = getNodes();

    connections.forEach(c => {
      const n1 = nodes[c.from];
      const n2 = nodes[c.to];

      ctx.beginPath();
      ctx.moveTo(n1.x, n1.y);
      ctx.lineTo(n2.x, n2.y);
      ctx.strokeStyle = '#E7E2D7';
      ctx.lineWidth = 3;
      ctx.stroke();

      ctx.beginPath();
      ctx.setLineDash([5, 5]);
      ctx.moveTo(n1.x, n1.y);
      ctx.lineTo(n2.x, n2.y);
      ctx.strokeStyle = '#78716C';
      ctx.lineWidth = 1.5;
      ctx.stroke();
      ctx.setLineDash([]);
    });

    for (let i = packets.length - 1; i >= 0; i--) {
      const p = packets[i];
      p.progress += p.speed;

      const n1 = nodes[p.conn.from];
      const n2 = nodes[p.conn.to];

      const px = n1.x + (n2.x - n1.x) * p.progress;
      const py = n1.y + (n2.y - n1.y) * p.progress;

      ctx.beginPath();
      ctx.arc(px, py, canvas.width <= 480 ? 4 : 6, 0, Math.PI * 2);
      ctx.fillStyle = '#E0562D';
      ctx.fill();

      if (p.progress >= 1) {
        packets.splice(i, 1);
      }
    }

    nodes.forEach(n => {
      ctx.beginPath();
      ctx.arc(n.x, n.y, n.radius + 4, 0, Math.PI * 2);
      ctx.fillStyle = `${n.color}15`;
      ctx.strokeStyle = `${n.color}40`;
      ctx.lineWidth = 1.5;
      ctx.fill();
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(n.x, n.y, n.radius, 0, Math.PI * 2);
      ctx.fillStyle = n.color;
      ctx.fill();

      ctx.font = 'bold 11px "Plus Jakarta Sans", sans-serif';
      ctx.fillStyle = '#1C1917';
      ctx.textAlign = 'center';
      ctx.fillText(n.label, n.x, n.y - n.radius - 8);
    });

    requestAnimationFrame(draw);
  }

  draw();
}

// Interactive Network Simulator Logic
function initSimulator() {
  const btnBlackout = document.getElementById('sim-btn-blackout');
  const btnHotspot = document.getElementById('sim-btn-hotspot');
  const btnPublish = document.getElementById('sim-btn-publish');
  const logContainer = document.getElementById('sim-log-output');

  function addLog(msg) {
    if (!logContainer) return;
    const time = new Date().toLocaleTimeString();
    const entry = document.createElement('div');
    entry.innerHTML = `<span style="color: #78716C;">[${time}]</span> ${msg}`;
    logContainer.prepend(entry);
  }

  if (btnBlackout) {
    btnBlackout.addEventListener('click', () => {
      addLog("<span style='color:#E0562D;'>EMERGENCY EVENT: Cell Towers Disabled. Switched to Local Peer Discovery.</span>");
    });
  }

  if (btnHotspot) {
    btnHotspot.addEventListener('click', () => {
      addLog("<span style='color:#15803D;'>Hotspot Seeder Connected: Android -> Windows Receiver (18.4 MB/s LAN Speed).</span>");
    });
  }

  if (btnPublish) {
    btnPublish.addEventListener('click', () => {
      addLog("<span style='color:#1D4ED8;'>Social Publisher: Transcoded H.264 -> Published to YouTube & Instagram!</span>");
    });
  }
}

// Interactive Resilience Matrix Scenarios on Why Page
function initWhyScenarios() {
  const btnTower = document.getElementById('why-btn-tower');
  const btnStore = document.getElementById('why-btn-store');
  const btnPower = document.getElementById('why-btn-power');

  const titleElem = document.getElementById('why-res-title');
  const descElem = document.getElementById('why-res-desc');

  if (!titleElem || !descElem) return;

  if (btnTower) {
    btnTower.addEventListener('click', () => {
      titleElem.innerHTML = "<span style='color:#15803D;'>Scenario 1: ISP Cell Tower Blackout ➔ 100% OPERATIONAL</span>";
      descElem.innerHTML = "Standard cloud video apps crash instantly when 4G/5G towers are disabled. <strong>BLACKOUT</strong> switches seamlessly to Local Peer Discovery (LSD) over Wi-Fi hotspots, seeding content locally at 20+ MB/s directly to paired laptop stations.";
    });
  }

  if (btnStore) {
    btnStore.addEventListener('click', () => {
      titleElem.innerHTML = "<span style='color:#15803D;'>Scenario 2: App Store Delisting / Blockade ➔ 100% OPERATIONAL</span>";
      descElem.innerHTML = "Centralized app stores can ban or remove apps without warning. <strong>PROJECT BLACKOUT</strong> is distributed directly via signed Android APK sideloading — making store takedowns impossible.";
    });
  }

  if (btnPower) {
    btnPower.addEventListener('click', () => {
      titleElem.innerHTML = "<span style='color:#15803D;'>Scenario 3: Aggressive OEM Battery Kills ➔ 100% OPERATIONAL</span>";
      descElem.innerHTML = "Android OEM battery managers often kill background tasks. <strong>BLACKOUT</strong> uses explicit Android Foreground Services with persistent notification channels + Room Database resume state to survive process kills.";
    });
  }
}

// Live HMAC Cryptographic Token Inspector Terminal on FAQ Page
function initFaqTerminal() {
  const btnGen = document.getElementById('faq-btn-gen-token');
  const btnVerify = document.getElementById('faq-btn-verify-sig');
  const term = document.getElementById('faq-terminal-output');

  if (!term) return;

  let currentSecret = null;
  let currentExpiry = null;

  if (btnGen) {
    btnGen.addEventListener('click', () => {
      currentSecret = Array.from({length: 16}, () => Math.floor(Math.random()*16).toString(16)).join('');
      currentExpiry = new Date(Date.now() + 5 * 60 * 1000).toISOString();

      term.innerHTML = `
<span style="color:#10B981;">[QR PAIRING GENERATED]</span><br>
Single-Use Secret: <span style="color:#E0562D; font-weight:bold;">${currentSecret}</span><br>
Expiration Timestamp: ${currentExpiry} (Valid for 300 seconds)<br>
QR Payload URL: blackout://pair?secret=${currentSecret}&exp=300<br>
<span style="color:#64748B;">Ready for mobile camera QR scan. Saved into EncryptedSharedPreferences.</span>
      `;
    });
  }

  if (btnVerify) {
    btnVerify.addEventListener('click', () => {
      if (!currentSecret) {
        term.innerHTML = `<span style="color:#EF4444;">Please click 'Generate Single-Use QR Secret' first to generate a pair token!</span>`;
        return;
      }

      const timestamp = Math.floor(Date.now() / 1000);
      const fakeHmac = Array.from({length: 32}, () => Math.floor(Math.random()*16).toString(16)).join('');

      term.innerHTML = `
<span style="color:#3B82F6;">[DISPATCH SIGNATURE VALIDATION]</span><br>
Payload: { "job_id": "job_9918", "timestamp": ${timestamp} }<br>
Calculated HMAC-SHA256: <span style="color:#10B981; font-weight:bold;">${fakeHmac}</span><br>
<span style="color:#10B981;">Signature Verified against Android EncryptedSharedPreferences Secret!</span><br>
BitTorrent Swarm Seeding Dispatch Accepted.
      `;
    });
  }
}

// Technical Documentation Database (SVG Icons & Clean Formatting)
const docsContentDatabase = {
  "intro": `
    <div style="font-size: 0.85rem; color: var(--text-muted); margin-bottom: 1rem;">Docs > Getting Started > <span style="color: var(--text-heading); font-weight: 600;">Welcome to PROJECT BLACKOUT</span></div>
    <h1 style="font-family: var(--font-serif); font-size: clamp(2.2rem, 5vw, 3.25rem); font-weight: 400; color: var(--text-heading); margin-bottom: 0.75rem;">Welcome to PROJECT BLACKOUT</h1>
    <p style="font-size: 1.1rem; color: var(--text-body); line-height: 1.7; margin-bottom: 2rem;">
      <strong>PROJECT BLACKOUT</strong> is an offline-first P2P video transport and zero-touch social publishing platform engineered by <strong>VYOMA GROUP</strong>.
    </p>
  `,
  "p2p-engine": `
    <div style="font-size: 0.85rem; color: var(--text-muted); margin-bottom: 1rem;">Docs > Core Architecture > <span style="color: var(--text-heading); font-weight: 600;">Android Seeding Engine</span></div>
    <h1 style="font-family: var(--font-serif); font-size: clamp(2.2rem, 5vw, 3.25rem); font-weight: 400; color: var(--text-heading); margin-bottom: 0.75rem;">Android Seeding Engine Architecture</h1>
    <p style="font-size: 1.1rem; color: var(--text-body); line-height: 1.7; margin-bottom: 2rem;">
      The Android client seeds torrent files via <code>SeedingService</code> running as an explicit Android Foreground Service.
    </p>
  `
};

function initDocsEngine() {
  const treeLinks = document.querySelectorAll('.docs-tree-link');
  const contentPanel = document.getElementById('docs-main-content');
  const sidebar = document.getElementById('docs-sidebar-left');

  if (!contentPanel) return;

  treeLinks.forEach(link => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const docKey = link.getAttribute('data-doc');

      treeLinks.forEach(l => l.classList.remove('active'));
      link.classList.add('active');

      if (sidebar) sidebar.classList.remove('mobile-open');

      if (docsContentDatabase[docKey]) {
        contentPanel.innerHTML = docsContentDatabase[docKey];
      }
    });
  });
}

// Toast Notification
function showToast(message) {
  let toast = document.getElementById('toast-notification');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'toast-notification';
    toast.style.cssText = `
      position: fixed;
      bottom: 2rem;
      right: 1.5rem;
      left: 1.5rem;
      max-width: 400px;
      margin: 0 auto;
      background: #141210;
      border: 1px solid #E0562D;
      color: #F9F6F0;
      padding: 1rem 1.5rem;
      border-radius: 999px;
      font-weight: 600;
      font-size: 0.9rem;
      box-shadow: 0 15px 40px rgba(0,0,0,0.25);
      z-index: 10000;
      transition: all 0.4s ease;
      transform: translateY(100px);
      opacity: 0;
      text-align: center;
    `;
    document.body.appendChild(toast);
  }

  toast.textContent = message;
  toast.style.transform = 'translateY(0)';
  toast.style.opacity = '1';

  setTimeout(() => {
    toast.style.transform = 'translateY(100px)';
    toast.style.opacity = '0';
  }, 4000);
}
