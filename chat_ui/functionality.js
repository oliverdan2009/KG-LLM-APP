const $chat  = document.getElementById('chat');
const $input = document.getElementById('input');
const $send  = document.getElementById('send');

let conversationId = localStorage.getItem('conversation_id');
if (!conversationId) {
  conversationId = 'web-' + Math.random().toString(36).slice(2);
  localStorage.setItem('conversation_id', conversationId);
}

function escapeHTML(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function addMsg(role, text) {
  const div = document.createElement('div');
  div.className = `msg ${role}`;
  div.innerHTML = `
    <div class="role">${role}</div>
    <div class="bubble">${escapeHTML(text)}</div>
  `;
  $chat.appendChild(div);
  $chat.scrollTop = $chat.scrollHeight;
}

let pendingRow = null;
function showPending() {
  const div = document.createElement('div');
  div.className = 'msg assistant';
  div.innerHTML = `
    <div class="role">assistant</div>
    <div class="bubble"><span class="spinner"></span> thinking…</div>
  `;
  $chat.appendChild(div);
  $chat.scrollTop = $chat.scrollHeight;
  pendingRow = div;
}
function clearPending() {
  if (pendingRow) {
    pendingRow.remove();
    pendingRow = null;
  }
}

async function send() {
  const text = $input.value.trim();
  if (!text) return;

  addMsg('user', text);
  $input.value = '';
  $input.focus();

  $send.disabled = true;
  showPending();

  try {
    const res = await fetch('/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ conversation_id: conversationId, message: text })
    });
    clearPending();
    if (!res.ok) {
      const errText = await res.text();
      addMsg('assistant', 'Error: ' + errText);
    } else {
      const data = await res.json();
      addMsg('assistant', data.reply || '(no reply)');
      
    }
  } catch (e) {
    clearPending();
    addMsg('assistant', 'Network error: ' + (e?.message || e));
  } finally {
    $send.disabled = false;
  }
}

$send.addEventListener('click', send);
$input.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    send();
  }
});

addMsg('assistant', 'Hi! Ask me anything.');
