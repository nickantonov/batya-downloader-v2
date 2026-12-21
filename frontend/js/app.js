const API = '';
let currentInfo = null;
let currentTab = 'video';
let evtSource = null;
let currentPage = 'home';
let allTasks = [];
let currentQueueFilter = 'all';

// ── Init ──────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
  await loadHome();
  loadSettings();
  renderPopularServices();
  renderAudioServices();
  renderPlatformIcons();
  connectSSE();
  checkQueue();
  checkVersion();

  if (window.pywebview?.api) {
    initTitleBar();
    initAutoPaste();
  } else {
    window.addEventListener('pywebviewready', () => {
      initTitleBar();
      initAutoPaste();
    });
  }

  document.getElementById('urlInput').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') analyzeUrl();
  });
  document.getElementById('urlInput').addEventListener('input', () => {
    scheduleAutoAnalyze();
  });
  document.getElementById('outputDir').addEventListener('change', (e) => {
    saveOutputDir(e.target.value.trim());
  });
  document.getElementById('settingsOutputDir').addEventListener('change', () => {
    saveSettings();
  });
});

async function loadHome() {
  try {
    const r = await fetch(`${API}/api/home`);
    const d = await r.json();
    document.getElementById('outputDir').value = d.downloads || '';
  } catch {
    document.getElementById('outputDir').value = 'C:\\Users\\User\\Downloads';
  }
  const cfg = JSON.parse(localStorage.getItem('batya_config') || '{}');
  if (cfg.output_dir) document.getElementById('outputDir').value = cfg.output_dir;
  document.getElementById('qualitySelect').value = cfg.quality || '1080p';
}

// ── Navigation ────────────────────────────────────────────────────────────
function navigateTo(page) {
  currentPage = page;
  document.querySelectorAll('.nav-item').forEach(n => n.classList.toggle('active', n.dataset.page === page));
  ['home', 'queue', 'history', 'settings'].forEach(p => {
    const el = document.getElementById('page-' + p);
    if (el) el.classList.toggle('hidden', p !== page);
  });
  if (page === 'queue') renderQueuePage();
  if (page === 'history') renderHistoryPage();
  if (page === 'settings') loadSettingsPage();
}

// ── SSE ───────────────────────────────────────────────────────────────────
function connectSSE() {
  if (evtSource) { evtSource.close(); }
  evtSource = new EventSource(`${API}/api/events`);
  evtSource.onmessage = (e) => {
    try {
      const msg = JSON.parse(e.data);
      if (msg.type === 'progress') { updateTask(msg.task); }
      else if (msg.type === 'done') { updateTask(msg.task); const cfg = JSON.parse(localStorage.getItem('batya_config') || '{}'); if (cfg.auto_open !== false && msg.task.output_dir) openFile(msg.task.output_dir); if (currentPage === 'history') renderHistoryPage(); }
      else if (msg.type === 'error') { handleTaskError(msg); }
      else if (msg.type === 'heal_status') { handleHealStatus(msg); }
    } catch {}
  };
  evtSource.onerror = () => { evtSource.close(); setTimeout(connectSSE, 3000); };
}

// ── Popular Services ──────────────────────────────────────────────────────
function renderPopularServices() {
  const el = document.getElementById('popularServices');
  const services = [
    { name: 'YouTube', color: '#FF0000', icon: '<svg viewBox="0 0 24 24" class="w-3.5 h-3.5 fill-current"><path d="M23.5 6.2a3 3 0 00-2.1-2.1C19.5 3.5 12 3.5 12 3.5s-7.5 0-9.4.6A3 3 0 00.5 6.2 31.4 31.4 0 000 12a31.4 31.4 0 00.5 5.8 3 3 0 002.1 2.1c1.9.6 9.4.6 9.4.6s7.5 0 9.4-.6a3 3 0 002.1-2.1A31.4 31.4 0 0024 12a31.4 31.4 0 00-.5-5.8zM9.6 15.6V8.4L15.8 12l-6.2 3.6z"/></svg>' },
    { name: 'YouTube Shorts', color: '#FF0000', icon: '<svg viewBox="0 0 24 24" class="w-3.5 h-3.5 fill-current"><path d="M10 15V9l5 3-5 3zm9-9H5c-1.1 0-2 .9-2 2v10c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2zm-7 12.5v-9l4.5 4.5-4.5 4.5z"/></svg>' },
    { name: 'TikTok', color: '#010101', icon: '<svg viewBox="0 0 24 24" class="w-3.5 h-3.5 fill-current text-white"><path d="M19.6 5.3v6.2a7.8 7.8 0 01-3.9-1v5.6a5.5 5.5 0 11-4.7-5.4v6a3.3 3.3 0 102.4 3.2V5.3h3.9a3.9 3.9 0 003.3 3.6V5.3z"/></svg>' },
    { name: 'Instagram', color: '#E4405F', icon: '<svg viewBox="0 0 24 24" class="w-3.5 h-3.5 fill-current"><path d="M12 2.2c3.2 0 3.6 0 4.8.1 1.2.1 1.8.2 2.2.4.6.2 1 .5 1.4.9.4.4.7.8.9 1.4.2.4.4 1.1.4 2.2.1 1.3.1 1.6.1 4.8s0 3.6-.1 4.8c-.1 1.2-.2 1.8-.4 2.2-.2.6-.5 1-.9 1.4-.4.4-.8.7-1.4.9-.4.2-1.1.4-2.2.4-1.3.1-1.6.1-4.8.1s-3.6 0-4.8-.1c-1.2-.1-1.8-.2-2.2-.4-.6-.2-1-.5-1.4-.9-.4-.4-.7-.8-.9-1.4-.2-.4-.4-1.1-.4-2.2-.1-1.3-.1-1.6-.1-4.8s0-3.6.1-4.8c.1-1.2.2-1.8.4-2.2.2-.6.5-1 .9-1.4.4-.4.8-.7 1.4-.9.4-.2 1.1-.4 2.2-.4 1.3-.1 1.6-.1 4.8-.1zM12 0C8.7 0 8.3 0 7.1.1 5.9.1 5 .2 4.2.5c-.8.3-1.5.7-2.2 1.4C1.3 2.6.9 3.3.6 4.1.3 4.9.2 5.8.1 7 0 8.2 0 8.6 0 12s0 3.8.1 5c.1 1.2.2 2.1.5 2.9.3.8.7 1.5 1.4 2.2.7.7 1.4 1.1 2.2 1.4.8.3 1.7.4 2.9.5 1.2.1 1.6.1 5 .1s3.8 0 5-.1c1.2-.1 2.1-.2 2.9-.5.8-.3 1.5-.7 2.2-1.4.7-.7 1.1-1.4 1.4-2.2.3-.8.4-1.7.5-2.9.1-1.2.1-1.6.1-5s0-3.8-.1-5c-.1-1.2-.2-2.1-.5-2.9-.3-.8-.7-1.5-1.4-2.2C19 .2 18.1.1 16.9 0 15.7 0 15.3 0 12 0zm0 5.8a6.2 6.2 0 100 12.4 6.2 6.2 0 000-12.4zm0 10.2a4 4 0 110-8 4 4 0 010 8zm6.4-10.4a1.4 1.4 0 11-2.8 0 1.4 1.4 0 012.8 0z"/></svg>' },
    { name: 'X (Twitter)', color: '#1DA1F2', icon: '<svg viewBox="0 0 24 24" class="w-3.5 h-3.5 fill-current"><path d="M18.2 2H21l-6.7 7.7L22.5 22h-6.2l-4.8-6.3L6 22H3.2l7.2-8.2L3 2h6.3l4.3 5.7L18.2 2zm-1.1 18h1.7L7.8 3.8H6l11.1 16.2z"/></svg>' },
    { name: 'Facebook', color: '#1877F2', icon: '<svg viewBox="0 0 24 24" class="w-3.5 h-3.5 fill-current"><path d="M24 12c0-6.6-5.4-12-12-12S0 5.4 0 12c0 6 4.4 11 10.1 11.9v-8.4H7.1V12h3V9.4c0-3 1.8-4.6 4.5-4.6 1.3 0 2.7.2 2.7.2v2.9h-1.5c-1.5 0-2 .9-2 1.9V12h3.3l-.5 3.5h-2.8v8.4C19.6 23 24 18 24 12z"/></svg>' },
    { name: 'SoundCloud', color: '#FF5500', icon: '<svg viewBox="0 0 24 24" class="w-3.5 h-3.5 fill-current"><path d="M1.2 17.5c0 .3.2.5.5.5h1v3.5c0 .3.2.5.5.5s.5-.2.5-.5V18h1c.3 0 .5-.2.5-.5s-.2-.5-.5-.5h-1v-1h5.8v1h-1c-.3 0-.5.2-.5.5s.2.5.5.5h1v3.5c0 .3.2.5.5.5s.5-.2.5-.5V18h1c.3 0 .5-.2.5-.5s-.2-.5-.5-.5h-1v-1H20c1.1 0 2-.9 2-2V6c0-3.3-2.7-6-6-6H6C2.7 0 0 2.7 0 6v8c0 2.2 1.2 4 3 5v1.5c0 .3.2.5.5.5h.2z"/></svg>' },
    { name: 'Spotify', color: '#1DB954', icon: '<svg viewBox="0 0 24 24" class="w-3.5 h-3.5 fill-current"><path d="M12 0C5.4 0 0 5.4 0 12s5.4 12 12 12 12-5.4 12-12S18.6 0 12 0zm5.5 17.3c-.2.3-.6.4-1 .2-2.7-1.6-6-2-10-1.1-.4.1-.8-.1-.9-.5-.1-.4.1-.8.5-.9 4.3-1 8-.6 11 1.2.4.2.5.7.4 1.1zm1.5-3.3c-.3.4-.8.5-1.2.3-3-1.9-7.7-2.4-11.3-1.3-.5.1-1-.1-1.1-.6-.1-.5.1-1 .6-1.1 4.2-1.3 9.4-.7 12.9 1.5.4.2.5.8.2 1.2zm.1-3.4c-3.7-2.2-9.8-2.4-13.3-1.3-.5.2-1.1-.1-1.3-.6-.2-.5.1-1.1.6-1.3 4.1-1.3 10.9-1 15.3 1.5.5.3.6.9.3 1.4-.2.5-.9.6-1.4.3z"/></svg>' },
  ];
  el.innerHTML = services.map(s => `
    <div class="service-pill" onclick="insertServiceUrl('${s.name}')">
      <span style="color:${s.color}">${s.icon}</span>
      ${s.name}
    </div>
  `).join('');
}

function insertServiceUrl(name) {
  const urls = {
    'YouTube': 'https://youtube.com/watch?v=',
    'YouTube Shorts': 'https://youtube.com/shorts/',
    'TikTok': 'https://tiktok.com/@',
    'Instagram': 'https://instagram.com/',
    'X (Twitter)': 'https://x.com/',
    'Facebook': 'https://facebook.com/',
    'SoundCloud': 'https://soundcloud.com/',
    'Spotify': 'https://open.spotify.com/',
  };
  const inp = document.getElementById('urlInput');
  inp.value = urls[name] || '';
  inp.focus();
}

// ── Audio Services ────────────────────────────────────────────────────────
function renderAudioServices() {
  const el = document.getElementById('audioServices');
  const services = [
    { name: 'SoundCloud', color: '#FF5500', desc: 'Треки и плейлисты' },
    { name: 'Spotify', color: '#1DB954', desc: 'Треки, альбомы' },
    { name: 'Audiomack', color: '#FFA200', desc: 'Музыка в высоком качестве' },
    { name: 'Mixcloud', color: '#5000FF', desc: 'Миксы и подкасты' },
    { name: 'Bandcamp', color: '#1DA0C3', desc: 'Поддерживайте артистов' },
  ];
  el.innerHTML = services.map(s => `
    <div class="flex items-center gap-2 p-2 rounded-lg hover:bg-bg-hover cursor-pointer transition-colors">
      <div class="w-8 h-8 rounded-lg flex items-center justify-center text-white text-[10px] font-bold shrink-0" style="background:${s.color}">${s.name[0]}</div>
      <div class="min-w-0">
        <div class="text-[11px] font-medium text-white truncate">${s.name}</div>
        <div class="text-[9px] text-gray-500 truncate">${s.desc}</div>
      </div>
    </div>
  `).join('');
}

// ── Platform Icons ────────────────────────────────────────────────────────
function renderPlatformIcons() {
  const el = document.getElementById('platformIcons');
  const platforms = [
    { name: 'YouTube', color: '#FF0000', svg: '<path d="M23.5 6.2a3 3 0 00-2.1-2.1C19.5 3.5 12 3.5 12 3.5s-7.5 0-9.4.6A3 3 0 00.5 6.2 31.4 31.4 0 000 12a31.4 31.4 0 00.5 5.8 3 3 0 002.1 2.1c1.9.6 9.4.6 9.4.6s7.5 0 9.4-.6a3 3 0 002.1-2.1A31.4 31.4 0 0024 12a31.4 31.4 0 00-.5-5.8zM9.6 15.6V8.4L15.8 12l-6.2 3.6z"/>' },
    { name: 'TikTok', color: '#000', svg: '<path d="M19.6 5.3v6.2a7.8 7.8 0 01-3.9-1v5.6a5.5 5.5 0 11-4.7-5.4v6a3.3 3.3 0 102.4 3.2V5.3h3.9a3.9 3.9 0 003.3 3.6V5.3z" fill="white"/>' },
    { name: 'Instagram', color: '#E4405F', svg: '<path d="M12 2.2c3.2 0 3.6 0 4.8.1 1.2.1 1.8.2 2.2.4.6.2 1 .5 1.4.9.4.4.7.8.9 1.4.2.4.4 1.1.4 2.2.1 1.3.1 1.6.1 4.8s0 3.6-.1 4.8c-.1 1.2-.2 1.8-.4 2.2-.2.6-.5 1-.9 1.4-.4.4-.8.7-1.4.9-.4.2-1.1.4-2.2.4-1.3.1-1.6.1-4.8.1s-3.6 0-4.8-.1c-1.2-.1-1.8-.2-2.2-.4-.6-.2-1-.5-1.4-.9-.4-.4-.7-.8-.9-1.4-.2-.4-.4-1.1-.4-2.2-.1-1.3-.1-1.6-.1-4.8s0-3.6.1-4.8c.1-1.2.2-1.8.4-2.2.2-.6.5-1 .9-1.4.4-.4.8-.7 1.4-.9.4-.2 1.1-.4 2.2-.4 1.3-.1 1.6-.1 4.8-.1zm0-2.2C8.7 0 8.3 0 7.1.1 5.9.1 5 .2 4.2.5c-.8.3-1.5.7-2.2 1.4C1.3 2.6.9 3.3.6 4.1.3 4.9.2 5.8.1 7 0 8.2 0 8.6 0 12s0 3.8.1 5c.1 1.2.2 2.1.5 2.9.3.8.7 1.5 1.4 2.2.7.7 1.4 1.1 2.2 1.4.8.3 1.7.4 2.9.5 1.2.1 1.6.1 5 .1s3.8 0 5-.1c1.2-.1 2.1-.2 2.9-.5.8-.3 1.5-.7 2.2-1.4.7-.7 1.1-1.4 1.4-2.2.3-.8.4-1.7.5-2.9.1-1.2.1-1.6.1-5s0-3.8-.1-5c-.1-1.2-.2-2.1-.5-2.9-.3-.8-.7-1.5-1.4-2.2C19 .2 18.1.1 16.9 0 15.7 0 15.3 0 12 0zm0 5.8a6.2 6.2 0 100 12.4 6.2 6.2 0 000-12.4zm0 10.2a4 4 0 110-8 4 4 0 010 8zm6.4-10.4a1.4 1.4 0 11-2.8 0 1.4 1.4 0 012.8 0z"/>' },
    { name: 'X', color: '#1DA1F2', svg: '<path d="M18.2 2H21l-6.7 7.7L22.5 22h-6.2l-4.8-6.3L6 22H3.2l7.2-8.2L3 2h6.3l4.3 5.7L18.2 2zm-1.1 18h1.7L7.8 3.8H6l11.1 16.2z"/>' },
    { name: 'Facebook', color: '#1877F2', svg: '<path d="M24 12c0-6.6-5.4-12-12-12S0 5.4 0 12c0 6 4.4 11 10.1 11.9v-8.4H7.1V12h3V9.4c0-3 1.8-4.6 4.5-4.6 1.3 0 2.7.2 2.7.2v2.9h-1.5c-1.5 0-2 .9-2 1.9V12h3.3l-.5 3.5h-2.8v8.4C19.6 23 24 18 24 12z"/>' },
    { name: 'Twitch', color: '#9146FF', svg: '<path d="M11.6 0L9.1 5.1H3.4L0 9.4l3.7 3.1-1.2 4.3 3.8-2.3 3.3 3.1 4.2-7L13 6.5l5.8-6.5H11.6zM22 6.7l-2.7 7.3-3.4 5.1h2.3l2.5-3.7 2.2 3.7h4.4L23.5 6.7H22z"/>' },
    { name: 'SoundCloud', color: '#FF5500', svg: '<path d="M1.2 17.5c0 .3.2.5.5.5h1v3.5c0 .3.2.5.5.5s.5-.2.5-.5V18h1c.3 0 .5-.2.5-.5s-.2-.5-.5-.5h-1v-1h5.8v1h-1c-.3 0-.5.2-.5.5s.2.5.5.5h1v3.5c0 .3.2.5.5.5s.5-.2.5-.5V18h1c.3 0 .5-.2.5-.5s-.2-.5-.5-.5h-1v-1H20c1.1 0 2-.9 2-2V6c0-3.3-2.7-6-6-6H6C2.7 0 0 2.7 0 6v8c0 2.2 1.2 4 3 5v1.5c0 .3.2.5.5.5h.2z"/>' },
    { name: 'Spotify', color: '#1DB954', svg: '<path d="M12 0C5.4 0 0 5.4 0 12s5.4 12 12 12 12-5.4 12-12S18.6 0 12 0zm5.5 17.3c-.2.3-.6.4-1 .2-2.7-1.6-6-2-10-1.1-.4.1-.8-.1-.9-.5-.1-.4.1-.8.5-.9 4.3-1 8-.6 11 1.2.4.2.5.7.4 1.1zm1.5-3.3c-.3.4-.8.5-1.2.3-3-1.9-7.7-2.4-11.3-1.3-.5.1-1-.1-1.1-.6-.1-.5.1-1 .6-1.1 4.2-1.3 9.4-.7 12.9 1.5.4.2.5.8.2 1.2zm.1-3.4c-3.7-2.2-9.8-2.4-13.3-1.3-.5.2-1.1-.1-1.3-.6-.2-.5.1-1.1.6-1.3 4.1-1.3 10.9-1 15.3 1.5.5.3.6.9.3 1.4-.2.5-.9.6-1.4.3z"/>' },
  ];
  el.innerHTML = platforms.map(p => `
    <div class="platform-icon" style="background:${p.color}" title="${p.name}">
      <svg viewBox="0 0 24 24" class="w-3.5 h-3.5 fill-white">${p.svg}</svg>
    </div>
  `).join('');
}

// ── Tabs ──────────────────────────────────────────────────────────────────
function switchTab(tab) {
  currentTab = tab;
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
  document.getElementById('tabVideo').classList.toggle('hidden', tab !== 'video');
  document.getElementById('tabAudio').classList.toggle('hidden', tab !== 'audio');
  document.getElementById('tabBest').classList.toggle('hidden', tab !== 'best');
}

// ── URL Actions ───────────────────────────────────────────────────────────
let autoAnalyzeTimer = null;
function scheduleAutoAnalyze() {
  const cfg = JSON.parse(localStorage.getItem('batya_config') || '{}');
  if (cfg.auto_analyze === false) return;
  if (autoAnalyzeTimer) clearTimeout(autoAnalyzeTimer);
  autoAnalyzeTimer = setTimeout(() => {
    const url = document.getElementById('urlInput').value.trim();
    if (url && /^https?:\/\//i.test(url)) analyzeUrl();
  }, 500);
}

async function pasteFromClipboard() {
  try {
    const a = getApi();
    const text = a ? await a.get_clipboard() : '';
    if (text) { document.getElementById('urlInput').value = text.trim(); scheduleAutoAnalyze(); }
  } catch {}
}

function clearUrl() {
  document.getElementById('urlInput').value = '';
  resetResult();
  currentInfo = null;
  updateDownloadBtn();
}

function resetResult() {
  document.getElementById('resultPlaceholder').classList.remove('hidden');
  document.getElementById('resultPlaceholder').innerHTML = `
    <svg class="w-12 h-12 mb-2 opacity-30" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
    <div class="text-sm">Вставьте ссылку и нажмите «Анализировать»</div>`;
  document.getElementById('resultLoading').classList.add('hidden');
  document.getElementById('resultInfo').classList.add('hidden');
}

// ── Analyze ───────────────────────────────────────────────────────────────
async function analyzeUrl() {
  const url = document.getElementById('urlInput').value.trim();
  if (!url) return;
  document.getElementById('resultPlaceholder').classList.add('hidden');
  document.getElementById('resultLoading').classList.remove('hidden');
  document.getElementById('resultInfo').classList.add('hidden');
  document.getElementById('btnAnalyze').disabled = true;
  try {
    const res = await fetch(`${API}/api/analyze`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    });
    const data = await res.json();
    if (data.error) { showError(data.error); return; }
    currentInfo = data;
    showResult(data);
  } catch (e) {
    showError('Ошибка: ' + e.message);
  } finally {
    document.getElementById('resultLoading').classList.add('hidden');
    document.getElementById('btnAnalyze').disabled = false;
  }
}

function showResult(info) {
  document.getElementById('resultPlaceholder').classList.add('hidden');
  document.getElementById('resultLoading').classList.add('hidden');
  document.getElementById('resultInfo').classList.remove('hidden');
  const thumb = document.getElementById('resultThumb');
  thumb.src = info.thumbnail || '';
  thumb.onerror = () => { thumb.style.display = 'none'; };
  thumb.onload = () => { thumb.style.display = ''; };
  document.getElementById('resultTitle').textContent = info.title || 'Unknown';
  document.getElementById('resultUploader').textContent = info.uploader || '';
  const plat = info.platform || {};
  const platEl = document.getElementById('resultPlatform');
  platEl.textContent = plat.name || 'Unknown';
  platEl.style.background = (plat.color || '#888') + '33';
  platEl.style.color = plat.color || '#94a3b8';
  document.getElementById('resultViews').textContent = info.view_count
    ? info.view_count >= 1e6 ? `${(info.view_count/1e6).toFixed(1)}M просмотров` : `${(info.view_count/1e3).toFixed(0)}K просмотров` : '';
  document.getElementById('resultLikes').textContent = info.like_count
    ? info.like_count >= 1e3 ? `${(info.like_count/1e3).toFixed(1)}K лайков` : `${info.like_count} лайков` : '';
  const date = info.upload_date;
  document.getElementById('resultDate').textContent = (date && date.length === 8)
    ? `${date.slice(6,8)}.${date.slice(4,6)}.${date.slice(0,4)}` : '';
  document.getElementById('resultDesc').textContent = info.description || '';
  updateDownloadBtn();
}

function showError(msg) {
  msg = msg.replace(/\x1b\[[0-9;]*m/g, '');
  if (/drm/i.test(msg)) msg = 'Этот контент защищён DRM и не может быть скачан.';
  document.getElementById('resultLoading').classList.add('hidden');
  document.getElementById('resultInfo').classList.add('hidden');
  document.getElementById('resultPlaceholder').classList.remove('hidden');
  document.getElementById('resultPlaceholder').innerHTML = `
    <svg class="w-10 h-10 mb-2 text-red-500 opacity-50" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/></svg>
    <div class="text-sm text-red-400">${msg}</div>`;
}

// ── Download ──────────────────────────────────────────────────────────────
function updateDownloadBtn() {
  document.getElementById('btnDownload').disabled = !currentInfo;
}

function getSelectedQuality() {
  return currentTab === 'audio' ? 'mp3' : currentTab === 'best' ? 'best' : document.getElementById('qualitySelect').value;
}

function saveOutputDir(path) {
  const cfg = JSON.parse(localStorage.getItem('batya_config') || '{}');
  cfg.output_dir = path;
  localStorage.setItem('batya_config', JSON.stringify(cfg));
}

async function startDownload() {
  const url = document.getElementById('urlInput').value.trim();
  if (!url) return;
  const quality = getSelectedQuality();
  const outputDir = document.getElementById('outputDir').value;
  document.getElementById('btnDownload').disabled = true;
  try {
    const res = await fetch(`${API}/api/download`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, quality, output_dir: outputDir }),
    });
    const data = await res.json();
    if (data.error) { showError(data.error); return; }
    addTaskToUI(data.task);
    clearUrl();
  } catch (e) {
    showError('Ошибка: ' + e.message);
  } finally {
    updateDownloadBtn();
  }
}

async function addToQueue() {
  const url = document.getElementById('urlInput').value.trim();
  if (!url) { showError('Вставьте ссылку'); return; }
  const quality = getSelectedQuality();
  const outputDir = document.getElementById('outputDir').value;
  try {
    const res = await fetch(`${API}/api/queue/add`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, quality, output_dir: outputDir }),
    });
    const data = await res.json();
    if (data.error) { showError(data.error); return; }
    addTaskToUI(data.task);
    clearUrl();
  } catch (e) {
    showError('Ошибка: ' + e.message);
  }
}

// ── Queue ─────────────────────────────────────────────────────────────────
async function checkQueue() {
  try {
    const res = await fetch(`${API}/api/queue`);
    const tasks = await res.json();
    allTasks = tasks;
    tasks.forEach(t => addTaskToUI(t));
    updateStats();
  } catch {}
}

function addTaskToUI(task) {
  const idx = allTasks.findIndex(t => t.id === task.id);
  if (idx >= 0) allTasks[idx] = task; else allTasks.unshift(task);

  const tbody = document.getElementById('queueBody');
  renderQueueRow(tbody, task);
  updateQueueCount();
  updateStats();
  if (currentPage === 'queue') renderQueuePage();
}

function renderQueueRow(tbody, task) {
  let row = tbody.querySelector(`[data-task-id="${task.id}"]`);
  if (!row) {
    row = document.createElement('tr');
    row.className = 'queue-row border-b border-gray-800/50';
    row.dataset.taskId = task.id;
    tbody.prepend(row);
  }
  const plat = detectPlatformFromUrl(task.url);
  const isAudio = task.quality === 'mp3';
  const pct = Math.round((task.progress || 0) * 100);
  const title = task.filename && task.filename.includes('\\')
    ? task.filename.split(/[/\\]/).pop()
    : (task.url || '').replace(/https?:\/\/[^/]+\/?/, '').slice(0, 50) || task.url;
  let progressClass = '';
  if (task.status === 'done') progressClass = 'done';
  else if (task.status === 'error') progressClass = 'error';
  let statusBadge = '';
  if (task.status === 'queued') statusBadge = '<span class="badge badge-queue">В очереди</span>';
  else if (task.status === 'downloading') statusBadge = '<span class="badge badge-queue">Загрузка</span>';
  else if (task.status === 'done') statusBadge = '<span class="badge badge-done">Готово</span>';
  else if (task.status === 'error') statusBadge = `<span class="badge badge-error" title="${(task.error || '').replace(/"/g, '&quot;')}">Ошибка</span>`;
  else if (task.status === 'healing') statusBadge = '<span class="badge badge-queue">Обновление</span>';
  else if (task.status === 'cancelled') statusBadge = '<span class="badge badge-error">Отменено</span>';
  let actions = '';
  if (task.status === 'queued') {
    actions = `<button class="queue-action" onclick="startTask('${task.id}')" title="Запустить">
      <svg class="w-3 h-3" fill="currentColor" viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg></button>
      <button class="queue-action danger" onclick="removeTask('${task.id}')" title="Удалить из очереди">
      <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg></button>`;
  } else if (task.status === 'downloading' || task.status === 'healing') {
    actions = `<button class="queue-action danger" onclick="cancelTask('${task.id}')" title="Отмена">
      <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg></button>`;
  } else if (task.status === 'done' && task.filename) {
    actions = `<button class="queue-action" onclick="openFile('${(task.output_dir || '').replace(/\\/g, '\\\\')}')" title="Открыть папку">
      <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z"/></svg></button>
      <button class="queue-action danger" onclick="removeTask('${task.id}')" title="Удалить из очереди">
      <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg></button>`;
  } else if (task.status === 'done' || task.status === 'error' || task.status === 'cancelled') {
    actions = `<button class="queue-action danger" onclick="removeTask('${task.id}')" title="Удалить из очереди">
      <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg></button>`;
  }
  row.innerHTML = `
    <td class="py-1.5 px-2 text-gray-500 text-[10px]">${task.id.slice(0,4)}</td>
    <td class="py-1.5 px-2 text-white max-w-[200px] truncate text-[11px]" title="${task.url}">${title}</td>
    <td class="py-1.5 px-2"><span class="inline-flex items-center gap-1 text-[11px]"><span class="w-2 h-2 rounded-full shrink-0" style="background:${plat.color}"></span>${plat.name}</span></td>
    <td class="py-1.5 px-2"><span class="badge ${isAudio ? 'badge-audio' : 'badge-video'}">${isAudio ? 'Аудио' : 'Видео'}</span></td>
    <td class="py-1.5 px-2 text-[11px]">${task.quality || '1080p'}</td>
    <td class="py-1.5 px-2">
      <div class="flex items-center gap-2">
        <div class="progress-track flex-1"><div class="progress-fill ${progressClass}" style="width:${pct}%"></div></div>
        <span class="text-[10px] w-8 text-right">${pct}%</span>
      </div>
    </td>
    <td class="py-1.5 px-2 text-accent-light text-[11px]">${task.speed || '—'}</td>
    <td class="py-1.5 px-2 text-[11px]">${task.eta || '—'}</td>
    <td class="py-1.5 px-2"><div class="flex gap-1">${statusBadge} ${actions}</div></td>`;
}

function updateTask(task) { addTaskToUI(task); }

function handleTaskError(msg) {
  document.querySelectorAll(`[data-task-id="${msg.task_id}"]`).forEach(row => {
    const fill = row.querySelector('.progress-fill');
    if (fill) { fill.classList.add('error'); fill.style.width = '100%'; }
  });
  const t = allTasks.find(t => t.id === msg.task_id);
  if (t) { t.status = 'error'; t.error = msg.error; }
  if (msg.error) showErrorToast(msg.error);
  updateStats();
  if (currentPage === 'queue') renderQueuePage();
}

function showErrorToast(message) {
  document.querySelectorAll('.task-error-toast').forEach(el => el.remove());
  const toast = document.createElement('div');
  toast.className = 'task-error-toast fixed bottom-10 left-1/2 -translate-x-1/2 z-50 max-w-[85%] px-4 py-2 rounded-lg border border-red-800 bg-red-950/95 text-red-200 text-xs shadow-lg';
  toast.textContent = message;
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 8000);
}

async function startTask(taskId) {
  try {
    const res = await fetch(`${API}/api/queue/start`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ task_id: taskId }),
    });
    const data = await res.json();
    if (data.task) addTaskToUI(data.task);
  } catch {}
}

async function startAllQueued() {
  try {
    const res = await fetch(`${API}/api/queue/start-all`, { method: 'POST' });
    const data = await res.json();
    (data.started || []).forEach(id => {
      const t = allTasks.find(t => t.id === id);
      if (t) { t.status = 'downloading'; addTaskToUI(t); }
    });
  } catch {}
}

async function cancelTask(taskId) {
  try {
    await fetch(`${API}/api/cancel`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ task_id: taskId }),
    });
    allTasks = allTasks.filter(t => t.id !== taskId);
    document.querySelectorAll(`[data-task-id="${taskId}"]`).forEach(r => r.remove());
    updateQueueCount();
    updateStats();
    if (currentPage === 'queue') renderQueuePage();
  } catch {}
}

async function removeTask(taskId) {
  try {
    await fetch(`${API}/api/queue/remove`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ task_id: taskId }),
    });
    allTasks = allTasks.filter(t => t.id !== taskId);
    document.querySelectorAll(`[data-task-id="${taskId}"]`).forEach(r => r.remove());
    updateQueueCount();
    updateStats();
    if (currentPage === 'queue') renderQueuePage();
  } catch {}
}

function updateQueueCount() {
  const count = document.getElementById('queueBody').children.length;
  document.getElementById('queueCount').textContent = count;
  const badge = document.getElementById('queueBadge');
  if (count > 0) { badge.textContent = count; badge.classList.remove('hidden'); }
  else { badge.classList.add('hidden'); }
  document.getElementById('queueEmpty').classList.toggle('hidden', count > 0);
}

function updateStats() {
  const active = allTasks.filter(t => t.status === 'downloading').length;
  const queued = allTasks.filter(t => t.status === 'queued').length;
  document.getElementById('statActive').textContent = active;
  document.getElementById('statQueued').textContent = queued;
}

// ── Queue Page ────────────────────────────────────────────────────────────
function filterQueue(filter) {
  currentQueueFilter = filter;
  document.querySelectorAll('.queue-filter').forEach(b => b.classList.toggle('active', b.dataset.filter === filter));
  renderQueuePage();
}

function renderQueuePage() {
  const tbody = document.getElementById('queuePageBody');
  const empty = document.getElementById('queuePageEmpty');
  let filtered = allTasks;
  if (currentQueueFilter !== 'all') filtered = allTasks.filter(t => t.status === currentQueueFilter);
  tbody.innerHTML = '';
  if (filtered.length === 0) { empty.classList.remove('hidden'); return; }
  empty.classList.add('hidden');
  filtered.forEach(t => renderQueueRow(tbody, t));
}

// ── History ───────────────────────────────────────────────────────────────
async function getHistory() {
  try {
    const res = await fetch(`${API}/api/history`);
    const data = await res.json();
    return Array.isArray(data) ? data : [];
  } catch {
    return [];
  }
}

async function renderHistoryPage() {
  const tbody = document.getElementById('historyBody');
  const empty = document.getElementById('historyEmpty');
  const history = await getHistory();
  tbody.innerHTML = '';
  if (history.length === 0) { empty.classList.remove('hidden'); return; }
  empty.classList.add('hidden');
  history.forEach(h => {
    const plat = detectPlatformFromUrl(h.url);
    const isAudio = h.quality === 'mp3';
    const title = h.filename && (h.filename.includes('\\') || h.filename.includes('/'))
      ? h.filename.split(/[/\\]/).pop()
      : (h.url || '').replace(/https?:\/\/[^/]+\/?/, '').slice(0, 60) || h.url;
    const d = new Date(h.date);
    const dateStr = `${d.toLocaleDateString()} ${d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}`;
    const row = document.createElement('tr');
    row.className = 'queue-row border-b border-gray-800/50';
    row.innerHTML = `
      <td class="py-1.5 px-2 text-[11px] text-gray-500">${dateStr}</td>
      <td class="py-1.5 px-2 text-white max-w-[250px] truncate text-[11px]" title="${h.url}">${title}</td>
      <td class="py-1.5 px-2"><span class="inline-flex items-center gap-1 text-[11px]"><span class="w-2 h-2 rounded-full shrink-0" style="background:${plat.color}"></span>${plat.name}</span></td>
      <td class="py-1.5 px-2"><span class="badge ${isAudio ? 'badge-audio' : 'badge-video'}">${isAudio ? 'Аудио' : 'Видео'}</span></td>
      <td class="py-1.5 px-2 text-[11px]">${h.quality || '1080p'}</td>
      <td class="py-1.5 px-2">
        <div class="flex gap-1">
          <button class="queue-action" onclick="openFile('${(h.output_dir || '').replace(/\\/g, '\\\\')}')" title="Открыть папку">
            <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z"/></svg>
          </button>
          <button class="queue-action danger" onclick="removeFromHistory('${h.id}')" title="Удалить">
            <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>
      </td>`;
    tbody.appendChild(row);
  });
}

async function removeFromHistory(id) {
  try {
    await fetch(`${API}/api/history/remove`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
  } catch {}
  renderHistoryPage();
}

async function clearHistory() {
  try {
    await fetch(`${API}/api/history/clear`, { method: 'POST' });
  } catch {}
  renderHistoryPage();
}

// ── Settings ──────────────────────────────────────────────────────────────
function loadSettings() {
  const cfg = JSON.parse(localStorage.getItem('batya_config') || '{}');
  if (cfg.output_dir) document.getElementById('outputDir').value = cfg.output_dir;
  if (cfg.quality) document.getElementById('qualitySelect').value = cfg.quality;
}

function loadSettingsPage() {
  const cfg = JSON.parse(localStorage.getItem('batya_config') || '{}');
  document.getElementById('settingsOutputDir').value = cfg.output_dir || document.getElementById('outputDir').value;
  document.getElementById('settingsQuality').value = cfg.quality || '1080p';
  document.getElementById('settingsAutoOpen').checked = cfg.auto_open !== false;
  document.getElementById('settingsAutoAnalyze').checked = cfg.auto_analyze !== false;
}

function saveSettings() {
  const cfg = JSON.parse(localStorage.getItem('batya_config') || '{}');
  cfg.quality = document.getElementById('settingsQuality').value;
  cfg.auto_open = document.getElementById('settingsAutoOpen').checked;
  cfg.auto_analyze = document.getElementById('settingsAutoAnalyze').checked;
  if (document.getElementById('settingsOutputDir').value) cfg.output_dir = document.getElementById('settingsOutputDir').value;
  localStorage.setItem('batya_config', JSON.stringify(cfg));
  document.getElementById('outputDir').value = cfg.output_dir || '';
  document.getElementById('qualitySelect').value = cfg.quality;
}

async function pickFolder(initial) {
  const a = getApi();
  if (a?.choose_folder) {
    try {
      const path = await a.choose_folder(initial || '');
      if (path) return path;
    } catch {}
  }
  return null;
}

async function chooseFolderSettings() {
  const input = document.getElementById('settingsOutputDir');
  const path = await pickFolder(input.value);
  if (path) {
    input.value = path;
    saveSettings();
  } else if (!getApi()?.choose_folder) {
    input.focus();
  }
}

// ── Self-Heal ─────────────────────────────────────────────────────────────
async function checkVersion() {
  try {
    const res = await fetch(`${API}/api/version`);
    const data = await res.json();
    document.getElementById('ytdlpVersion').textContent = data.current || '?';
    document.getElementById('ytdlpLatest').textContent = data.latest || '?';
    const st = document.getElementById('ytdlpStatus');
    if (data.outdated) {
      st.textContent = 'Устарело';
      st.className = 'text-[10px] px-1.5 py-0.5 rounded bg-yellow-900/50 text-yellow-400';
    } else {
      st.textContent = 'Актуально';
      st.className = 'text-[10px] px-1.5 py-0.5 rounded bg-green-900/50 text-green-400';
    }
  } catch {
    document.getElementById('ytdlpVersion').textContent = 'Ошибка';
  }
}

async function doSelfHeal() {
  const btn = document.getElementById('btnSelfHeal');
  const status = document.getElementById('healStatus');
  btn.disabled = true;
  btn.textContent = 'Обновление...';
  status.classList.remove('hidden');
  status.className = 'mt-2 text-xs p-2 rounded-lg bg-bg-main text-accent-light';
  status.textContent = 'Запускаю обновление yt-dlp...';
  try {
    const res = await fetch(`${API}/api/self-heal`, { method: 'POST' });
    const data = await res.json();
    if (data.ok) {
      status.className = 'mt-2 text-xs p-2 rounded-lg bg-bg-main text-green-400';
      status.textContent = `Успешно обновлено до ${data.version}`;
      checkVersion();
    } else {
      status.className = 'mt-2 text-xs p-2 rounded-lg bg-bg-main text-red-400';
      status.textContent = 'Ошибка: ' + (data.error || 'неизвестная');
    }
  } catch (e) {
    status.className = 'mt-2 text-xs p-2 rounded-lg bg-bg-main text-red-400';
    status.textContent = 'Ошибка сети: ' + e.message;
  } finally {
    btn.disabled = false;
    btn.textContent = 'Обновить yt-dlp';
  }
}

function handleHealStatus(msg) {
  const status = document.getElementById('healStatus');
  const footer = document.getElementById('footerHeal');
  if (msg.status === 'updating') {
    status.classList.remove('hidden');
    status.className = 'mt-2 text-xs p-2 rounded-lg bg-bg-main text-accent-light';
    status.textContent = msg.message;
    footer.classList.remove('hidden');
    footer.textContent = msg.message;
  } else if (msg.status === 'done') {
    status.className = 'mt-2 text-xs p-2 rounded-lg bg-bg-main text-green-400';
    status.textContent = msg.message;
    footer.classList.add('hidden');
    checkVersion();
  } else if (msg.status === 'error') {
    status.className = 'mt-2 text-xs p-2 rounded-lg bg-bg-main text-red-400';
    status.textContent = msg.message;
    footer.classList.add('hidden');
  }
}

// ── Helpers ───────────────────────────────────────────────────────────────
function detectPlatformFromUrl(url) {
  const u = url.toLowerCase();
  if (u.includes('youtube.com') || u.includes('youtu.be')) return { name: 'YouTube', color: '#FF0000' };
  if (u.includes('tiktok.com')) return { name: 'TikTok', color: '#333' };
  if (u.includes('instagram.com')) return { name: 'Instagram', color: '#E4405F' };
  if (u.includes('x.com') || u.includes('twitter.com')) return { name: 'X', color: '#1DA1F2' };
  if (u.includes('facebook.com') || u.includes('fb.com')) return { name: 'Facebook', color: '#1877F2' };
  if (u.includes('soundcloud.com')) return { name: 'SoundCloud', color: '#FF5500' };
  if (u.includes('spotify.com')) return { name: 'Spotify', color: '#1DB954' };
  if (u.includes('reddit.com')) return { name: 'Reddit', color: '#FF4500' };
  if (u.includes('twitch.tv')) return { name: 'Twitch', color: '#9146FF' };
  if (u.includes('vimeo.com')) return { name: 'Vimeo', color: '#1AB7EA' };
  if (u.includes('dailymotion.com')) return { name: 'Dailymotion', color: '#0066DC' };
  if (u.includes('rumble.com')) return { name: 'Rumble', color: '#85C742' };
  if (u.includes('kick.com')) return { name: 'Kick', color: '#53FC18' };
  return { name: 'Web', color: '#888' };
}

async function openFile(path) {
  if (!path) return;
  try {
    await fetch(`${API}/api/open-folder`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path }),
    });
  } catch {}
}

function getDownloadFolder(task) {
  if (task.filename && task.filename.includes('\\')) return task.filename.substring(0, task.filename.lastIndexOf('\\'));
  if (task.filename && task.filename.includes('/')) return task.filename.substring(0, task.filename.lastIndexOf('/'));
  if (task.output_dir) return task.output_dir;
  return document.getElementById('outputDir').value;
}

async function chooseFolder() {
  const input = document.getElementById('outputDir');
  const path = await pickFolder(input.value);
  if (path) {
    input.value = path;
    saveOutputDir(path);
  } else if (!getApi()?.choose_folder) {
    input.focus();
  }
}

async function openDownloadFolder() {
  const path = document.getElementById('outputDir').value;
  openFile(path);
}

// ── Title Bar Controls (pywebview) ───────────────────────────────────────
function getApi() {
  return window.pywebview?.api;
}

function initTitleBar() {
  const api = getApi();
  document.getElementById('btnMinimize').addEventListener('click', () => {
    api?.minimize();
  });
  document.getElementById('btnMaximize').addEventListener('click', () => {
    api?.toggle_maximize();
  });
  document.getElementById('btnClose').addEventListener('click', () => {
    api?.close();
  });
  document.getElementById('titlebar').addEventListener('dblclick', (e) => {
    if (e.target.closest('.titlebar-btn')) return;
    api?.toggle_maximize();
  });
  document.getElementById('titlebar').addEventListener('mousedown', (e) => {
    if (e.target.closest('.titlebar-btn')) return;
    if (e.button !== 0) return;
    e.preventDefault();
    if (api?.start_window_drag) {
      api.start_window_drag(e.screenX, e.screenY);
    } else {
      api?.start_drag();
    }
  });

  // Resize handles
  const edges = ['top', 'bottom', 'left', 'right', 'top_left', 'top_right', 'bottom_left', 'bottom_right'];
  const cursors = {
    top: 'ns-resize', bottom: 'ns-resize', left: 'ew-resize', right: 'ew-resize',
    top_left: 'nwse-resize', top_right: 'nesw-resize', bottom_left: 'nesw-resize', bottom_right: 'nwse-resize',
  };
  edges.forEach(edge => {
    const handle = document.getElementById('resize-' + edge);
    if (handle) {
      handle.addEventListener('mousedown', (e) => {
        e.preventDefault();
        e.stopPropagation();
        api?.start_resize(edge, e.screenX, e.screenY);
      });
    }
  });
}

// ── Auto-paste from clipboard ─────────────────────────────────────────────
function initAutoPaste() {
  autoPasteFromClipboard();
  window.addEventListener('focus', () => { setTimeout(autoPasteFromClipboard, 300); });
}

async function autoPasteFromClipboard() {
  try {
    const a = getApi();
    const text = a ? await a.get_clipboard() : '';
    if (!text) return;
    const trimmed = text.trim();
    if (/^https?:\/\//i.test(trimmed)) {
      const inp = document.getElementById('urlInput');
      if (inp.value !== trimmed) {
        inp.value = trimmed;
        const plat = detectPlatformFromUrl(trimmed);
        showAutoDetectNotification(plat, trimmed);
        scheduleAutoAnalyze();
      }
    }
  } catch {}
}

function showAutoDetectNotification(plat, url) {
  const existing = document.getElementById('autoDetectToast');
  if (existing) existing.remove();
  const toast = document.createElement('div');
  toast.id = 'autoDetectToast';
  toast.className = 'fixed top-12 left-1/2 -translate-x-1/2 z-50 flex items-center gap-2 px-4 py-2 rounded-lg border transition-all duration-300 opacity-0 -translate-y-2';
  toast.style.cssText = 'background:rgba(17,24,39,0.95);border-color:' + plat.color + '44;backdrop-filter:blur(8px);box-shadow:0 4px 20px rgba(0,0,0,0.4);';
  toast.innerHTML = `
    <span class="w-2 h-2 rounded-full shrink-0" style="background:${plat.color}"></span>
    <span class="text-xs text-gray-300">Обнаружена ссылка: <b class="text-white">${plat.name}</b></span>`;
  document.body.appendChild(toast);
  requestAnimationFrame(() => {
    toast.classList.remove('opacity-0', '-translate-y-2');
    toast.classList.add('opacity-100', 'translate-y-0');
  });
  setTimeout(() => {
    toast.classList.remove('opacity-100', 'translate-y-0');
    toast.classList.add('opacity-0', '-translate-y-2');
    setTimeout(() => toast.remove(), 300);
  }, 2500);
}
