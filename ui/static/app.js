// ============================================================
// State
// ============================================================
let chats = JSON.parse(localStorage.getItem('dt-chats') || '[]');
let activeChatId = chats.length > 0 ? chats[0].id : null;
let models = [];
let selectedModel = 'llama3.2:latest';
let isProcessing = false;
let sidebarOpen = true;
let timers = {};
let timerInterval = null;

// ============================================================
// Model Info
// ============================================================
const MODEL_INFO = {
  'llama3.2:latest': { desc: 'Modelo eficiente de Meta. Buen balance calidad/velocidad.', tag: 'Rec', tagClass: 'tag-rec' },
  'llama3.2': { desc: 'Modelo eficiente de Meta.', tag: 'Rec', tagClass: 'tag-rec' },
  'deepseek-coder:latest': { desc: 'Especializado en codigo y matematicas.', tag: 'Codigo', tagClass: 'tag-code' },
  'deepseek-coder': { desc: 'Especializado en codigo y matematicas.', tag: 'Codigo', tagClass: 'tag-code' },
  'qwen2.5:3b': { desc: 'Conocimiento general, razonamiento versatil.', tag: 'General', tagClass: 'tag-rec' },
  'qwen2.5:1.5b': { desc: 'Ultra rapido, respaldo.', tag: 'Rapido', tagClass: 'tag-fast' },
  'gemma2:2b': { desc: 'Clasificacion rapida.', tag: 'Clasif', tagClass: 'tag-fast' },
  'phi3:mini': { desc: 'Analisis y critica.', tag: 'Analisis', tagClass: 'tag-reason' },
};

function getModelInfo(name) {
  if (MODEL_INFO[name]) return MODEL_INFO[name];
  const base = name.split(':')[0];
  for (const [k, v] of Object.entries(MODEL_INFO)) {
    if (k.split(':')[0] === base) return v;
  }
  return { desc: 'Modelo de IA local.', tag: '', tagClass: '' };
}

// ============================================================
// Init
// ============================================================
document.addEventListener('DOMContentLoaded', () => {
  loadModels();
  renderHistory();
  renderChat();
  setupInput();
});

function loadModels() {
  fetch('/api/status')
    .then(r => r.json())
    .then(data => {
      if (!data.connected) {
        document.getElementById('connectionStatus').innerHTML = '<span class="status-dot offline"></span><span>Desconectado</span>';
        return;
      }
      models = Object.values(data.models);
      if (models.length > 0) {
        selectedModel = models[0];
        document.getElementById('currentModelName').textContent = selectedModel;
      }
      renderModelList();
    })
    .catch(() => {});
}

function renderModelList() {
  const list = document.getElementById('modelList');
  list.innerHTML = models.map(m => {
    const info = getModelInfo(m);
    const active = m === selectedModel;
    return '<button class="model-option' + (active ? ' active' : '') + '" onclick="selectModel(\'' + m + '\')">' +
      '<div class="mo-icon"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M9 9h6"/><path d="M9 13h4"/></svg></div>' +
      '<div class="mo-info"><div class="mo-name">' + m + (info.tag ? ' <span class="mo-tag ' + info.tagClass + '">' + info.tag + '</span>' : '') + '</div>' +
      '<div class="mo-desc">' + info.desc + '</div></div>' +
      (active ? '<svg class="mo-check" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg>' : '') +
      '</button>';
  }).join('');
}

function selectModel(m) {
  selectedModel = m;
  document.getElementById('currentModelName').textContent = m;
  renderModelList();
  toggleModelDropdown();
}

function toggleModelDropdown() { document.getElementById('modelDropdown').classList.toggle('open'); }
function toggleSettings() { document.getElementById('settingsPanel').classList.toggle('open'); }

function toggleSidebar() {
  sidebarOpen = !sidebarOpen;
  document.getElementById('sidebar').style.display = sidebarOpen ? 'flex' : 'none';
  document.getElementById('sidebarCollapsed').style.display = sidebarOpen ? 'none' : 'flex';
}

document.getElementById('temperature').addEventListener('input', function() {
  document.getElementById('tempValue').textContent = this.value;
});

document.addEventListener('click', (e) => {
  if (!e.target.closest('.model-selector')) document.getElementById('modelDropdown').classList.remove('open');
  if (!e.target.closest('.chat-item-menu')) closeAllMenus();
});

function closeAllMenus() {
  document.querySelectorAll('.chat-item-dropdown').forEach(d => d.style.display = 'none');
}

// ============================================================
// Timer System (FIXED: safe access to timers)
// ============================================================
const PIPE_MAP = { sup: 'pipe-sup', plan: 'pipe-plan', exec: 'pipe-exec', learn: 'pipe-learn', pres: 'pipe-pres' };

function startTimer(agent) {
  timers[agent] = { start: Date.now(), elapsed: 0 };
}

function stopTimer(agent) {
  if (timers[agent]) {
    timers[agent].elapsed = Date.now() - timers[agent].start;
  }
}

function formatTime(ms) {
  const s = Math.floor(ms / 1000);
  if (s < 60) return s + 's';
  const m = Math.floor(s / 60);
  const rs = s % 60;
  return m + ':' + (rs < 10 ? '0' : '') + rs;
}

function setPipe(agent, status) {
  const id = PIPE_MAP[agent];
  if (!id) return;
  const el = document.getElementById(id);
  if (!el) return;
  el.className = 'pipeline-step ' + status;
  const statusEl = el.querySelector('.pipe-status');

  if (status === 'active') {
    startTimer(agent);
    statusEl.className = 'pipe-status timer-running';
    statusEl.textContent = '0s';
    startTimerUpdates();
  } else if (status === 'done') {
    stopTimer(agent);
    statusEl.className = 'pipe-status timer-done';
    if (timers[agent] && timers[agent].elapsed > 0) {
      statusEl.textContent = formatTime(timers[agent].elapsed);
    } else {
      statusEl.textContent = '-';
    }
    checkAllDone();
  }
}

function resetPipe() {
  timers = {};
  Object.values(PIPE_MAP).forEach(id => {
    const el = document.getElementById(id);
    if (el) {
      el.className = 'pipeline-step';
      el.querySelector('.pipe-status').className = 'pipe-status';
      el.querySelector('.pipe-status').textContent = '';
    }
  });
  stopTimerUpdates();
}

function startTimerUpdates() {
  if (timerInterval) return;
  timerInterval = setInterval(() => {
    Object.keys(timers).forEach(agent => {
      if (timers[agent].elapsed === 0) {
        const id = PIPE_MAP[agent];
        const el = document.getElementById(id);
        if (el && el.classList.contains('active')) {
          const ms = Date.now() - timers[agent].start;
          el.querySelector('.pipe-status').textContent = formatTime(ms);
        }
      }
    });
  }, 1000);
}

function stopTimerUpdates() {
  if (timerInterval) { clearInterval(timerInterval); timerInterval = null; }
}

function checkAllDone() {
  const agentsUsed = Object.keys(timers);
  if (agentsUsed.length === 0) return;
  const allDone = agentsUsed.every(k => timers[k].elapsed > 0);
  if (allDone) stopTimerUpdates();
}

// ============================================================
// Chat History
// ============================================================
function saveChats() {
  try { localStorage.setItem('dt-chats', JSON.stringify(chats)); } catch {}
}

function newChat() {
  const chat = { id: genId(), title: 'Nuevo chat', messages: [], model: selectedModel, created: Date.now() };
  chats.unshift(chat);
  activeChatId = chat.id;
  saveChats();
  renderHistory();
  renderChat();
  document.getElementById('msgInput').focus();
}

function selectChat(id) {
  activeChatId = id;
  renderHistory();
  renderChat();
}

function deleteChat(id) {
  chats = chats.filter(c => c.id !== id);
  if (activeChatId === id) activeChatId = chats.length > 0 ? chats[0].id : null;
  saveChats();
  renderHistory();
  renderChat();
}

function renameChat(id) {
  const chat = chats.find(c => c.id === id);
  if (!chat) return;
  const item = document.querySelector('[data-chat-id="' + id + '"] .ci-title');
  if (!item) return;
  const currentTitle = chat.title;
  item.innerHTML = '<input type="text" class="rename-input" value="' + escapeHtml(currentTitle) + '" maxlength="50">';
  const input = item.querySelector('.rename-input');
  input.focus();
  input.select();
  function finish() {
    const val = input.value.trim();
    if (val && val !== currentTitle) { chat.title = val; saveChats(); }
    renderHistory();
  }
  input.addEventListener('blur', finish);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); input.blur(); }
    if (e.key === 'Escape') { input.value = currentTitle; input.blur(); }
  });
}

function toggleChatMenu(id, e) {
  e.stopPropagation();
  closeAllMenus();
  const menu = document.querySelector('[data-chat-id="' + id + '"] .chat-item-dropdown');
  if (menu) menu.style.display = menu.style.display === 'none' ? 'block' : 'none';
}

function renderHistory() {
  const el = document.getElementById('chatHistory');
  if (chats.length === 0) {
    el.innerHTML = '<p style="font-size:11px;color:var(--text-dim);text-align:center;padding:20px 0">Sin chats</p>';
    return;
  }
  el.innerHTML = chats.map(c => {
    const active = c.id === activeChatId;
    return '<div class="chat-item' + (active ? ' active' : '') + '" data-chat-id="' + c.id + '" onclick="selectChat(\'' + c.id + '\')">' +
      '<svg class="ci-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/></svg>' +
      '<span class="ci-title">' + escapeHtml(c.title) + '</span>' +
      '<div class="chat-item-menu">' +
        '<button class="ci-menu-btn" onclick="toggleChatMenu(\'' + c.id + '\', event)">' +
          '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>' +
        '</button>' +
        '<div class="chat-item-dropdown" style="display:none">' +
          '<button onclick="event.stopPropagation();renameChat(\'' + c.id + '\')">Renombrar</button>' +
          '<div class="menu-divider"></div>' +
          '<button class="menu-delete" onclick="event.stopPropagation();deleteChat(\'' + c.id + '\')">Eliminar</button>' +
        '</div>' +
      '</div></div>';
  }).join('');
}

// ============================================================
// Chat Rendering
// ============================================================
function renderChat() {
  const area = document.getElementById('chatArea');
  const chat = chats.find(c => c.id === activeChatId);
  const msgs = chat ? chat.messages : [];

  if (msgs.length === 0) {
    area.innerHTML = '<div class="chat-inner"><div class="welcome">' +
      '<div class="welcome-icon-wrap"><svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg></div>' +
      '<h2 class="welcome-title">Dream Team AI</h2>' +
      '<p class="welcome-sub">Sistema multi-agente 100% local con Ollama</p>' +
      '<button class="welcome-btn" onclick="newChat()">Iniciar Chat</button></div></div>';
    return;
  }

  let html = '<div class="chat-inner">';
  msgs.forEach((m, i) => {
    if (m.type === 'log') {
      html += '<div class="log-entry"><span class="log-agent ' + (m.agent || '') + '">[' + (m.agent || '').toUpperCase() + (m.model ? ' · ' + m.model.split(':')[0] : '') + ']</span> ' + escapeHtml(m.text) + '</div>';
    } else {
      const isUser = m.role === 'user';
      html += '<div class="message-row ' + m.role + '">' +
        '<div class="msg-avatar">' + (isUser ?
          '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>' :
          '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg>') +
        '</div>' +
        '<div class="msg-content">' +
        '<div class="msg-role">' + (isUser ? 'Tu' : 'Dream Team') + '</div>' +
        '<div class="msg-bubble">' + (isUser ? escapeHtml(m.content) : renderMd(m.content)) + '</div>' +
        '<div class="msg-actions">' +
        '<button class="msg-action-btn" onclick="copyMsg(' + i + ')" title="Copiar"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/></svg></button>' +
        (!isUser ? '<button class="msg-action-btn" onclick="regenMsg(' + i + ')" title="Regenerar"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/></svg></button>' : '') +
        '</div></div></div>';
    }
  });
  html += '</div>';
  area.innerHTML = html;
  area.scrollTop = area.scrollHeight;
}

// ============================================================
// Send Message (FIXED: safe timer access)
// ============================================================
function setupInput() {
  document.getElementById('msgInput').addEventListener('input', () => {
    document.getElementById('sendBtn').disabled = !document.getElementById('msgInput').value.trim() || isProcessing;
  });
}

function handleKeyDown(e) {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
}

function autoResize(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 120) + 'px';
}

async function sendMessage() {
  const input = document.getElementById('msgInput');
  const text = input.value.trim();
  if (!text || isProcessing) return;
  isProcessing = true;
  document.getElementById('sendBtn').disabled = true;
  input.value = '';
  input.style.height = 'auto';

  if (!activeChatId) {
    const c = { id: genId(), title: text.slice(0, 35), messages: [], model: selectedModel, created: Date.now() };
    chats.unshift(c);
    activeChatId = c.id;
    renderHistory();
  }

  const chat = chats.find(c => c.id === activeChatId);
  if (chat && chat.messages.length === 0) {
    chat.title = text.slice(0, 35);
    renderHistory();
  }
  chat.messages.push({ role: 'user', content: text });
  saveChats();
  renderChat();

  const area = document.getElementById('chatArea');
  const inner = area.querySelector('.chat-inner');
  const typingDiv = document.createElement('div');
  typingDiv.id = 'typingIndicator';
  typingDiv.className = 'message-row assistant';
  typingDiv.innerHTML = '<div class="msg-avatar"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg></div><div class="msg-content"><div class="msg-bubble"><div class="typing-wrap"><span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span></div></div></div>';
  inner.appendChild(typingDiv);
  area.scrollTop = area.scrollHeight;

  resetPipe();
  setPipe('sup', 'active');

  try {
    const fastMode = document.getElementById('fastMode').checked;
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: text, fast_mode: fastMode })
    });

    const data = await res.json();
    const t = document.getElementById('typingIndicator');
    if (t) t.remove();

    // Process logs with backend timestamps
    if (data.logs && Array.isArray(data.logs) && data.logs.length > 0) {
      // Step 1: Calculate elapsed time per agent from backend timestamps
      const agentTiming = {};
      data.logs.forEach((l) => {
        if (!l.ts || !l.agent) return;
        if (!agentTiming[l.agent]) agentTiming[l.agent] = { first: l.ts, last: l.ts };
        agentTiming[l.agent].last = l.ts;
      });

      // Step 2: Update pipeline visual with backend times
      Object.keys(agentTiming).forEach((agent) => {
        const g = agentTiming[agent];
        const elapsedMs = Math.round((g.last - g.first) * 1000);
        const id = PIPE_MAP[agent];
        if (id) {
          const el = document.getElementById(id);
          if (el) {
            el.className = 'pipeline-step done';
            const statusEl = el.querySelector('.pipe-status');
            statusEl.className = 'pipe-status timer-done';
            statusEl.textContent = elapsedMs > 0 ? formatTime(elapsedMs) : '-';
          }
        }
      });

      // Step 3: Add log entries with time strings
      data.logs.forEach((l) => {
        const g = agentTiming[l.agent];
        let timeStr = '';
        if (g) {
          const elapsedMs = Math.round((g.last - g.first) * 1000);
          if (elapsedMs > 0) timeStr = ' (' + formatTime(elapsedMs) + ')';
        }
        chat.messages.push({ type: 'log', agent: l.agent, text: l.text + timeStr, model: l.model || '' });
      });

      renderChat();
    }

        if (data.result) {
      chat.messages.push({ role: 'assistant', content: data.result });
    } else if (data.error) {
      chat.messages.push({ role: 'assistant', content: 'Error: ' + data.error });
    }

  } catch (e) {
    const t = document.getElementById('typingIndicator');
    if (t) t.remove();
    chat.messages.push({ role: 'assistant', content: 'Error de conexion: ' + e.message });
  }

  saveChats();
  renderChat();
  isProcessing = false;
  document.getElementById('sendBtn').disabled = !document.getElementById('msgInput').value.trim();
  document.getElementById('msgInput').focus();
}

// ============================================================
// Actions
// ============================================================
function copyMsg(idx) {
  const chat = chats.find(c => c.id === activeChatId);
  if (!chat || !chat.messages[idx]) return;
  navigator.clipboard.writeText(chat.messages[idx].content || '');
}

function regenMsg(idx) {
  if (isProcessing) return;
  const chat = chats.find(c => c.id === activeChatId);
  if (!chat) return;
  let userMsg = '';
  for (let i = idx - 1; i >= 0; i--) {
    if (chat.messages[i].role === 'user') { userMsg = chat.messages[i].content; break; }
  }
  if (!userMsg) return;
  chat.messages = chat.messages.slice(0, idx);
  saveChats();
  renderChat();
  document.getElementById('msgInput').value = userMsg;
  sendMessage();
}

// ============================================================
// Markdown & Utils
// ============================================================
function escapeHtml(t) {
  const d = document.createElement('div');
  d.textContent = t;
  return d.innerHTML;
}

function renderMd(text) {
  let h = escapeHtml(text);
  h = h.replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>');
  h = h.replace(/`([^`]+)`/g, '<code>$1</code>');
  h = h.replace(/^### (.+)$/gm, '<h3>$1</h3>');
  h = h.replace(/^## (.+)$/gm, '<h2>$1</h2>');
  h = h.replace(/^# (.+)$/gm, '<h1>$1</h1>');
  h = h.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  h = h.replace(/\*(.+?)\*/g, '<em>$1</em>');
  h = h.replace(/^&gt; (.+)$/gm, '<blockquote>$1</blockquote>');
  h = h.replace(/^- (.+)$/gm, '<li>$1</li>');
  h = h.replace(/(<li>[\s\S]*?<\/li>)/g, '<ul>$1</ul>');
  h = h.replace(/<\/ul>\s*<ul>/g, '');
  h = h.replace(/\n/g, '<br>');
  return h;
}

function genId() { return Date.now().toString(36) + Math.random().toString(36).slice(2, 8); }
