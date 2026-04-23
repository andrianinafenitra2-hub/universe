// ═══════════════════════════════════════════
// UNIVERSE — Main JS
// ═══════════════════════════════════════════

// ── AI PANEL ──────────────────────────────
let chatHistory = [];

function openAIAssistant() {
  document.getElementById('ai-panel').classList.add('open');
  document.getElementById('ai-overlay').classList.add('open');
}
function closeAIAssistant() {
  document.getElementById('ai-panel').classList.remove('open');
  document.getElementById('ai-overlay').classList.remove('open');
}

async function sendChat() {
  const input = document.getElementById('ai-input');
  const msg = input.value.trim();
  if (!msg) return;
  input.value = '';
  appendMessage('user', msg, '👤');

  const typing = appendMessage('bot', 'Réflexion en cours…', '🤖', 'ai-typing');
  
  try {
    const res = await fetch('/ai/chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ message: msg, history: chatHistory })
    });
    const data = await res.json();
    typing.remove();
    if (data.response) {
      appendMessage('bot', data.response, '🤖');
      chatHistory.push({ role: 'user', content: msg });
      chatHistory.push({ role: 'assistant', content: data.response });
      if (chatHistory.length > 20) chatHistory = chatHistory.slice(-20);
    } else {
      appendMessage('bot', 'Désolé, une erreur est survenue. Réessayez!', '🤖');
    }
  } catch(e) {
    typing.remove();
    appendMessage('bot', 'Erreur de connexion. Vérifiez votre API key Anthropic.', '🤖');
  }
}

function appendMessage(type, text, avatar, extraClass='') {
  const box = document.getElementById('ai-messages');
  const div = document.createElement('div');
  div.className = `ai-msg ${type} ${extraClass}`;
  div.innerHTML = `<span class="msg-avatar">${avatar}</span><div class="msg-bubble">${text.replace(/\n/g, '<br>')}</div>`;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
  return div;
}

function quickChat(msg) {
  document.getElementById('ai-input').value = msg;
  sendChat();
}

// ── SUGGEST MODAL ─────────────────────────
function openSuggestModal() {
  document.getElementById('suggest-modal').style.display = 'flex';
}
function closeSuggestModal() {
  document.getElementById('suggest-modal').style.display = 'none';
  document.getElementById('suggest-results').style.display = 'none';
}

async function getSuggestions() {
  const interests = document.getElementById('s-interests').value.trim();
  const budget = document.getElementById('s-budget').value;
  const level = document.getElementById('s-level').value;

  if (!interests) {
    document.getElementById('s-interests').focus();
    return;
  }

  const btn = document.getElementById('suggest-btn');
  btn.textContent = '⏳ Analyse en cours…';
  btn.disabled = true;

  try {
    const res = await fetch('/ai/suggest', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ interests, budget, level })
    });
    const data = await res.json();
    renderSuggestions(data);
  } catch(e) {
    alert('Erreur lors de la suggestion. Vérifiez votre clé API Anthropic.');
  }

  btn.textContent = '🔮 Obtenir mes suggestions IA';
  btn.disabled = false;
}

function renderSuggestions(data) {
  const box = document.getElementById('suggest-results');
  box.style.display = 'block';

  if (data.error) {
    box.innerHTML = `<p style="color:var(--danger)">Erreur: ${data.error}</p>`;
    return;
  }

  let html = '';
  (data.suggestions || []).forEach((s, i) => {
    const link = s.id ? `<a href="/university/${s.id}" class="btn-primary btn-sm" style="display:inline-flex;margin-top:.5rem">Voir l'université →</a>` : '';
    html += `
    <div class="suggest-card" style="animation: fadeUp .4s ease ${i * 0.1}s both">
      <div class="suggest-card-header">
        <span class="suggest-name">${s.name}</span>
        <span class="suggest-score">Match: ${s.match_score}%</span>
      </div>
      <div class="suggest-highlight">✦ ${s.highlight}</div>
      <p class="suggest-reason">${s.reason}</p>
      ${link}
    </div>`;
  });

  if (data.advice) {
    html += `<div class="suggest-advice"><strong>💡 Conseil IA :</strong> ${data.advice}</div>`;
  }

  box.innerHTML = html;
}

// ── STAGGERED CARD ANIMATION ──────────────
function animateCards() {
  document.querySelectorAll('.uni-card').forEach((card, i) => {
    card.style.animationDelay = `${i * 0.07}s`;
  });
}

// Close modal on backdrop click
document.addEventListener('click', (e) => {
  const modal = document.getElementById('suggest-modal');
  if (modal && e.target === modal) closeSuggestModal();
});

// Init
document.addEventListener('DOMContentLoaded', () => {
  animateCards();
});
