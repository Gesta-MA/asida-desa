const $ = selector => document.querySelector(selector);
const CHAT_STORAGE_KEY = 'asida-chat-history';
const DRAFT_STORAGE_KEY = 'asida-local-drafts';
const WELCOME = 'Halo! Selamat datang di ASIDA 👋\n\nSaya Asisten Cerdas Desa yang siap membantu kebutuhan administrasi Anda.\n\nAda yang bisa saya bantu hari ini?';
let services = [];
let conversations = loadStored(CHAT_STORAGE_KEY, []);
let currentConversationId = conversations[0]?.id || null;

function loadStored(key, fallback) {
  try {
    const value = JSON.parse(localStorage.getItem(key) || 'null');
    return Array.isArray(value) ? value : fallback;
  } catch {
    return fallback;
  }
}

function saveConversations() {
  localStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(conversations));
}

function escapeHtml(value = '') {
  return String(value).replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[char]));
}

function formatReply(value = '') {
  return escapeHtml(value)
    .replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')
    .replace(/\*([^*]+)\*/g, '<em>$1</em>')
    .replace(/_([^_]+)_/g, '<em>$1</em>')
    .replace(/\n/g, '<br>');
}

async function readResponse(response) {
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || 'Permintaan belum dapat diproses.');
  return data;
}

function ensureConversation() {
  let conversation = conversations.find(item => item.id === currentConversationId);
  if (!conversation) {
    conversation = { id: String(Date.now()), title: 'Percakapan baru', messages: [] };
    conversations.unshift(conversation);
    currentConversationId = conversation.id;
  }
  return conversation;
}

function renderMessages() {
  const conversation = conversations.find(item => item.id === currentConversationId);
  const messages = conversation?.messages || [];
  const container = $('#messages');
  container.innerHTML = '';
  if (!messages.length) {
    container.innerHTML = `<div class="message bot"><span class="msg-avatar">A</span><div class="msg-content">${formatReply(WELCOME)}</div></div>`;
  } else {
    messages.forEach(message => appendMessage(message.text, message.role, false));
  }
  container.scrollTop = container.scrollHeight;
  renderConversationList();
}

function appendMessage(text, role, scroll = true) {
  const node = document.createElement('div');
  node.className = `message ${role}`;
  node.innerHTML = `${role === 'bot' ? '<span class="msg-avatar">A</span>' : '<span class="user-msg-avatar">W</span>'}<div class="msg-content">${formatReply(text)}</div>`;
  $('#messages').appendChild(node);
  if (scroll) $('#messages').scrollTop = $('#messages').scrollHeight;
}

function renderConversationList() {
  const container = $('#conversationList');
  if (!container) return;
  container.innerHTML = conversations.length ? conversations.map(conversation =>
    `<button class="conversation-item${conversation.id === currentConversationId ? ' active' : ''}" data-conversation="${escapeHtml(conversation.id)}">${escapeHtml(conversation.title)}</button>`
  ).join('') : '<div class="history-empty">Belum ada percakapan</div>';
  container.querySelectorAll('[data-conversation]').forEach(button => {
    button.addEventListener('click', () => {
      currentConversationId = button.dataset.conversation;
      renderMessages();
    });
  });
}

function startNewConversation() {
  const hasMessages = conversations.some(item => item.id === currentConversationId && item.messages.length);
  if (hasMessages && !window.confirm('Mulai percakapan baru? Percakapan ini tetap tersimpan di riwayat.')) return;
  currentConversationId = String(Date.now());
  conversations.unshift({ id: currentConversationId, title: 'Percakapan baru', messages: [] });
  saveConversations();
  renderMessages();
  $('#chatInput').focus();
}

async function loadServices() {
  const grid = $('#serviceGrid');
  try {
    const response = await fetch('/api/services');
    services = await readResponse(response);
    if (!services.length) {
      grid.innerHTML = '<div class="empty-state">Informasi layanan belum tersedia. Silakan konfirmasi layanan kepada petugas desa.</div>';
    } else {
      grid.innerHTML = services.map((service, index) => `
        <article class="service-card">
          <div class="service-icon">${['⌂', '▣', '▤', '♡', '✳'][index % 5]}</div>
          <small>${escapeHtml(service.category || 'Layanan umum')}</small>
          <h3>${escapeHtml(service.name)}</h3>
          <p>${escapeHtml(service.description)}</p>
          ${service.is_demo ? '<span class="service-demo">Data simulasi · perlu verifikasi</span>' : ''}
          <details class="service-details"><summary>Lihat detail</summary>
            <div><b>Persyaratan</b><p>${escapeHtml(service.requirements || 'Belum tersedia pada basis pengetahuan.')}</p>
            <b>Langkah pelayanan</b><p>${escapeHtml(service.steps || 'Belum tersedia pada basis pengetahuan.')}</p>
            <small>Sumber: ${escapeHtml(service.source || 'Belum dicantumkan')}</small></div>
          </details>
          <button class="service-ask" data-service="${escapeHtml(service.id)}">Tanyakan kepada ASIDA →</button>
        </article>`).join('');
    }
    $('#serviceSelect').innerHTML = '<option value="">Pilih layanan</option>' +
      services.map(service => `<option value="${escapeHtml(service.id)}">${escapeHtml(service.name)}</option>`).join('');
    $('#serviceCount').textContent = String(services.length);
    grid.querySelectorAll('[data-service]').forEach(button => button.addEventListener('click', () => {
      const service = services.find(item => String(item.id) === button.dataset.service);
      if (!service) return;
      $('#chatInput').value = `Apa persyaratan ${service.name} dan bagaimana langkahnya?`;
      $('#chat').scrollIntoView({ behavior: 'smooth' });
      $('#chatInput').focus();
    }));
  } catch (error) {
    grid.innerHTML = `<div class="empty-state">Katalog layanan belum dapat dimuat. ${escapeHtml(error.message)}</div>`;
  }
}

async function sendMessage(text) {
  const message = text.trim();
  if (!message) return;
  const conversation = ensureConversation();
  conversation.messages.push({ role: 'user', text: message });
  if (conversation.title === 'Percakapan baru') conversation.title = message.slice(0, 32);
  saveConversations();
  $('#chatInput').value = '';
  appendMessage(message, 'user');
  renderConversationList();
  const submit = $('#chatForm').querySelector('button');
  submit.disabled = true;
  submit.textContent = '…';
  const waiting = document.createElement('div');
  waiting.className = 'message bot';
  waiting.innerHTML = '<span class="msg-avatar">A</span><div class="msg-content"><span class="typing-text">ASIDA sedang mencari informasi</span><span class="typing-dots">•••</span></div>';
  $('#messages').appendChild(waiting);
  $('#messages').scrollTop = $('#messages').scrollHeight;

  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message })
    });
    const data = await readResponse(response);
    conversation.messages.push({ role: 'bot', text: data.reply });
  } catch (error) {
    conversation.messages.push({ role: 'bot', text: `Maaf, pesan belum dapat diproses. ${error.message} Silakan coba kembali atau hubungi petugas desa.` });
  } finally {
    saveConversations();
    submit.disabled = false;
    submit.textContent = '➤';
  }
  if (currentConversationId === conversation.id) renderMessages();
}

function renderDashboard() {
  const drafts = loadStored(DRAFT_STORAGE_KEY, []);
  $('#dashboardDate').textContent = new Intl.DateTimeFormat('id-ID', {
    weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'
  }).format(new Date());
  $('#draftCount').textContent = String(drafts.length);
  $('#latestStatus').textContent = drafts[0]?.status || 'Belum ada';
  const container = $('#recentApplications');
  if (!drafts.length) {
    container.innerHTML = '<div class="dashboard-empty"><span>▧</span><b>Belum ada draf pengajuan</b><small>Draf yang berhasil disimpan akan muncul di sini.</small></div>';
    return;
  }
  container.innerHTML = drafts.slice(0, 3).map(draft => `
    <div class="recent-application"><span class="recent-service-icon">▤</span>
      <div><b>${escapeHtml(draft.service_name)}</b><small>#${escapeHtml(draft.id)} · ${escapeHtml(draft.date)}</small></div>
      <span class="status-pill">${escapeHtml(draft.status)}</span>
    </div>`).join('');
}

$('#chatForm').addEventListener('submit', event => {
  event.preventDefault();
  sendMessage($('#chatInput').value);
});
document.querySelectorAll('[data-prompt]').forEach(button => {
  button.addEventListener('click', () => sendMessage(button.dataset.prompt));
});
$('#newChat').addEventListener('click', startNewConversation);
$('#clearChat').addEventListener('click', () => {
  const conversation = conversations.find(item => item.id === currentConversationId);
  if (!conversation?.messages.length) return;
  if (!window.confirm('Hapus seluruh pesan dalam percakapan ini?')) return;
  conversations = conversations.filter(item => item.id !== currentConversationId);
  currentConversationId = conversations[0]?.id || null;
  saveConversations();
  renderMessages();
});
$('#draftForm').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const fields = Object.fromEntries(new FormData(form).entries());
  fields.service_id = Number(fields.service_id);
  const status = $('#draftStatus');
  const submit = form.querySelector('button[type="submit"]');
  submit.disabled = true;
  status.classList.remove('is-success', 'is-error');
  status.textContent = 'Menyimpan draf...';
  try {
    const response = await fetch('/api/applications/draft', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(fields)
    });
    const data = await readResponse(response);
    const drafts = loadStored(DRAFT_STORAGE_KEY, []);
    const service = services.find(item => item.id === fields.service_id);
    drafts.unshift({
      id: data.id,
      service_name: service?.name || 'Layanan desa',
      status: 'Menunggu pemeriksaan',
      date: new Intl.DateTimeFormat('id-ID', { day: 'numeric', month: 'short', year: 'numeric' }).format(new Date())
    });
    localStorage.setItem(DRAFT_STORAGE_KEY, JSON.stringify(drafts));
    status.classList.add('is-success');
    status.textContent = `✓ ${data.message} Nomor draf: #${data.id}`;
    form.reset();
    renderDashboard();
  } catch (error) {
    status.classList.add('is-error');
    status.textContent = `Gagal menyimpan: ${error.message}`;
  } finally {
    submit.disabled = false;
  }
});
$('#menuBtn').addEventListener('click', () => document.querySelector('.topbar nav').classList.toggle('open'));

renderMessages();
renderDashboard();
loadServices();
