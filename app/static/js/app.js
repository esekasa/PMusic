const $ = (selector) => document.querySelector(selector);
const state = { batches: [], selected: null, activeStreams: {}, mode: 'manual', page: 'dashboard', directoryHandle: null };
const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
const label = status => ({ queued: 'Menunggu', downloading: 'Mengunduh', completed: 'Selesai', failed: 'Gagal' })[status] || status;

function toast(message, error = false) {
  const notice = $('#toast');
  notice.textContent = message;
  notice.className = error ? 'show danger' : 'show';
  setTimeout(() => { notice.className = ''; }, 2800);
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let detail = 'Terjadi kesalahan';
    try { detail = (await response.json()).detail || detail; } catch { /* fallback message */ }
    throw new Error(detail);
  }
  return response.json();
}

function loadState() {
  try { state.batches = JSON.parse(localStorage.getItem('pmusic_batches') || '[]'); }
  catch { state.batches = []; }
}

function saveState() {
  try { localStorage.setItem('pmusic_batches', JSON.stringify(state.batches)); }
  catch (error) { console.error('Gagal menyimpan state:', error); }
}

function adjustActivityHeight() {
  const create = $('.panel.create');
  const activity = $('.panel.activity');
  if (create && activity && !create.closest('[hidden]')) activity.style.height = `${create.offsetHeight}px`;
}

function setMode(mode) {
  state.mode = mode;
  $('#manualPane').hidden = mode !== 'manual';
  $('#excelPane').hidden = mode !== 'excel';
  $('#tabManual').classList.toggle('selected', mode === 'manual');
  $('#tabExcel').classList.toggle('selected', mode === 'excel');
  requestAnimationFrame(adjustActivityHeight);
}

function batchProgress(batch) {
  const total = batch.items.length;
  const settled = batch.items.filter(item => ['completed', 'failed'].includes(item.status)).length;
  return total ? Math.round(settled / total * 100) : 0;
}

function renderStats() {
  const items = state.batches.flatMap(batch => batch.items);
  $('#totalTracks').textContent = items.length;
  $('#completedTracks').textContent = items.filter(item => item.status === 'completed').length;
  $('#activeTracks').textContent = items.filter(item => ['queued', 'downloading'].includes(item.status)).length;
}

function batchCard(batch, variant = 'summary') {
  const total = batch.items.length;
  const successful = batch.items.filter(item => item.status === 'completed').length;
  const failed = batch.items.filter(item => item.status === 'failed').length;
  const active = batch.items.filter(item => ['queued', 'downloading'].includes(item.status)).length;
  const progress = batchProgress(batch);
  const detail = variant === 'active'
    ? `${active} aktif · ${successful}/${total} selesai`
    : `${successful} berhasil · ${failed} gagal · ${total} tracks`;

  return `<button class="batch ${variant === 'active' ? 'page-batch' : ''}" data-id="${esc(batch.id)}">
    <div><strong>${esc(batch.name)}</strong><small>${detail}</small></div>
    <div class="batch-progress"><span style="width:${progress}%"></span></div>
    <b>${progress}%</b>
  </button>`;
}

function emptyState(icon, title, text) {
  return `<div class="empty"><span>${icon}</span><h3>${title}</h3><p>${text}</p></div>`;
}

function bindBatchButtons(container) {
  container.querySelectorAll('[data-id]').forEach(button => {
    button.onclick = () => openBatch(button.dataset.id);
  });
}

function renderBatches() {
  const list = $('#batchList');
  list.innerHTML = state.batches.length
    ? state.batches.map(batch => batchCard(batch)).join('')
    : emptyState('♫', 'No downloads yet', 'Your batches will appear here.');
  bindBatchButtons(list);
  renderStats();
  requestAnimationFrame(adjustActivityHeight);
}

function renderDownloads() {
  const container = $('#downloadsList');
  const active = state.batches.filter(batch => batch.items.some(item => ['queued', 'downloading'].includes(item.status)));
  container.innerHTML = active.length
    ? active.map(batch => batchCard(batch, 'active')).join('')
    : emptyState('⌁', 'Tidak ada unduhan aktif', 'Batch yang sedang menunggu atau mengunduh akan tampil di sini.');
  bindBatchButtons(container);
}

function renderLibrary() {
  const container = $('#libraryList');
  const archived = state.batches.filter(batch => batch.items.length && batch.items.every(item => ['completed', 'failed'].includes(item.status)));
  container.innerHTML = archived.length
    ? archived.map(batch => batchCard(batch, 'library')).join('')
    : emptyState('◫', 'Library masih kosong', 'Hasil unduhan berhasil maupun gagal akan tersimpan menurut batch di sini.');
  bindBatchButtons(container);
}

function renderAll() {
  renderBatches();
  renderDownloads();
  renderLibrary();
  if (state.selected) {
    const fresh = state.batches.find(batch => batch.id === state.selected.id);
    if (fresh) renderDetail(fresh);
  }
}

function renderDetail(batch) {
  state.selected = batch;
  $('#detail').hidden = false;
  $('#detailTitle').textContent = batch.name;
  $('#itemList').innerHTML = batch.items.map(item => {
    const statusText = esc(item.status === 'failed' && item.error ? item.error : (item.source || label(item.status)));
    const action = item.status === 'completed' && item.file_id
      ? `<a href="/api/files/${encodeURIComponent(item.file_id)}/download?filename=${encodeURIComponent(item.filename || 'music.mp3')}" class="ghost download-link" target="_blank">Download MP3</a>`
      : item.status === 'failed' ? `<button class="retry" data-id="${esc(item.id)}">Coba lagi</button>` : '';
    return `<article class="track"><div class="track-top"><div><strong>${esc(item.query)}</strong><small>${statusText}</small></div><div class="track-actions">${action}<span class="pill ${esc(item.status)}">${label(item.status)}</span></div></div><div class="track-progress"><span style="width:${Math.max(0, Math.min(100, item.progress || 0))}%"></span></div></article>`;
  }).join('');
  $('#itemList').querySelectorAll('.retry').forEach(button => { button.onclick = () => retryItem(batch.id, button.dataset.id); });
}

function openBatch(id) {
  const batch = state.batches.find(candidate => candidate.id === id);
  if (!batch) return;
  showPage('dashboard');
  renderDetail(batch);
  $('#detail').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

const CONCURRENCY_LIMIT = 2;
let runningDownloads = 0;

function refreshAfterQueueChange() {
  saveState();
  renderAll();
}

function updateFinishedBatches() {
  state.batches.forEach(batch => {
    if (batch.status === 'downloading' && !batch.items.some(item => ['queued', 'downloading'].includes(item.status))) batch.status = 'completed';
  });
}

async function checkAndProcessQueue() {
  const queued = state.batches.flatMap(batch => batch.status === 'queued' || batch.status === 'downloading'
    ? batch.items.filter(item => item.status === 'queued').map(item => ({ batch, item })) : []);
  while (runningDownloads < CONCURRENCY_LIMIT && queued.length) {
    const { batch, item } = queued.shift();
    runningDownloads += 1;
    batch.status = 'downloading';
    item.status = 'downloading';
    item.progress = 0;
    item.source = 'Menghubungkan...';
    refreshAfterQueueChange();
    downloadTrack(batch, item).finally(() => {
      runningDownloads -= 1;
      updateFinishedBatches();
      refreshAfterQueueChange();
      checkAndProcessQueue();
    });
  }
  updateFinishedBatches();
  refreshAfterQueueChange();
}

async function saveTrackToSelectedFolder(fileId, filename) {
  if (!state.directoryHandle) throw new Error('Folder tujuan belum dipilih. Mulai batch baru dan pilih folder tujuan.');
  const response = await fetch(`/api/files/${encodeURIComponent(fileId)}/download?filename=${encodeURIComponent(filename)}`);
  if (!response.ok) throw new Error('File hasil unduhan tidak dapat diambil dari server.');

  const fileHandle = await state.directoryHandle.getFileHandle(filename, { create: true });
  const writable = await fileHandle.createWritable();
  try {
    if (response.body) await response.body.pipeTo(writable);
    else await writable.write(await response.blob());
  } catch (error) {
    await writable.abort();
    throw error;
  }
}

function downloadTrack(batch, item) {
  return new Promise(resolve => {
    const stream = new EventSource(`/api/download?query=${encodeURIComponent(item.query)}&item_id=${encodeURIComponent(item.id)}`);
    state.activeStreams[item.id] = stream;
    const finish = () => { stream.close(); delete state.activeStreams[item.id]; resolve(); };
    stream.onmessage = event => {
      const data = JSON.parse(event.data);
      if (data.type === 'progress') {
        item.progress = data.progress;
        item.source = data.detail || 'Mengunduh...';
        refreshAfterQueueChange();
      } else if (data.type === 'success') {
        item.progress = 100;
        item.file_id = data.file_id;
        item.filename = data.filename;
        item.source = 'Menyimpan ke folder pilihan...';
        refreshAfterQueueChange();
        stream.close();
        saveTrackToSelectedFolder(data.file_id, data.filename)
          .then(() => {
            item.status = 'completed';
            item.source = data.source || 'Tersimpan di folder pilihan';
          })
          .catch(error => {
            item.status = 'failed';
            item.error = `Gagal menyimpan file: ${error.message}`;
          })
          .finally(() => { refreshAfterQueueChange(); finish(); });
      } else if (data.type === 'error') {
        item.status = 'failed'; item.error = data.error || 'Gagal'; finish();
      }
    };
    stream.onerror = () => {
      if (item.status === 'downloading') { item.status = 'failed'; item.error = 'Koneksi terputus'; finish(); }
    };
  });
}

function retryItem(batchId, itemId) {
  const batch = state.batches.find(candidate => candidate.id === batchId);
  const item = batch?.items.find(candidate => candidate.id === itemId);
  if (!item) return;
  item.status = 'queued'; item.progress = 0; item.error = null; item.source = null; batch.status = 'downloading';
  refreshAfterQueueChange();
  checkAndProcessQueue();
}

async function startBatch() {
  const name = $('#batchName').value.trim();
  $('#formError').textContent = '';
  if (!name) { $('#formError').textContent = 'Nama batch wajib diisi.'; return; }
  if (!window.showDirectoryPicker) {
    $('#formError').textContent = 'Pilih Chrome atau Edge desktop untuk menyimpan langsung ke folder pilihan.';
    return;
  }
  const button = $('#startBtn'); button.disabled = true;
  try {
    state.directoryHandle = await window.showDirectoryPicker({ mode: 'readwrite' });
    let queries;
    if (state.mode === 'excel') {
      const file = $('#excelFile').files[0];
      if (!file) throw new Error('Pilih file Excel terlebih dahulu.');
      const form = new FormData(); form.append('file', file);
      queries = (await api('/api/parse-excel', { method: 'POST', body: form })).queries;
    } else queries = $('#queries').value.split(/\r?\n/).map(value => value.trim()).filter(Boolean);
    if (!queries.length) throw new Error('Masukkan minimal satu judul atau URL.');
    const id = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
    const batch = { id, name, status: 'queued', created_at: new Date().toISOString(), items: queries.map((query, index) => ({ id: `${id}_${index}`, query, status: 'queued', progress: 0, error: null, source: null })) };
    state.batches.unshift(batch);
    $('#queries').value = ''; $('#excelFile').value = '';
    refreshAfterQueueChange();
    toast('Batch dimulai');
    openBatch(id);
    checkAndProcessQueue();
  } catch (error) { $('#formError').textContent = error.message; }
  finally { button.disabled = false; }
}

function createLogHtml(log) {
  const time = log.created_at ? new Date(log.created_at).toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '--:--:--';
  return `<div class="log-entry ${esc(log.level || 'info')}"><span class="time">[${time}]</span><span class="msg">${esc(log.message)}</span>${log.detail ? `<span class="detail">${esc(log.detail)}</span>` : ''}</div>`;
}

function connectLogsSocket() {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  const socket = new WebSocket(`${proto}://${location.host}/ws/logs`);
  socket.onmessage = event => {
    const consoleEl = $('#mainLogConsole');
    consoleEl.insertAdjacentHTML('beforeend', createLogHtml(JSON.parse(event.data)));
    while (consoleEl.children.length > 300) consoleEl.firstChild.remove();
    consoleEl.scrollTop = consoleEl.scrollHeight;
  };
  socket.onclose = () => setTimeout(connectLogsSocket, 3000);
}

function showPage(page) {
  state.page = page;
  document.querySelectorAll('.app-page').forEach(section => { section.hidden = section.id !== `${page}Page`; });
  document.querySelectorAll('.nav').forEach(nav => nav.classList.toggle('active', nav.id === `nav${page[0].toUpperCase()}${page.slice(1)}`));
  if (page === 'dashboard') requestAnimationFrame(adjustActivityHeight);
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

$('#tabManual').onclick = () => setMode('manual');
$('#tabExcel').onclick = () => setMode('excel');
$('#startBtn').onclick = startBatch;
$('#closeDetail').onclick = () => { $('#detail').hidden = true; state.selected = null; };
$('#newBatchTop').onclick = () => { showPage('dashboard'); $('.create').scrollIntoView({ behavior: 'smooth' }); };
$('#downloadsNewBatch').onclick = () => { showPage('dashboard'); $('.create').scrollIntoView({ behavior: 'smooth' }); };
$('#navDashboard').onclick = () => showPage('dashboard');
$('#navDownloads').onclick = () => showPage('downloads');
$('#navLibrary').onclick = () => showPage('library');
$('#navLogs').onclick = () => showPage('logs');
$('#clearLogsBtn').onclick = async () => {
  try { await api('/api/logs/clear', { method: 'POST' }); $('#mainLogConsole').innerHTML = ''; toast('Logs berhasil dihapus'); }
  catch (error) { toast(error.message, true); }
};

const dropzone = $('#dropzone');
['dragenter', 'dragover'].forEach(eventName => dropzone.addEventListener(eventName, event => { event.preventDefault(); dropzone.classList.add('dragging'); }));
['dragleave', 'drop'].forEach(eventName => dropzone.addEventListener(eventName, event => { event.preventDefault(); dropzone.classList.remove('dragging'); }));
dropzone.addEventListener('drop', event => { if (event.dataTransfer.files[0]) $('#excelFile').files = event.dataTransfer.files; });

loadState();
renderAll();
setMode('manual');
connectLogsSocket();
window.addEventListener('resize', adjustActivityHeight);
new ResizeObserver(adjustActivityHeight).observe($('.panel.create'));
checkAndProcessQueue();
