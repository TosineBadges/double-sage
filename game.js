function escapeHtml(str) {
  return String(str == null ? '' : str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
// --- REACTIVE CYBER-SAGE AVATARS (HTML5 CANVAS - 100% CRASH-PROOF) ---
const AVATAR_PROFILES = {
  white_man: { label: 'White Man', skin: '#f5cbb0', hair: '#3b2f2f', accent: '#38bdf8', isWoman: false },
  white_woman: { label: 'White Lady', skin: '#f8d5be', hair: '#5c3a21', accent: '#facc15', isWoman: true },
  black_man: { label: 'Black Man', skin: '#6f442a', hair: '#141414', accent: '#38bdf8', isWoman: false },
  black_woman: { label: 'Black Lady', skin: '#7c4d30', hair: '#141414', accent: '#facc15', isWoman: true }
};
function getAvatarSrc(key, mood) {
  const p = AVATAR_PROFILES[key] || AVATAR_PROFILES.white_man;
  const state = mood || 'neutral';
  const c = document.createElement('canvas');
  c.width = 120;
  c.height = 120;
  const ctx = c.getContext('2d');

  const ringColor = (state === 'winning' || state === 'champion') ? '#facc15' : (state === 'losing' ? '#ef4444' : p.accent);

  // Background circle
  ctx.fillStyle = '#0f172a';
  ctx.fillRect(0, 0, 120, 120);
  ctx.beginPath();
  ctx.arc(60, 60, 56, 0, Math.PI * 2);
  ctx.fillStyle = '#1e293b';
  ctx.fill();
  ctx.lineWidth = 5;
  ctx.strokeStyle = ringColor;
  ctx.stroke();

  // Long hair back for ladies
  if (p.isWoman) {
    ctx.fillStyle = p.hair;
    ctx.beginPath();
    ctx.roundRect(28, 46, 64, 60, 24);
    ctx.fill();
  }

  // Shoulders / Armor
  ctx.fillStyle = p.accent;
  ctx.beginPath();
  ctx.arc(60, 118, 36, Math.PI, 0);
  ctx.fill();

  // Neck
  ctx.fillStyle = p.skin;
  ctx.fillRect(51, 70, 18, 18);

  // Head
  ctx.beginPath();
  ctx.ellipse(60, 52, 23, 27, 0, 0, Math.PI * 2);
  ctx.fill();

  // Top Hair
  ctx.fillStyle = p.hair;
  ctx.beginPath();
  ctx.arc(60, 44, 24, Math.PI, 0);
  ctx.fill();

  // Eyes, Brows & Mouth by Mood
  ctx.strokeStyle = '#0f172a';
  ctx.fillStyle = '#0f172a';
  ctx.lineWidth = 3;
  ctx.lineCap = 'round';

  if (state === 'losing') {
    // Worried brows
    ctx.beginPath(); ctx.moveTo(44, 44); ctx.lineTo(54, 47); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(76, 44); ctx.lineTo(66, 47); ctx.stroke();
    // Wide eyes
    ctx.beginPath(); ctx.arc(51, 52, 3.5, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(69, 52, 3.5, 0, Math.PI * 2); ctx.fill();
    // Frown
    ctx.beginPath(); ctx.arc(60, 68, 7, Math.PI * 1.15, Math.PI * 1.85); ctx.stroke();
    // Sweat drop
    ctx.fillStyle = '#38bdf8';
    ctx.beginPath(); ctx.arc(83, 46, 4, 0, Math.PI * 2); ctx.fill();
  } else if (state === 'winning' || state === 'champion') {
    // Happy curved eyes
    ctx.beginPath(); ctx.arc(51, 52, 4.5, Math.PI, 0); ctx.stroke();
    ctx.beginPath(); ctx.arc(69, 52, 4.5, Math.PI, 0); ctx.stroke();
    // Big beaming grin
    ctx.fillStyle = '#ffffff';
    ctx.beginPath(); ctx.arc(60, 61, 10, 0, Math.PI); ctx.closePath(); ctx.fill(); ctx.stroke();
  } else {
    // Calm neutral eyes & smile
    ctx.beginPath(); ctx.arc(51, 52, 3.2, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(69, 52, 3.2, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(60, 61, 7, 0.15 * Math.PI, 0.85 * Math.PI); ctx.stroke();
  }

  // Cyber visor frame
  ctx.strokeStyle = ringColor;
  ctx.lineWidth = 2.2;
  ctx.strokeRect(38, 45, 44, 12);

  // Golden Crown for Champion
  if (state === 'champion') {
    ctx.fillStyle = '#facc15';
    ctx.strokeStyle = '#92400e';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(42, 24);
    ctx.lineTo(47, 11);
    ctx.lineTo(60, 19);
    ctx.lineTo(73, 11);
    ctx.lineTo(78, 24);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }

  return c.toDataURL('image/png');
}

function getSelectedAvatar() {
  const saved = localStorage.getItem('ds_player_avatar');
  return AVATAR_PROFILES[saved] ? saved : 'white_man';
}

function pickSageAvatar(k) {
  if (!AVATAR_PROFILES[k]) return;
  localStorage.setItem('ds_player_avatar', k);
  document.querySelectorAll('[data-av]').forEach(function(btn) {
    btn.classList.toggle('selected', btn.getAttribute('data-av') === k);
  });
}

function initAvatarPickers() {
  document.querySelectorAll('[data-av-img]').forEach(function(img) {
    const k = img.getAttribute('data-av-img');
    img.src = getAvatarSrc(k, 'neutral');
  });
  pickSageAvatar(getSelectedAvatar());
}
// --- AUDIO ENGINE ---
let audioPrefs = {
  music: localStorage.getItem('ds_aud_music') !== 'off',
  sfx: localStorage.getItem('ds_aud_sfx') !== 'off',
  voice: localStorage.getItem('ds_aud_voice') !== 'off',
  vol: parseInt(localStorage.getItem('ds_aud_vol') || '70', 10)
};
let musicEnabled = audioPrefs.music;
let botVoiceEnabled = audioPrefs.voice;
let masterVol = audioPrefs.vol / 100;

function startThemeAudio() {
  if (!audioPrefs.music || audioPrefs.vol === 0) return;
  const bg = document.getElementById('bgMusic');
  if (bg) {
    bg.volume = Math.max(0, Math.min(1, (audioPrefs.vol / 100) * 0.5));
    const p = bg.play();
    if (p !== undefined) p.catch(function() {});
  }
}
function syncAudioUi() {
  const mBtn = document.getElementById('btnToggleMusic');
  const sBtn = document.getElementById('btnToggleSfx');
  const vBtn = document.getElementById('btnToggleVoice');
  const slider = document.getElementById('masterVolumeSlider');
  const lbl = document.getElementById('masterVolumeLabel');

  if (mBtn) {
    mBtn.textContent = '';
    mBtn.classList.toggle('on', !!audioPrefs.music);
  }
  if (sBtn) {
    sBtn.textContent = '';
    sBtn.classList.toggle('on', !!audioPrefs.sfx);
  }
  if (vBtn) {
    vBtn.textContent = '';
    vBtn.classList.toggle('on', !!audioPrefs.voice);
  }
  if (slider) {
    slider.value = audioPrefs.vol;
    slider.style.background = 'linear-gradient(90deg,#38bdf8 0%,#facc15 ' + audioPrefs.vol + '%,#1e293b ' + audioPrefs.vol + '%)';
  }
  if (lbl) lbl.textContent = audioPrefs.vol + '%';
  musicEnabled = audioPrefs.music;
  botVoiceEnabled = audioPrefs.voice;
  masterVol = audioPrefs.vol / 100;

  const bg = document.getElementById('bgMusic');
  if (bg) {
    bg.volume = Math.max(0, Math.min(1, masterVol * 0.5));
    if (audioPrefs.music && audioPrefs.vol > 0) {
      bg.play().catch(function() {});
    } else {
      bg.pause();
    }
  }
}

function toggleAudioChannel(channel) {
  audioPrefs[channel] = !audioPrefs[channel];
  localStorage.setItem('ds_aud_' + channel, audioPrefs[channel] ? 'on' : 'off');
  if (channel === 'voice' && !audioPrefs.voice && 'speechSynthesis' in window) {
    window.speechSynthesis.cancel();
  }
  syncAudioUi();
}

function setMasterVolume(val) {
  audioPrefs.vol = Math.max(0, Math.min(100, parseInt(val, 10) || 0));
  localStorage.setItem('ds_aud_vol', String(audioPrefs.vol));
  syncAudioUi();
}
document.addEventListener('pointerdown', function() {
  const bg = document.getElementById('bgMusic');
  if (musicEnabled && bg && bg.paused) startThemeAudio();
}, { once: true });

function toggleMusic() {
  musicEnabled = !musicEnabled;
  const btn = document.getElementById('musicToggleBtn');
  const bg = document.getElementById('bgMusic');
  if (btn) btn.textContent = musicEnabled ? '🎵 Music: ON' : '🎵 Music: OFF';
  if (musicEnabled) startThemeAudio();
  else if (bg) bg.pause();
}

function setMasterVol(v) {
  const bg = document.getElementById('bgMusic');
  if (bg) bg.volume = parseFloat(v);
}

// --- WEB AUDIO SOUND EFFECTS (NO EXTRA FILES) ---
let sfxCtx = null;

function playSfx(type) {
  if (!audioPrefs.sfx || audioPrefs.vol === 0) return;
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    if (!sfxCtx) sfxCtx = new AudioCtx();
    if (sfxCtx.state === 'suspended') sfxCtx.resume();

    const now = sfxCtx.currentTime;
    function tone(freq, startOffset, duration, wave, gainVal) {
      const osc = sfxCtx.createOscillator();
      const gain = sfxCtx.createGain();
      osc.type = wave || 'sine';
      osc.frequency.setValueAtTime(freq, now + startOffset);
      gain.gain.setValueAtTime(gainVal || 0.18, now + startOffset);
      gain.gain.exponentialRampToValueAtTime(0.001, now + startOffset + duration);
      osc.connect(gain);
      gain.connect(sfxCtx.destination);
      osc.start(now + startOffset);
      osc.stop(now + startOffset + duration);
    }

    if (type === 'correct') {
      tone(523.25, 0.00, 0.14, 'triangle', 0.22); // C5
      tone(659.25, 0.11, 0.16, 'triangle', 0.22); // E5
      tone(783.99, 0.22, 0.28, 'triangle', 0.25); // G5
    } else if (type === 'wrong') {
      tone(190, 0.00, 0.18, 'sawtooth', 0.18);
      tone(145, 0.15, 0.28, 'sawtooth', 0.20);
    } else if (type === 'tick') {
      tone(880, 0.00, 0.06, 'sine', 0.14);
    } else if (type === 'fanfare') {
      tone(523.25, 0.00, 0.14, 'triangle', 0.22);
      tone(659.25, 0.12, 0.14, 'triangle', 0.22);
      tone(783.99, 0.24, 0.14, 'triangle', 0.22);
      tone(1046.5, 0.36, 0.42, 'triangle', 0.28);
    }
  } catch (e) {}
}

function handleSongUpload(inp) {
  const files = inp && inp.files;
  if (!files || !files.length) return;
  const bg = document.getElementById('bgMusic');
  bg.src = URL.createObjectURL(files.item(0));
  bg.loop = true;
  if (musicEnabled) bg.play().catch(function() {});
  const resetBtn = document.getElementById('resetThemeBtn');
  if (resetBtn) resetBtn.classList.remove('hidden');
}

// --- SAGE FEMALE VOICE READER ---
function toggleBotVoice() {
  botVoiceEnabled = !botVoiceEnabled;
  const btn = document.getElementById('voiceToggleBtn');
  if (btn) btn.textContent = botVoiceEnabled ? '🗣️ Voice: ON' : '🗣️ Voice: OFF';
  if (!botVoiceEnabled && 'speechSynthesis' in window) {
    window.speechSynthesis.cancel();
  }
}

function getFemaleEnglishVoice() {
  if (!('speechSynthesis' in window)) return null;
  const voices = window.speechSynthesis.getVoices() || [];
  const femaleHints = ['female', 'samantha', 'victoria', 'karen', 'moira', 'tessa', 'zira', 'hazel', 'susan', 'aria', 'jenny', 'natasha', 'libby', 'sonia'];
  for (let i = 0; i < voices.length; i++) {
    const v = voices.at(i);
    const nameLow = (v.name || '').toLowerCase();
    if ((v.lang || '').toLowerCase().indexOf('en') === 0 && femaleHints.some(function(h) { return nameLow.indexOf(h) !== -1; })) {
      return v;
    }
  }
  return voices.find(function(v) { return (v.lang || '').toLowerCase().indexOf('en') === 0; }) || null;
}

function unlockSpeechEngine() {
  if (!('speechSynthesis' in window)) return;
  try {
    if (window.speechSynthesis.paused) window.speechSynthesis.resume();
  } catch (e) {}
}
function speakSageQuestion(text) {
  if (!text) return;
  if (typeof botVoiceEnabled !== 'undefined' && !botVoiceEnabled) return;
  if (!('speechSynthesis' in window)) return;

  try {
    window.speechSynthesis.cancel();
    setTimeout(function() {
      const bg = document.getElementById('bgMusic');
      const prevVol = bg ? bg.volume : 0.35;
      if (bg && !bg.paused) bg.volume = Math.min(prevVol, 0.08);

      const utter = new SpeechSynthesisUtterance(String(text));
      const voice = (typeof getFemaleEnglishVoice === 'function') ? getFemaleEnglishVoice() : null;
      if (voice) utter.voice = voice;
      utter.lang = 'en-US';
      utter.volume = Math.max(0, Math.min(1, audioPrefs.vol / 100));
      utter.rate = 0.94;

      
      
      utter.pitch = 1.12;
      utter.onend = function() { if (bg && !bg.paused) bg.volume = prevVol; };
      utter.onerror = function() { if (bg && !bg.paused) bg.volume = prevVol; };

      window.speechSynthesis.speak(utter);
    }, 60);
  } catch (e) {}
}


function speakSpellingWord(rawQ, wordAns) {
  const word = String(wordAns || '').trim();
  const qStr = String(rawQ || '').trim();
  let sentence = '';
  const dashIdx = qStr.indexOf('—');
  const hyphenIdx = qStr.indexOf(' - ');
  if (dashIdx !== -1) sentence = qStr.slice(dashIdx + 1).trim();
  else if (hyphenIdx !== -1) sentence = qStr.slice(hyphenIdx + 3).trim();

  const promptText = sentence
    ? ('Spell the word: ' + word + '. ' + sentence + '. Once again, spell: ' + word)
    : ('Spell the word: ' + word + '. Once again: ' + word);
  speakSageQuestion(promptText);
}
function replayBotAudio() {
  if (!botState) return;
  unlockSpeechEngine();
  const isSpell = (botState.style === 'spelling' || (!botState.isBoss && !botState.isTourney && String((document.getElementById('botPackSelect') || {}).value || '').indexOf('spell') !== -1));
  if (isSpell) speakSpellingWord(botState.currentQ, botState.currentA);
  else speakSageQuestion(botState.currentQ);
}

async function speakMpSpellingFromServer(code) {
  try {
    const url = '/api/pronounce/' + encodeURIComponent(code) + '?pid=' + encodeURIComponent(myPlayerId) + '&sec=' + encodeURIComponent(myPlayerSecret);
    const res = await fetch(url).then(function(r) { return r.json(); });
    if (res.ok && res.speech) speakSageQuestion(res.speech);
  } catch (e) {}
}

function replayMpAudio() {
  const room = window.lastRoomData;
  if (!room || room.phase !== 'answering') return;
  unlockSpeechEngine();
  const isSpellRoom = (room.mode === 'spelling_duel' || room.mode === 'spelling_umpire');
  if (isSpellRoom) {
    if (room.answer) speakSpellingWord(room.question, room.answer);
    else speakMpSpellingFromServer(room.code);
  } else {
    speakSageQuestion(room.question);
  }
}
if ('speechSynthesis' in window) {
  window.speechSynthesis.onvoiceschanged = function() { getFemaleEnglishVoice(); };
}


function resetDefaultTheme() {
  const inp = document.getElementById('songUploadInput');
  if (inp) inp.value = '';
  const bg = document.getElementById('bgMusic');
  bg.pause();
  bg.src = '/theme.mp3';
  bg.loop = true;
  bg.load();
  if (musicEnabled) bg.play().catch(function() {});
  const resetBtn = document.getElementById('resetThemeBtn');
  if (resetBtn) resetBtn.classList.add('hidden');
}

// --- AI & MATH ANSWER HELPER ---
const FACT_BANK = {
  'president of nigeria': 'Bola Ahmed Tinubu',
  'capital of nigeria': 'Abuja',
  'capital of france': 'Paris',
  'capital of japan': 'Tokyo',
  'capital of uk': 'London',
  'capital of united kingdom': 'London',
  'capital of usa': 'Washington DC',
  'capital of united states': 'Washington DC',
  'president of usa': 'Donald Trump',
  'president of the united states': 'Donald Trump',
  'tallest mountain': 'Mount Everest',
  'largest ocean': 'Pacific Ocean',
  'fastest land animal': 'Cheetah',
  'red planet': 'Mars'
};

async function suggestAnswer(qId, aId, statusId) {
  const qRaw = document.getElementById(qId).value.trim();
  const statusEl = document.getElementById(statusId);
  const ansEl = document.getElementById(aId);
  if (!qRaw) { statusEl.textContent = 'Type a question first.'; return; }

  const lower = qRaw.toLowerCase();
  const personalWords = ['my ', ' me', 'i ', 'mine', 'our ', 'we ', 'nickname', 'favorite', 'favourite', 'birthday', 'crush'];
  for (let i = 0; i < personalWords.length; i++) {
    if (lower.indexOf(personalWords.at(i)) !== -1) {
      statusEl.textContent = '🔒 Personal question detected — enter your own secret answer!';
      return;
    }
  }

  const cleaned = lower.replace('what is', '').replace('calculate', '').replace('solve', '').replace('?', '').replace('=', '').replace(/x/g, '*').trim();
  if (/^[0-9+\-*/().\s]+$/.test(cleaned) && /[0-9]/.test(cleaned)) {
    try {
      const val = Function('return (' + cleaned + ')')();
      if (typeof val === 'number' && isFinite(val)) {
        ansEl.value = String(Number.isInteger(val) ? val : Math.round(val * 100) / 100);
        statusEl.textContent = '✅ Solved math expression!';
        return;
      }
    } catch (e) {}
  }

  for (const k in FACT_BANK) {
    if (lower.indexOf(k) !== -1) {
      ansEl.value = FACT_BANK[k];
      statusEl.textContent = '✅ Suggested factual answer!';
      return;
    }
  }

  statusEl.textContent = '🔍 Searching factual answer...';
  try {
    const query = qRaw.replace(/who is|what is|where is|when was|who was|\?/gi, '').trim();
    const res = await fetch('https://wikipedia.org' + encodeURIComponent(query) + '&format=json&origin=*');
    const data = await res.json();
    const hits = (data.query && data.query.search) || [];
    if (hits.length > 0) {
      let best = hits.at(0).title;
      if (best.toLowerCase().indexOf(query.toLowerCase()) !== -1 && hits.length > 1) {
        best = hits.at(1).title;
      }
      ansEl.value = best.replace(/\(.*?\)/g, '').trim();
      statusEl.textContent = '✅ Suggested from knowledge base!';
    } else {
      statusEl.textContent = 'No exact match — type your answer manually.';
    }
  } catch (e) {
    statusEl.textContent = 'Offline — type your answer manually.';
  }
}

// --- PRO QB STUDIO ---
window.PRO_PACKS = window.PRO_PACKS || {};
const PRO_PACKS = window.PRO_PACKS;
let usedQuestionKeys = {};

function getPackStore() {
  try {
    const raw = JSON.parse(localStorage.getItem('ds_qb_packs_v2') || 'null');
    if (raw && raw.packs && Object.keys(raw.packs).length) return raw;
  } catch (e) {}
  const store = {
    activeId: 'custom_default',
    packs: {
      custom_default: { title: 'My Custom Pack', locked: false, items: [] }
    }
  };
  savePackStore(store);
  return store;
}

function savePackStore(store) {
  localStorage.setItem('ds_qb_packs_v2', JSON.stringify(store));
  renderQB();
}

function openQBModal() {
  renderQB();
  const m = document.getElementById('qbModal');
  if (m) m.classList.remove('hidden');
}

function switchActivePack(packId) {
  const store = getPackStore();
  if (store.packs[packId]) { store.activeId = packId; savePackStore(store); }
}
function createNewPack() {
  const typeSel = document.getElementById('newPackTypeSelect');
  const pType = typeSel ? typeSel.value : 'trivia';
  const label = pType === 'spelling' ? '🐝 Spelling Bee' : '🧠 Trivia';
  const raw = prompt('Enter a name for your new ' + label + ' pack:');
  const name = (raw || '').trim();
  if (!name) return;
  const store = getPackStore();
  if (!store.packs) store.packs = {};
  const pid = 'pack_' + Date.now();
  store.packs[pid] = { title: name, locked: false, items: [], type: pType };
  store.activeId = pid;
  savePackStore(store);
  renderQB();
  if (typeof refreshModePackFilters === 'function') refreshModePackFilters();
}
function renameActivePack() {
  const store = getPackStore();
  const pid = store.activeId;
  const pack = pid && store.packs && store.packs[pid];
  if (!pack) {
    alert('Select a pack first!');
    return;
  }
  if (pack.locked) {
    alert('Official Pro Packs cannot be renamed.');
    return;
  }
  const nextTitle = prompt('Enter a new name for this question pack:', pack.title || '');
  const clean = (nextTitle || '').trim();
  if (!clean) return;
  pack.title = clean.slice(0, 40);
  savePackStore(store);
  renderQB();
  if (typeof refreshModePackFilters === 'function') refreshModePackFilters();
}

function exportActivePackCsv() {
  const store = getPackStore();
  const pid = store.activeId;
  const pack = pid && store.packs && store.packs[pid];
  if (!pack || !Array.isArray(pack.items) || !pack.items.length) {
    alert('This pack has no questions to export yet!');
    return;
  }
  const lines = ['Question,Answer'];
  pack.items.forEach(function(item) {
    const q = '"' + String(item.q || '').replace(/"/g, '""') + '"';
    const a = '"' + String(item.a || '').replace(/"/g, '""') + '"';
    lines.push(q + ',' + a);
  });
  const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
  const a = document.createElement('a');
  const safeName = String(pack.title || 'double_sage_pack').replace(/[^a-zA-Z0-9_\-]+/g, '_');
  a.href = URL.createObjectURL(blob);
  a.download = safeName + '.csv';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
}
function deleteActivePack() {
  const store = getPackStore();
  const ids = Object.keys(store.packs);
  if (ids.length <= 1) { alert('You must keep at least one pack.'); return; }
  if (!confirm('Delete "' + store.packs[store.activeId].title + '"?')) return;
  delete store.packs[store.activeId];
  store.activeId = Object.keys(store.packs).at(0);
  savePackStore(store);
}

function clearCurrentPack() {
  const store = getPackStore();
  const pack = store.packs[store.activeId];
  if (!pack || !pack.items.length) return;
  if (!confirm('Clear all questions in "' + pack.title + '"?')) return;
  pack.items = [];
  savePackStore(store);
}

function addQBItem() {
  const q = document.getElementById('qbQInput').value.trim();
  const a = document.getElementById('qbAInput').value.trim();
  if (!q || !a) return;
  const store = getPackStore();
  store.packs[store.activeId].items.push({ q: q, a: a });
  savePackStore(store);
  document.getElementById('qbQInput').value = '';
  document.getElementById('qbAInput').value = '';
}

function editQBItem(idx) {
  const store = getPackStore();
  const item = store.packs[store.activeId].items.at(idx);
  if (!item) return;
  const newQ = prompt('Edit Question:', item.q);
  if (newQ === null) return;
  const newA = prompt('Edit Answer:', item.a);
  if (newA === null) return;
  if (newQ.trim() && newA.trim()) {
    store.packs[store.activeId].items.splice(idx, 1, { q: newQ.trim(), a: newA.trim() });
    savePackStore(store);
  }
}

function deleteQBItem(idx) {
  const store = getPackStore();
  store.packs[store.activeId].items.splice(idx, 1);
  savePackStore(store);
}
function downloadSampleCSV() {
  const csv = 'Question,Answer\n"Who is the president of Nigeria?","Bola Ahmed Tinubu"\n"What is 25 * 4?","100"\n"What is the capital of Ogun State?","Abeokuta"\n';
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'double_sage_template.csv';
  a.click();
}

function importQBSpreadsheet(inp) {
  const files = inp && inp.files;
  if (!files || !files.length) return;
  const file = files.item(0);
  const statusEl = document.getElementById('importStatusMsg');
  const reader = new FileReader();
  reader.onload = function(e) {
    try {
      let rows = [];
      if (typeof XLSX !== 'undefined') {
        const wb = XLSX.read(new Uint8Array(e.target.result), { type: 'array' });
        const sheet = wb.Sheets[wb.SheetNames.at(0)];
        rows = XLSX.utils.sheet_to_json(sheet, { header: 1 });
      } else {
        const text = new TextDecoder().decode(e.target.result);
        rows = text.split(/\r?\n/).map(function(line) { return line.split(','); });
      }
      const store = getPackStore();
      const pack = store.packs[store.activeId];
      let added = 0;
      rows.forEach(function(row, idx) {
        if (!row || row.length < 2) return;
        const q = String(row.at(0) || '').trim();
        const a = String(row.at(1) || '').trim();
        if (!q || !a) return;
        if (idx === 0 && (q.toLowerCase() === 'question' || q.toLowerCase() === 'q')) return;
        pack.items.push({ q: q, a: a });
        added++;
      });
      savePackStore(store);
      inp.value = '';
      if (statusEl) statusEl.textContent = '✅ Imported ' + added + ' questions!';
    } catch (err) {
      if (statusEl) statusEl.textContent = '❌ Invalid CSV/Excel file.';
    }
  };
  reader.readAsArrayBuffer(file);
}

function redeemPack() {
  const raw = document.getElementById('packCodeInput').value.trim();
  if (!raw) return;
  const upper = raw.toUpperCase();
  const store = getPackStore();
  if (PRO_PACKS[upper]) {
    const p = PRO_PACKS[upper];
    const id = 'pro_' + upper.toLowerCase();
    store.packs[id] = { title: p.title, locked: true, items: p.items.slice() };
    store.activeId = id;
    savePackStore(store);
    alert('Unlocked "' + p.title + '" (' + p.items.length + ' questions)!');
    document.getElementById('packCodeInput').value = '';
    return;
  }
  if (raw.indexOf('DSPACK:') === 0) {
    try {
      const decoded = JSON.parse(atob(raw.slice(7)));
      if (decoded && Array.isArray(decoded.items)) {
        const id = 'pack_' + Date.now();
        store.packs[id] = {
          title: String(decoded.title || 'Unlocked Pro Pack').slice(0, 32),
          locked: Boolean(decoded.locked),
          items: decoded.items.filter(function(x) { return x && x.q && x.a; })
        };
        store.activeId = id;
        savePackStore(store);
        alert('Unlocked "' + store.packs[id].title + '"!');
        document.getElementById('packCodeInput').value = '';
        return;
      }
    } catch (e) {}
  }
  alert('Invalid pack code.');
}

function exportSellablePack() {
  const store = getPackStore();
  const pack = store.packs[store.activeId];
  if (pack.locked) { alert('Commercial pack is locked.'); return; }
  if (!pack.items.length) { alert('Add questions first!'); return; }
  const lockBox = document.getElementById('lockPackCheckbox');
  const lockIt = lockBox ? lockBox.checked : false;
  const code = 'DSPACK:' + btoa(JSON.stringify({ title: pack.title, locked: lockIt, items: pack.items }));
  const box = document.getElementById('exportedPackBox');
  box.value = code;
  box.classList.remove('hidden');
  box.select();
}
const FALLBACK_SPELLING_PACK = {
  name: "🐝 Spelling Bee Pro (100 Words)",
  code: "SPELLPRO",
  items: [
    { q: "Accommodate — The hotel can accommodate two hundred guests.", a: "Accommodate" },
    { q: "Entrepreneur — A young Nigerian entrepreneur launched the tech hub.", a: "Entrepreneur" },
    { q: "Conscientious — She is a conscientious student who checks every detail.", a: "Conscientious" },
    { q: "Embarrassment — He blushed with embarrassment after forgetting the lyrics.", a: "Embarrassment" },
    { q: "Rhythm — The talking drum kept a steady rhythm all night.", a: "Rhythm" },
    { q: "Occurrence — Rain in December is a rare occurrence here.", a: "Occurrence" },
    { q: "Privilege — Representing the country is a great privilege.", a: "Privilege" },
    { q: "Maintenance — Regular generator maintenance prevents sudden breakdowns.", a: "Maintenance" },
    { q: "Questionnaire — Please complete this short customer questionnaire.", a: "Questionnaire" },
    { q: "Pronunciation — Good pronunciation makes spoken English easy to follow.", a: "Pronunciation" },
    { q: "Mischievous — The mischievous puppy hid my left slipper.", a: "Mischievous" },
    { q: "Pharaoh — The ancient Egyptian pharaoh built a massive pyramid.", a: "Pharaoh" },
    { q: "Camouflage — Soldiers wear green camouflage in the forest.", a: "Camouflage" },
    { q: "Surveillance — Security cameras provide twenty-four-hour surveillance.", a: "Surveillance" },
    { q: "Silhouette — We saw the dark silhouette of palm trees at sunset.", a: "Silhouette" },
    { q: "Bureaucracy — Reducing paperwork helps cut down government bureaucracy.", a: "Bureaucracy" },
    { q: "Lieutenant — The army lieutenant saluted his commanding officer.", a: "Lieutenant" },
    { q: "Pneumonia — Cold weather and infection can lead to pneumonia.", a: "Pneumonia" },
    { q: "Chrysanthemum — She planted a yellow chrysanthemum in the garden.", a: "Chrysanthemum" },
    { q: "Onomatopoeia — Words like buzz and splash are examples of onomatopoeia.", a: "Onomatopoeia" },
    { q: "Exaggerate — Please do not exaggerate the size of the fish you caught.", a: "Exaggerate" },
    { q: "Indispensable — Clean water is indispensable for human survival.", a: "Indispensable" },
    { q: "Millennium — People celebrated the start of a new millennium in the year 2000.", a: "Millennium" },
    { q: "Perseverance — Winning the championship took years of perseverance.", a: "Perseverance" },
    { q: "Maneuver — The driver made a sharp maneuver to avoid the pothole.", a: "Maneuver" },
    { q: "Fluorescent — The office ceiling is lit by bright fluorescent tubes.", a: "Fluorescent" },
    { q: "Liaison — She acts as the official liaison between both teams.", a: "Liaison" },
    { q: "Connoisseur — My uncle is a true connoisseur of spicy suya.", a: "Connoisseur" },
    { q: "Vacuum — Space is a near-perfect vacuum with no air.", a: "Vacuum" },
    { q: "Guarantee — This phone comes with a one-year manufacturer guarantee.", a: "Guarantee" },
    { q: "Cemetery — Flowers were placed quietly at the cemetery gate.", a: "Cemetery" },
    { q: "Hierarchy — Every corporate organization has a clear hierarchy.", a: "Hierarchy" },
    { q: "Acquaintance — He is an old acquaintance from university days.", a: "Acquaintance" },
    { q: "Discipline — Daily practice requires strong self-discipline.", a: "Discipline" },
    { q: "Parliament — Laws are debated and passed inside parliament.", a: "Parliament" },
    { q: "Renaissance — Art and science flourished during the European Renaissance.", a: "Renaissance" },
    { q: "Subterranean — Miners explored the deep subterranean tunnel.", a: "Subterranean" },
    { q: "Unanimous — The judges reached a unanimous decision.", a: "Unanimous" },
    { q: "Vengeance — The hero chose forgiveness instead of vengeance.", a: "Vengeance" },
    { q: "Psychology — She studied clinical psychology at the university.", a: "Psychology" },
    { q: "Chameleon — A chameleon changes color to match its surroundings.", a: "Chameleon" },
    { q: "Kaleidoscope — Turning the kaleidoscope revealed bright geometric patterns.", a: "Kaleidoscope" },
    { q: "Sovereignty — Independence Day celebrates national sovereignty.", a: "Sovereignty" },
    { q: "Handkerchief — He wiped his forehead with a clean white handkerchief.", a: "Handkerchief" },
    { q: "Idiosyncrasy — Tapping his pen twice before speaking is his personal idiosyncrasy.", a: "Idiosyncrasy" },
    { q: "Asymmetric — The modern building has a bold asymmetric roof.", a: "Asymmetric" },
    { q: "Mediterranean — Olives grow abundantly along the Mediterranean coast.", a: "Mediterranean" },
    { q: "Phenomenon — A solar eclipse is a breathtaking natural phenomenon.", a: "Phenomenon" },
    { q: "Quarantine — Sick animals were kept in quarantine for two weeks.", a: "Quarantine" },
    { q: "Susceptible — Young seedlings are susceptible to harsh sunlight.", a: "Susceptible" },
    { q: "Abundance — Farmers celebrated an abundance of yams after the harvest.", a: "Abundance" },
    { q: "Accelerate — The sprinter began to accelerate in the final fifty meters.", a: "Accelerate" },
    { q: "Accessible — The new library ramp makes the building accessible to everyone.", a: "Accessible" },
    { q: "Achievement — Winning the national science trophy was a proud achievement.", a: "Achievement" },
    { q: "Acknowledge — Please acknowledge receipt of this email by tomorrow.", a: "Acknowledge" },
    { q: "Adolescent — Every adolescent goes through rapid growth and change.", a: "Adolescent" },
    { q: "Aesthetic — The architect praised the clean aesthetic of the hall.", a: "Aesthetic" },
    { q: "Affectionate — The affectionate puppy greeted us at the front door.", a: "Affectionate" },
    { q: "Algorithm — A search engine uses an algorithm to rank helpful pages.", a: "Algorithm" },
    { q: "Ambiguous — His ambiguous reply left everyone unsure of his plans.", a: "Ambiguous" },
    { q: "Amphibian — A frog is an amphibian that lives both in water and on land.", a: "Amphibian" },
    { q: "Anonymous — An anonymous donor funded the school computer lab.", a: "Anonymous" },
    { q: "Antarctica — Penguins live across the icy continent of Antarctica.", a: "Antarctica" },
    { q: "Apparatus — The chemistry lab is stocked with glass apparatus.", a: "Apparatus" },
    { q: "Architecture — Modern Nigerian architecture blends glass with traditional motifs.", a: "Architecture" },
    { q: "Arithmetic — Mental arithmetic helps you calculate change quickly.", a: "Arithmetic" },
    { q: "Assassination — History books record the assassination of Julius Caesar.", a: "Assassination" },
    { q: "Atmosphere — Earth's atmosphere protects us from harmful solar radiation.", a: "Atmosphere" },
    { q: "Authentic — We enjoyed authentic pounded yam and egusi soup.", a: "Authentic" },
    { q: "Auxiliary — The hospital switched to an auxiliary generator during the outage.", a: "Auxiliary" },
    { q: "Benevolent — The benevolent leader donated scholarships to fifty students.", a: "Benevolent" },
    { q: "Bibliography — Always include a bibliography at the end of your research essay.", a: "Bibliography" },
    { q: "Boulevard — Palm trees lined both sides of the wide boulevard.", a: "Boulevard" },
    { q: "Brilliant — Her brilliant solution solved the puzzle in seconds.", a: "Brilliant" },
    { q: "Brochure — Pick up a travel brochure at the hotel reception desk.", a: "Brochure" },
    { q: "Campaign — The health campaign encouraged families to sleep under nets.", a: "Campaign" },
    { q: "Carbohydrate — Rice and yam are rich sources of dietary carbohydrate.", a: "Carbohydrate" },
    { q: "Catastrophe — Early flood warnings helped prevent a major catastrophe.", a: "Catastrophe" },
    { q: "Certificate — Every finalist received a signed certificate of merit.", a: "Certificate" },
    { q: "Charismatic — The charismatic speaker captivated the entire auditorium.", a: "Charismatic" },
    { q: "Chronological — Arrange the historical events in chronological order.", a: "Chronological" },
    { q: "Circumference — Measure the circumference of the circle with a string.", a: "Circumference" },
    { q: "Collaboration — The hit song was a collaboration between two top artists.", a: "Collaboration" },
    { q: "Colleague — She shared her lecture notes with a colleague.", a: "Colleague" },
    { q: "Commemorate — A monument was built to commemorate the heroes.", a: "Commemorate" },
    { q: "Commercial — Lagos is Nigeria's busiest commercial hub.", a: "Commercial" },
    { q: "Committee — The organizing committee met to finalize the tournament rules.", a: "Committee" },
    { q: "Companion — A good book is a wonderful companion on a long journey.", a: "Companion" },
    { q: "Compulsory — Wearing a seatbelt is compulsory for every driver.", a: "Compulsory" },
    { q: "Concentrate — Quiet music helps me concentrate while studying.", a: "Concentrate" },
    { q: "Confidential — Keep your account password strictly confidential.", a: "Confidential" },
    { q: "Congratulations — Congratulations on winning the Double Sage championship!", a: "Congratulations" },
    { q: "Consequence — Every choice carries a natural consequence.", a: "Consequence" },
    { q: "Constellation — Orion is an easy constellation to spot in the night sky.", a: "Constellation" },
    { q: "Contemporary — The gallery exhibits contemporary African paintings.", a: "Contemporary" },
    { q: "Controversial — The referee's late penalty call sparked a controversial debate.", a: "Controversial" },
    { q: "Convenience — Mobile banking brings financial convenience to your fingertips.", a: "Convenience" },
    { q: "Correspondence — She kept all her business correspondence neatly filed.", a: "Correspondence" },
    { q: "Counterfeit — Bank tellers check banknotes carefully to detect counterfeit bills.", a: "Counterfeit" },
    { q: "Curriculum — Coding and robotics were added to the school curriculum.", a: "Curriculum" }
  ]
};
const FALLBACK_TRIVIA_PACKS = {
  naija: {
    name: "🇳🇬 Naija Culture & Entertainment",
    code: "NAIJA2026",
    items: [
      { q: "Which Nigerian artist won the inaugural Grammy for Best African Music Performance in 2024?", a: "Tyla" },
      { q: "What is the capital city of Nigeria?", a: "Abuja" },
      { q: "Which Nigerian movie became the first Nollywood film to gross over 1 billion naira?", a: "A Tribe Called Judah" },
      { q: "Which city is known as the Centre of Excellence in Nigeria?", a: "Lagos" },
      { q: "Who is the Nigerian Afrobeats star behind the album Made in Lagos?", a: "Wizkid" },
      { q: "Which Nigerian sprinter set the women's 100m hurdles world record of 12.12 seconds?", a: "Tobi Amusan" },
      { q: "What is the name of Nigeria's film industry?", a: "Nollywood" },
      { q: "Which Nigerian author wrote Things Fall Apart?", a: "Chinua Achebe" },
      { q: "Which Nigerian city is famous for the historic Olumo Rock?", a: "Abeokuta" },
      { q: "Who won the 2021 Grammy Award for Best Global Music Album with Twice as Tall?", a: "Burna Boy" },
      { q: "What is the official currency of Nigeria?", a: "Naira" },
      { q: "Which Nigerian artist is popularly known as OBO?", a: "Davido" },
      { q: "In what year did Nigeria gain independence from Britain?", a: "1960" },
      { q: "Which Nigerian state is known as the Gateway State?", a: "Ogun" },
      { q: "Who was Nigeria's first Prime Minister?", a: "Abubakar Tafawa Balewa" },
      { q: "Which Nigerian river is the longest in the country?", a: "River Niger" },
      { q: "Which Nigerian singer released the global hit Calm Down?", a: "Rema" },
      { q: "What are the two colors of the Nigerian national flag?", a: "Green and White" },
      { q: "Which Nigerian author wrote Half of a Yellow Sun?", a: "Chimamanda Ngozi Adichie" },
      { q: "Who is the founder of Afrobeat music in Nigeria?", a: "Fela Kuti" },
      { q: "Which Nigerian city hosts the annual Calabar Carnival?", a: "Calabar" },
      { q: "Which Nigerian striker won the 2023 CAF African Footballer of the Year?", a: "Victor Osimhen" },
      { q: "What is the name of Nigeria's senior men's national football team?", a: "Super Eagles" },
      { q: "What is the name of Nigeria's senior women's national football team?", a: "Super Falcons" },
      { q: "Which Nigerian Nobel Laureate won the 1986 Nobel Prize in Literature?", a: "Wole Soyinka" },
      { q: "Which Nigerian artist released the hit song Essence featuring Tems?", a: "Wizkid" },
      { q: "Which Nigerian female singer won a Grammy for her contribution to Wait for U?", a: "Tems" },
      { q: "What is the traditional Yoruba talking drum called?", a: "Gangan" },
      { q: "Which Nigerian dish is made from fermented cassava flakes?", a: "Garri" },
      { q: "Which Nigerian soup is made with melon seeds?", a: "Egusi" },
      { q: "Which Nigerian state is known as the Coal City State?", a: "Enugu" },
      { q: "Which Nigerian city is known as the Ancient City and home of the Oba?", a: "Benin City" },
      { q: "Who was Nigeria's first ceremonial President?", a: "Nnamdi Azikiwe" },
      { q: "Which Nigerian musician is known as the African Giant?", a: "Burna Boy" },
      { q: "Which Nigerian comedy series created by Funke Akindele features Jenifa?", a: "Jenifa's Diary" },
      { q: "Which Nigerian state is home to the Yankari Game Reserve?", a: "Bauchi" },
      { q: "What is the largest city by population in Nigeria?", a: "Lagos" },
      { q: "Which Nigerian artist founded YBNL Nation?", a: "Olamide" },
      { q: "Which Nigerian artist sang Fall and If?", a: "Davido" },
      { q: "Which Nigerian waterfall in Osun State has seven steps?", a: "Erin Ijesha Waterfall" },
      { q: "Which annual festival in Osogbo celebrates a river goddess?", a: "Osun-Osogbo Festival" },
      { q: "Which Nigerian state is called the Sunshine State?", a: "Ondo" },
      { q: "Which Nigerian state is called the Pacesetter State?", a: "Oyo" },
      { q: "Which Nigerian city is home to the University of Ibadan?", a: "Ibadan" },
      { q: "Which Nigerian artist is known as Mr Money with the Vibe?", a: "Asake" },
      { q: "Which Nigerian singer released the album Love, Damini?", a: "Burna Boy" },
      { q: "Which Nigerian actress starred in and directed The Wedding Party?", a: "Kemi Adetiba" },
      { q: "Which Nigerian tech payment company was acquired by Stripe in 2020?", a: "Paystack" },
      { q: "Which Nigerian fintech company was co-founded by Olugbenga Agboola?", a: "Flutterwave" },
      { q: "What is the popular Nigerian street snack made from roasted spiced beef?", a: "Suya" },
      { q: "What is the Nigerian fried bean cake commonly eaten with pap or bread?", a: "Akara" },
      { q: "Which Nigerian state is famous for the Argungu Fishing Festival?", a: "Kebbi" },
      { q: "Which Nigerian mountain plateau is famous for its cool climate and tin mining?", a: "Jos Plateau" },
      { q: "Which Nigerian state is known as the Home of Peace and Tourism?", a: "Plateau" },
      { q: "Which Nigerian singer released the hit song Rush?", a: "Ayra Starr" },
      { q: "Which record label is led by Don Jazzy?", a: "Mavin Records" },
      { q: "Who is the Nigerian producer who co-founded Mo' Hits Records with D'banj?", a: "Don Jazzy" },
      { q: "Which Nigerian artist released the global hit Oliver Twist?", a: "D'banj" },
      { q: "Which Nigerian twin duo sang Chop My Money and Personally?", a: "P-Square" },
      { q: "Which Nigerian singer released African Queen?", a: "2Baba" },
      { q: "Which Nigerian footballer won Olympic gold in Atlanta 1996 as captain of the Dream Team?", a: "Nwankwo Kanu" },
      { q: "Which Nigerian midfielder played for Chelsea and won the 2013 AFCON?", a: "John Obi Mikel" },
      { q: "Which Nigerian artist is known as Starboy?", a: "Wizkid" },
      { q: "Which Nigerian female artist is nicknamed Mama Africa?", a: "Yemi Alade" },
      { q: "Which Nigerian singer released Johnny?", a: "Yemi Alade" },
      { q: "Which Nigerian city is the capital of Rivers State?", a: "Port Harcourt" },
      { q: "Which Nigerian city is the capital of Kano State?", a: "Kano" },
      { q: "Which Nigerian bridge connects Lagos Island to the mainland and is over 11 km long?", a: "Third Mainland Bridge" },
      { q: "Which Nigerian amusement and conservation center in Lekki features a canopy walkway?", a: "Lekki Conservation Centre" },
      { q: "What is the name of Nigeria's national anthem restored in 2024?", a: "Nigeria, We Hail Thee" },
      { q: "Which Nigerian female basketball team has won multiple AfroBasket titles?", a: "D'Tigress" },
      { q: "Which Nigerian author wrote The Secret Lives of Baba Segi's Wives?", a: "Lola Shoneyin" },
      { q: "Which Nigerian filmmaker directed King of Boys?", a: "Kemi Adetiba" },
      { q: "Which Nigerian actor is famous for playing Aki alongside Pawpaw?", a: "Chinedu Ikedieze" },
      { q: "Which Nigerian actor is famous for playing Pawpaw?", a: "Osita Iheme" },
      { q: "Which Nigerian comedian is known as Basketmouth?", a: "Bright Okpocha" },
      { q: "Which Nigerian skit maker is known for the character Sabinus?", a: "Emmanuel Ejekwu" },
      { q: "Which Nigerian dish combines steamed bean pudding wrapped in leaves or foil?", a: "Moi Moi" },
      { q: "Which Nigerian soup is made from jute leaves and is popular in Yorubaland?", a: "Ewedu" },
      { q: "Which Nigerian swallow is made from yam flour?", a: "Amala" },
      { q: "Which Nigerian swallow is made from cassava flour?", a: "Eba" },
      { q: "Which Nigerian state is known as the Heartbeat of the Nation?", a: "Edo" },
      { q: "Which Nigerian state is known as God's Own State?", a: "Abia" },
      { q: "Which Nigerian state is known as the Land of Promise?", a: "Akwa Ibom" },
      { q: "Which Nigerian stadium in Uyo is nicknamed the Nest of Champions?", a: "Godswill Akpabio International Stadium" },
      { q: "Which Nigerian artist sang Last Last?", a: "Burna Boy" },
      { q: "Which Nigerian artist sang Unavailable?", a: "Davido" },
      { q: "Which Nigerian artist sang Loneliest Star and Soweto?", a: "Victony" },
      { q: "Which Nigerian singer is known as BNXN?", a: "Daniel Benson" },
      { q: "Which Nigerian artist released Peru?", a: "Fireboy DML" },
      { q: "Which Nigerian artist released Love Nwantiti?", a: "CKay" },
      { q: "Which Nigerian artist released Buga with Kizz Daniel?", a: "Tekno" },
      { q: "Who is the Nigerian artist behind Cough (Odo) and Twe Twe?", a: "Kizz Daniel" },
      { q: "Which Nigerian city is the capital of Anambra State?", a: "Awka" },
      { q: "Which Nigerian market in Onitsha is one of the largest in West Africa?", a: "Onitsha Main Market" },
      { q: "Which Nigerian dam on the River Niger generates major hydroelectric power?", a: "Kainji Dam" },
      { q: "How many states are there in Nigeria?", a: "36" },
      { q: "How many geopolitical zones exist in Nigeria?", a: "6" },
      { q: "Which Nigerian festival in Lagos celebrates Eyo masquerades?", a: "Eyo Festival" },
      { q: "Which Nigerian artist won the Next Rated award at The Headies in 2023?", a: "Asake" }
    ]
  },
    football: {
    name: "⚽ Football & Sports Pro",
    code: "FOOTYPRO",
    items: [
      { q: "Which country won the 2022 FIFA World Cup in Qatar?", a: "Argentina" },
      { q: "Who is the all-time top goalscorer in UEFA Champions League history?", a: "Cristiano Ronaldo" },
      { q: "Which Nigerian striker won the 2023 CAF African Footballer of the Year award?", a: "Victor Osimhen" },
      { q: "Which English club has won the most Premier League titles?", a: "Manchester United" },
      { q: "How many players are on the pitch for one football team during a standard match?", a: "11" },
      { q: "Which country won the 2023 Africa Cup of Nations hosted in Ivory Coast?", a: "Ivory Coast" },
      { q: "Who holds the record for the most Ballon d'Or awards won?", a: "Lionel Messi" },
      { q: "Which stadium is the home ground of Real Madrid?", a: "Santiago Bernabeu" },
      { q: "Which country has won the most FIFA World Cup titles?", a: "Brazil" },
      { q: "Which club has won the most UEFA Champions League trophies?", a: "Real Madrid" },
      { q: "Who scored the famous Hand of God goal in the 1986 World Cup?", a: "Diego Maradona" },
      { q: "Which Nigerian winger won the 2024 CAF African Footballer of the Year award?", a: "Ademola Lookman" },
      { q: "Which club won the Premier League unbeaten in the 2003-2004 season?", a: "Arsenal" },
      { q: "What is the nickname of Arsenal Football Club?", a: "The Gunners" },
      { q: "Which African country became the first to reach a FIFA World Cup semifinal in 2022?", a: "Morocco" },
      { q: "Who is the all-time top goalscorer for Nigeria's Super Eagles?", a: "Rashidi Yekini" },
      { q: "Which tennis player has won 24 Grand Slam singles titles?", a: "Novak Djokovic" },
      { q: "Who is the fastest man in history with a 100m world record of 9.58 seconds?", a: "Usain Bolt" },
      { q: "Which basketball legend wore jersey number 23 for the Chicago Bulls?", a: "Michael Jordan" },
      { q: "Which NBA superstar became the all-time leading scorer in NBA history?", a: "LeBron James" },
      { q: "Which country won the 2018 FIFA World Cup in Russia?", a: "France" },
      { q: "Which club does Erling Haaland play for in the English Premier League?", a: "Manchester City" },
      { q: "Which stadium is the home of Liverpool Football Club?", a: "Anfield" },
      { q: "Which stadium is the home of Manchester United?", a: "Old Trafford" },
      { q: "Which stadium is the home of FC Barcelona?", a: "Camp Nou" },
      { q: "Which Nigerian goalkeeper saved crucial penalties at AFCON 2023 for the Super Eagles?", a: "Stanley Nwabali" },
      { q: "How long is a standard regulation football match excluding stoppage time?", a: "90 minutes" },
      { q: "What color card does a referee show to send a player off the pitch?", a: "Red card" },
      { q: "Which country hosted the 2010 FIFA World Cup, the first in Africa?", a: "South Africa" },
      { q: "Which Spanish club is nicknamed Los Blancos?", a: "Real Madrid" },
      { q: "Which Italian club is nicknamed The Old Lady?", a: "Juventus" },
      { q: "Which German club is based in Munich and has won the most Bundesliga titles?", a: "Bayern Munich" },
      { q: "Who won the Golden Boot at the 2022 FIFA World Cup with 8 goals?", a: "Kylian Mbappe" },
      { q: "Which Nigerian forward scored a hat-trick in the 2024 UEFA Europa League final?", a: "Ademola Lookman" },
      { q: "Which boxer was famously known as The Greatest and floated like a butterfly?", a: "Muhammad Ali" },
      { q: "Which Nigerian heavyweight boxer is a two-time unified world champion from Sagamu?", a: "Anthony Joshua" },
      { q: "How many rings are on the Olympic Games flag?", a: "5" },
      { q: "In which sport do players compete for the Wimbledon trophy?", a: "Tennis" },
      { q: "How many points is a shot made from beyond the arc worth in basketball?", a: "3" },
      { q: "Which country won the 2024 UEFA European Championship (Euro 2024)?", a: "Spain" },
      { q: "Which Spanish teenager starred for Spain at Euro 2024 at age 16?", a: "Lamine Yamal" },
      { q: "Which club won the 2023 UEFA Champions League to complete a historic treble?", a: "Manchester City" },
      { q: "Who is the manager who led Manchester City to the 2023 treble?", a: "Pep Guardiola" },
      { q: "Which Egyptian forward is nicknamed The Egyptian King at Liverpool?", a: "Mohamed Salah" },
      { q: "Which Senegalese forward won AFCON 2021 with Senegal and starred for Liverpool?", a: "Sadio Mane" },
      { q: "Which Ivorian striker is Chelsea's legendary fourth-highest all-time goalscorer?", a: "Didier Drogba" },
      { q: "Which Cameroonian striker won back-to-back trebles with Barcelona and Inter Milan?", a: "Samuel Eto'o" },
      { q: "Which Liberian footballer is the only African player to win the Ballon d'Or?", a: "George Weah" },
      { q: "Which Nigerian legend was famous for his dazzling dribbling at Bolton and PSG?", a: "Jay-Jay Okocha" },
      { q: "In what year did Nigeria win the Africa Cup of Nations under coach Stephen Keshi?", a: "2013" },
      { q: "Who scored the winning goal for Nigeria in the 2013 AFCON final?", a: "Sunday Mba" },
      { q: "Which country has won the most Africa Cup of Nations titles?", a: "Egypt" },
      { q: "How many AFCON titles has Egypt won?", a: "7" },
      { q: "How many AFCON titles has Nigeria won?", a: "3" },
      { q: "Which Formula 1 driver has won 7 World Championships and drives for Ferrari?", a: "Lewis Hamilton" },
      { q: "Which Dutch Formula 1 driver won four consecutive championships from 2021 to 2024?", a: "Max Verstappen" },
      { q: "In which sport would you score a touchdown?", a: "American Football" },
      { q: "In which sport is the Ryder Cup contested?", a: "Golf" },
      { q: "Which golfer won 15 major championships including the 1997 Masters by 12 strokes?", a: "Tiger Woods" },
      { q: "Which female tennis legend won 23 Grand Slam singles titles?", a: "Serena Williams" },
      { q: "What is the diameter of a standard basketball hoop in inches?", a: "18" },
      { q: "How many players are on the court per team in a standard basketball game?", a: "5" },
      { q: "How many players are on the court per team in a standard volleyball match?", a: "6" },
      { q: "Which country won the 2023 Rugby World Cup?", a: "South Africa" },
      { q: "Which country is famous for performing the Haka before rugby matches?", a: "New Zealand" },
      { q: "What is the name of the trophy awarded to the winner of the FIFA World Cup?", a: "FIFA World Cup Trophy" },
      { q: "Which Brazilian football legend won three FIFA World Cups?", a: "Pele" },
      { q: "Which French legend headbutted Marco Materazzi in the 2006 World Cup final?", a: "Zinedine Zidane" },
      { q: "Which Portuguese manager is famously nicknamed The Special One?", a: "Jose Mourinho" },
      { q: "Which English striker is the all-time top goalscorer for Tottenham Hotspur and England?", a: "Harry Kane" },
      { q: "Who is the all-time top goalscorer in English Premier League history?", a: "Alan Shearer" },
      { q: "Which French striker won the 2022 Ballon d'Or while playing for Real Madrid?", a: "Karim Benzema" },
      { q: "Which Spanish midfielder won the 2024 Ballon d'Or?", a: "Rodri" },
      { q: "Which club does Jude Bellingham play for?", a: "Real Madrid" },
      { q: "Which club does Bukayo Saka play for?", a: "Arsenal" },
      { q: "Which Nigerian midfielder plays for Fulham and the Super Eagles?", a: "Alex Iwobi" },
      { q: "Which Nigerian defender is a vice-captain of the Super Eagles and played for Udinese?", a: "William Troost-Ekong" },
      { q: "Which Nigerian female striker won six CAF Women's Footballer of the Year awards?", a: "Asisat Oshoala" },
      { q: "Which country will co-host the 2026 FIFA World Cup alongside the USA and Canada?", a: "Mexico" },
      { q: "How many teams will compete in the 2026 FIFA World Cup?", a: "48" },
      { q: "In what city were the 2024 Summer Olympics held?", a: "Paris" },
      { q: "In what city will the 2028 Summer Olympics be held?", a: "Los Angeles" },
      { q: "Which swimmer won a record 28 Olympic medals?", a: "Michael Phelps" },
      { q: "Which American gymnast is the most decorated gymnast in history?", a: "Simone Biles" },
      { q: "What is a score of zero called in tennis?", a: "Love" },
      { q: "How many points are needed to win a standard game in table tennis?", a: "11" },
      { q: "How many holes are played in a standard round of golf?", a: "18" },
      { q: "Which UFC fighter from Nigeria is a former two-time Middleweight Champion?", a: "Israel Adesanya" },
      { q: "Which UFC fighter from Nigeria is a former Welterweight Champion nicknamed The Nigerian Nightmare?", a: "Kamaru Usman" },
      { q: "Which chess grandmaster from Norway is a five-time World Chess Champion?", a: "Magnus Carlsen" },
      { q: "How many squares are on a standard chessboard?", a: "64" },
      { q: "Which piece in chess can only move diagonally?", a: "Bishop" },
      { q: "In cricket, how many runs is a ball hit over the boundary without bouncing worth?", a: "6" },
      { q: "Which country won the 2024 ICC Men's T20 World Cup?", a: "India" },
      { q: "What is the distance of a full marathon in kilometers?", a: "42.195" },
      { q: "Which Kenyan runner became the first human to run a marathon under two hours?", a: "Eliud Kipchoge" },
      { q: "Which Italian football club wears black and blue stripes and is nicknamed Nerazzurri?", a: "Inter Milan" },
      { q: "Which Italian football club wears red and black stripes and is nicknamed Rossoneri?", a: "AC Milan" },
      { q: "Which Premier League club is nicknamed The Blues and plays at Stamford Bridge?", a: "Chelsea" },
      { q: "Which Premier League club plays at the Tottenham Hotspur Stadium?", a: "Tottenham Hotspur" }
    ]
  },
   party: {
    name: "🎉 Party & General Knowledge VIP",
    code: "PARTYVIP",
    items: [
      { q: "What is the largest planet in our solar system?", a: "Jupiter" },
      { q: "How many continents are there on Earth?", a: "7" },
      { q: "What is the chemical symbol for gold?", a: "Au" },
      { q: "Which ocean is the largest on Earth?", a: "Pacific Ocean" },
      { q: "How many days are in a leap year?", a: "366" },
      { q: "What is the fastest land animal in the world?", a: "Cheetah" },
      { q: "Which gas do plants absorb from the atmosphere during photosynthesis?", a: "Carbon dioxide" },
      { q: "What is 50 percent of 250?", a: "125" },
      { q: "Which planet is known as the Red Planet?", a: "Mars" },
      { q: "What is the hardest natural substance on Earth?", a: "Diamond" },
      { q: "What is the capital city of France?", a: "Paris" },
      { q: "What is the capital city of Japan?", a: "Tokyo" },
      { q: "What is the capital city of the United Kingdom?", a: "London" },
      { q: "What is the capital city of Ghana?", a: "Accra" },
      { q: "What is the capital city of Kenya?", a: "Nairobi" },
      { q: "Which organ in the human body pumps blood?", a: "Heart" },
      { q: "How many bones are in the adult human body?", a: "206" },
      { q: "What is the boiling point of water in degrees Celsius at sea level?", a: "100" },
      { q: "What is the freezing point of water in degrees Celsius?", a: "0" },
      { q: "Which star is at the center of our solar system?", a: "Sun" },
      { q: "How many hours are in three days?", a: "72" },
      { q: "How many minutes are in two and a half hours?", a: "150" },
      { q: "What is the square root of 144?", a: "12" },
      { q: "What is 15 multiplied by 8?", a: "120" },
      { q: "Which gas makes up most of Earth's atmosphere?", a: "Nitrogen" },
      { q: "Which gas do humans need to breathe in to survive?", a: "Oxygen" },
      { q: "What is the chemical formula for water?", a: "H2O" },
      { q: "What is the chemical symbol for iron?", a: "Fe" },
      { q: "What is the chemical symbol for silver?", a: "Ag" },
      { q: "Which continent is the largest by land area?", a: "Asia" },
      { q: "Which continent has the most countries?", a: "Africa" },
      { q: "What is the longest river in the world?", a: "Nile River" },
      { q: "What is the tallest mountain in the world above sea level?", a: "Mount Everest" },
      { q: "What is the tallest mountain in Africa?", a: "Mount Kilimanjaro" },
      { q: "Which desert is the largest hot desert in the world?", a: "Sahara Desert" },
      { q: "Which animal is known as the King of the Jungle?", a: "Lion" },
      { q: "What is the largest mammal in the world?", a: "Blue whale" },
      { q: "What is the tallest land animal in the world?", a: "Giraffe" },
      { q: "How many legs does a spider have?", a: "8" },
      { q: "How many legs does an insect have?", a: "6" },
      { q: "Which bird is famous for being unable to fly and laying the largest eggs?", a: "Ostrich" },
      { q: "Which black-and-white bear eats mostly bamboo?", a: "Giant panda" },
      { q: "Which Australian animal carries its baby in a pouch?", a: "Kangaroo" },
      { q: "What do caterpillars transform into?", a: "Butterflies" },
      { q: "Which planet is closest to the Sun?", a: "Mercury" },
      { q: "Which planet is famous for its bright rings?", a: "Saturn" },
      { q: "How many planets are in our solar system?", a: "8" },
      { q: "What is the natural satellite that orbits Earth?", a: "Moon" },
      { q: "Who was the first human to walk on the Moon in 1969?", a: "Neil Armstrong" },
      { q: "Who painted the Mona Lisa?", a: "Leonardo da Vinci" },
      { q: "Who wrote the play Romeo and Juliet?", a: "William Shakespeare" },
      { q: "Which inventor is credited with inventing the practical incandescent light bulb?", a: "Thomas Edison" },
      { q: "Who developed the theory of relativity?", a: "Albert Einstein" },
      { q: "What is the currency of the United States?", a: "Dollar" },
      { q: "What is the currency of the United Kingdom?", a: "Pound sterling" },
      { q: "What is the currency of Japan?", a: "Yen" },
      { q: "What is the official language of Brazil?", a: "Portuguese" },
      { q: "Which country gifted the Statue of Liberty to the United States?", a: "France" },
      { q: "In which country are the Great Pyramids of Giza located?", a: "Egypt" },
      { q: "In which country is the Taj Mahal located?", a: "India" },
      { q: "In which city is the Colosseum located?", a: "Rome" },
      { q: "Which country is both a continent and an island nation?", a: "Australia" },
      { q: "What is the smallest country in the world by area?", a: "Vatican City" },
      { q: "Which country has the largest population in the world?", a: "India" },
      { q: "How many colors are in a standard rainbow?", a: "7" },
      { q: "What are the three primary colors of pigment?", a: "Red, Yellow, Blue" },
      { q: "What color do you get when you mix blue and yellow?", a: "Green" },
      { q: "How many keys are on a standard full-size piano?", a: "88" },
      { q: "How many strings does a standard acoustic guitar have?", a: "6" },
      { q: "What does CPU stand for in computing?", a: "Central Processing Unit" },
      { q: "What does WWW stand for in a website address?", a: "World Wide Web" },
      { q: "Which company created the iPhone?", a: "Apple" },
      { q: "Which company owns YouTube and Android?", a: "Google" },
      { q: "What is the main ingredient in guacamole?", a: "Avocado" },
      { q: "Which fruit is known as the king of fruits in Southeast Asia and has a strong smell?", a: "Durian" },
      { q: "Which vitamin is produced when human skin is exposed to sunlight?", a: "Vitamin D" },
      { q: "Which vitamin is abundant in oranges and lemons?", a: "Vitamin C" },
      { q: "What is the largest organ of the human body?", a: "Skin" },
      { q: "How many teeth does a normal adult human have?", a: "32" },
      { q: "What is the speed of light approximately in kilometers per second?", a: "300,000" },
      { q: "What force keeps planets in orbit around the Sun and pulls objects to Earth?", a: "Gravity" },
      { q: "What instrument is used to measure temperature?", a: "Thermometer" },
      { q: "What instrument is used to view distant stars and planets?", a: "Telescope" },
      { q: "What instrument is used to view tiny cells and bacteria?", a: "Microscope" },
      { q: "How many sides does a hexagon have?", a: "6" },
      { q: "How many sides does an octagon have?", a: "8" },
      { q: "What is the sum of angles inside any triangle in degrees?", a: "180" },
      { q: "Which Roman numeral represents the number 50?", a: "L" },
      { q: "Which Roman numeral represents the number 100?", a: "C" },
      { q: "In what year did World War II end?", a: "1945" },
      { q: "In what year did the Titanic sink?", a: "1912" },
      { q: "Which ship was famously called unsinkable before sinking on its maiden voyage?", a: "Titanic" },
      { q: "What is the name of the fictional wizard school Harry Potter attended?", a: "Hogwarts" },
      { q: "Which superhero is known as the Dark Knight of Gotham City?", a: "Batman" },
      { q: "Which superhero gets his powers from a radioactive spider bite?", a: "Spider-Man" },
      { q: "What is the name of the toy cowboy in Toy Story?", a: "Woody" },
      { q: "Which Disney movie features Elsa and Anna?", a: "Frozen" },
      { q: "How many days are in the month of February during a non-leap year?", a: "28" },
      { q: "Which month of the year has 30 days: July, August, or September?", a: "September" },
      { q: "What is the opposite of nocturnal?", a: "Diurnal" }
    ]
  }
};
const EXTRA_SPELLING_PACKS = {
  spell_4: {
    name: "🔤 4-Letter Words Pack",
    items: [
      { q: "Star — A bright star twinkled in the night sky.", a: "Star" },
      { q: "Book — She read an exciting story book before bed.", a: "Book" },
      { q: "Lion — The brave lion roared across the savanna.", a: "Lion" },
      { q: "Cake — We shared a sweet chocolate cake at the party.", a: "Cake" },
      { q: "Rain — Cool rain fell gently on the rooftops.", a: "Rain" },
      { q: "Gold — The champion won a shiny gold medal.", a: "Gold" },
      { q: "Ship — A huge cargo ship sailed into the harbor.", a: "Ship" },
      { q: "Tree — Children rested under the shade of a mango tree.", a: "Tree" },
      { q: "Moon — The full moon glowed brightly above Abeokuta.", a: "Moon" },
      { q: "Fish — Fresh grilled fish tastes great with pepper sauce.", a: "Fish" },
      { q: "Drum — The talking drum set the beat for the dancers.", a: "Drum" },
      { q: "Lamp — Turn on the bedside lamp so you can read.", a: "Lamp" },
      { q: "Gift — He wrapped a birthday gift in bright paper.", a: "Gift" },
      { q: "Frog — A green frog jumped into the garden pond.", a: "Frog" },
      { q: "Song — Everyone sang along to their favorite song.", a: "Song" }
    ]
  },
  spell_5: {
    name: "🔤 5-Letter Words Pack",
    items: [
      { q: "Apple — She packed a crisp red apple for lunch.", a: "Apple" },
      { q: "Tiger — A striped tiger walked quietly through the jungle.", a: "Tiger" },
      { q: "Water — Drink plenty of clean water every day.", a: "Water" },
      { q: "Smile — A warm smile makes everyone feel welcome.", a: "Smile" },
      { q: "Bread — Freshly baked bread smells wonderful in the morning.", a: "Bread" },
      { q: "Clock — Check the wall clock to see what time it is.", a: "Clock" },
      { q: "Plant — Water the green plant on the windowsill.", a: "Plant" },
      { q: "Chair — Pull up a wooden chair and join the game.", a: "Chair" },
      { q: "River — Boats crossed the wide river at sunrise.", a: "River" },
      { q: "Music — Afrobeats music filled the entire stadium.", a: "Music" },
      { q: "Cloud — A fluffy white cloud drifted across the blue sky.", a: "Cloud" },
      { q: "Train — The fast passenger train arrived right on time.", a: "Train" },
      { q: "Honey — Sweet golden honey comes from busy bees.", a: "Honey" },
      { q: "Beach — We played football on the sandy beach.", a: "Beach" },
      { q: "Crown — The winner claimed the Double Sage crown.", a: "Crown" }
    ]
  },
  spell_6: {
    name: "🔤 6-Letter Words Pack",
    items: [
      { q: "Banana — A ripe yellow banana is a healthy snack.", a: "Banana" },
      { q: "Planet — Earth is the third planet from the Sun.", a: "Planet" },
      { q: "Bridge — Cars drove smoothly across the long bridge.", a: "Bridge" },
      { q: "Garden — Colorful flowers bloomed in her backyard garden.", a: "Garden" },
      { q: "Rocket — The space rocket launched into orbit.", a: "Rocket" },
      { q: "Silver — She wore a polished silver necklace.", a: "Silver" },
      { q: "Friend — A loyal friend always cheers you on.", a: "Friend" },
      { q: "Market — Fresh yams and tomatoes are sold at the market.", a: "Market" },
      { q: "Summer — School holidays in summer are great for travel.", a: "Summer" },
      { q: "Pencil — Sharpen your pencil before sketching the map.", a: "Pencil" },
      { q: "Window — Open the window to let fresh breeze inside.", a: "Window" },
      { q: "Castle — The ancient stone castle stood on top of the hill.", a: "Castle" },
      { q: "Orange — Squeeze a juicy orange for fresh morning juice.", a: "Orange" },
      { q: "Forest — Tall trees and birds fill the lush green forest.", a: "Forest" },
      { q: "Island — The ferry carried visitors across to the island.", a: "Island" }
    ]
  },
  spell_7: {
    name: "🔤 7-Letter Words Pack",
    items: [
      { q: "Rainbow — A colorful rainbow appeared right after the rain.", a: "Rainbow" },
      { q: "Dolphin — A playful dolphin leaped out of the ocean waves.", a: "Dolphin" },
      { q: "Kitchen — Delicious aromas came from the family kitchen.", a: "Kitchen" },
      { q: "Diamond — A sparkling diamond is the hardest natural stone.", a: "Diamond" },
      { q: "Morning — Jogging in the cool morning air feels refreshing.", a: "Morning" },
      { q: "Captain — The team captain lifted the championship trophy.", a: "Captain" },
      { q: "Library — Students studied quietly inside the school library.", a: "Library" },
      { q: "Journey — Our road journey from Abeokuta to Lagos was smooth.", a: "Journey" },
      { q: "Chicken — Roasted chicken and jollof rice make a classic feast.", a: "Chicken" },
      { q: "Blanket — Wrap up in a warm blanket on a chilly night.", a: "Blanket" },
      { q: "Stadium — Thousands of fans cheered inside the football stadium.", a: "Stadium" },
      { q: "Picture — Hang the framed family picture on the living room wall.", a: "Picture" },
      { q: "Teacher — Our science teacher explained the experiment clearly.", a: "Teacher" },
      { q: "Airport — Travelers checked their bags at the international airport.", a: "Airport" },
      { q: "Victory — Every player celebrated their hard-earned victory.", a: "Victory" }
    ]
  },
  spell_8: {
    name: "🔤 8-Letter Words Pack",
    items: [
      { q: "Elephant — An elephant uses its long trunk to drink water.", a: "Elephant" },
      { q: "Football — Football is the most popular sport across Nigeria.", a: "Football" },
      { q: "Hospital — Doctors and nurses care for patients at the hospital.", a: "Hospital" },
      { q: "Mountain — Climbers reached the snowy peak of the mountain.", a: "Mountain" },
      { q: "Sunshine — Bright morning sunshine lit up the entire street.", a: "Sunshine" },
      { q: "Calendar — Mark Saturday December 19 on your wall calendar.", a: "Calendar" },
      { q: "Treasure — Pirates searched the island for hidden treasure.", a: "Treasure" },
      { q: "Sandwich — He made a tasty cheese and tomato sandwich.", a: "Sandwich" },
      { q: "Umbrella — Carry an umbrella when dark rain clouds gather.", a: "Umbrella" },
      { q: "Champion — The undefeated champion defended the title.", a: "Champion" },
      { q: "Keyboard — Type your answer quickly on the computer keyboard.", a: "Keyboard" },
      { q: "Painting — The colorful painting hung in the art gallery.", a: "Painting" },
      { q: "Backpack — She packed her notebooks and water bottle in her backpack.", a: "Backpack" },
      { q: "Dinosaur — Scientists study fossils to learn about every dinosaur.", a: "Dinosaur" },
      { q: "Birthday — Friends sang happy birthday around the cake.", a: "Birthday" }
    ]
  },
  spell_9: {
    name: "🔤 9-Letter Words Pack",
    items: [
      { q: "Butterfly — A colorful butterfly landed gently on the hibiscus flower.", a: "Butterfly" },
      { q: "Chocolate — Hot chocolate is a comforting drink on a rainy day.", a: "Chocolate" },
      { q: "Pineapple — Freshly sliced pineapple tastes sweet and refreshing.", a: "Pineapple" },
      { q: "Telephone — Answer the telephone before it stops ringing.", a: "Telephone" },
      { q: "Adventure — Exploring Olumo Rock was an unforgettable adventure.", a: "Adventure" },
      { q: "Crocodile — A large crocodile rested along the sunny riverbank.", a: "Crocodile" },
      { q: "Breakfast — Eggs, bread, and tea make a hearty breakfast.", a: "Breakfast" },
      { q: "Sunflower — A tall yellow sunflower turns toward the morning sun.", a: "Sunflower" },
      { q: "Astronaut — The astronaut floated weightlessly inside the space station.", a: "Astronaut" },
      { q: "Education — Good education opens doors to endless opportunities.", a: "Education" },
      { q: "Happiness — Laughter and friendship bring true happiness.", a: "Happiness" },
      { q: "Vegetable — Spinach is a healthy green vegetable rich in iron.", a: "Vegetable" },
      { q: "Newspaper — My grandfather reads the morning newspaper with tea.", a: "Newspaper" },
      { q: "Goldfish — Two bright orange goldfish swam inside the glass bowl.", a: "Goldfish" },
      { q: "Spotlight — The singer stepped onto the stage under the bright spotlight.", a: "Spotlight" }
    ]
  },
  spell_10: {
    name: "🔤 10-Letter Words Pack",
    items: [
      { q: "Watermelon — Cold slices of watermelon are perfect on a sunny afternoon.", a: "Watermelon" },
      { q: "Basketball — He scored a three-pointer to win the basketball game.", a: "Basketball" },
      { q: "Strawberry — Sweet red strawberry jam tastes delicious on toast.", a: "Strawberry" },
      { q: "Playground — Children laughed and played on the school playground.", a: "Playground" },
      { q: "Television — Families gathered to watch the finals on television.", a: "Television" },
      { q: "Helicopter — The rescue helicopter landed safely on the helipad.", a: "Helicopter" },
      { q: "University — Thousands of students graduated from the university.", a: "University" },
      { q: "Friendship — True friendship grows stronger over many years.", a: "Friendship" },
      { q: "Blackboard — The teacher wrote the spelling words on the blackboard.", a: "Blackboard" },
      { q: "Toothbrush — Brush your teeth twice daily with a clean toothbrush.", a: "Toothbrush" },
      { q: "Restaurant — That family restaurant serves the best pounded yam in town.", a: "Restaurant" },
      { q: "Generation — Every new generation brings fresh ideas and energy.", a: "Generation" },
      { q: "Celebration — Fireworks lit up the sky during the victory celebration.", a: "Celebration" },
      { q: "Microphone — Speak clearly into the microphone so everyone can hear.", a: "Microphone" },
      { q: "Tournament — Twenty players entered the Saturday night tournament.", a: "Tournament" }
    ]
  },
  spell_fruits: {
    name: "🍍 Fruits Spelling Pack",
    items: [
{ q: "Mango — Juicy ripe mango is a favorite tropical fruit.", a: "Mango" },
{ q: "Banana — Monkeys and athletes both love eating a sweet banana.", a: "Banana" },
{ q: "Orange — Peel a sweet orange for a burst of vitamin C.", a: "Orange" },
{ q: "Papaya — Orange papaya slices are soft and sweet.", a: "Papaya" },
{ q: "Pineapple — Tropical fruit with a leafy crown and sweet yellow inside.", a: "Pineapple" },
{ q: "Watermelon — Big green melon filled with sweet red juice.", a: "Watermelon" },
{ q: "Guava — Fragrant tropical fruit with pink or white flesh.", a: "Guava" },
{ q: "Coconut — Tropical palm fruit filled with refreshing coconut water.", a: "Coconut" },
{ q: "Strawberry — Bright red berry dotted with tiny seeds on the outside.", a: "Strawberry" },
{ q: "Avocado — Smooth green fruit used in salads and sandwiches.", a: "Avocado" },
{ q: "Lemon — Sour yellow citrus fruit used to make lemonade.", a: "Lemon" },
{ q: "Grape — Purple or green fruit that grows in bunches on vines.", a: "Grape" },
{ q: "Cherry — Small round red fruit often placed on top of cakes.", a: "Cherry" },
{ q: "Peach — Soft fuzzy-skinned summer fruit with a sweet aroma.", a: "Peach" },
{ q: "Blueberry — Tiny round blue berry packed with flavor.", a: "Blueberry" }
]
},
spell_body: {
name: "🦴 Body Parts Spelling Pack",
items: [
{ q: "Shoulder — Carry your backpack strap over your shoulder.", a: "Shoulder" },
{ q: "Forehead — Wipe the sweat from your forehead after running.", a: "Forehead" },
{ q: "Stomach — Healthy food keeps your stomach happy and full.", a: "Stomach" },
{ q: "Finger — Point with your index finger on the map.", a: "Finger" },
{ q: "Elbow — Bend your elbow when lifting weights.", a: "Elbow" },
{ q: "Ankle — Stretch your ankle gently before playing football.", a: "Ankle" },
{ q: "Throat — Drink warm tea with honey to soothe a sore throat.", a: "Throat" },
{ q: "Tongue — Taste buds on your tongue help you enjoy sweet foods.", a: "Tongue" },
{ q: "Eyebrow — Raise one eyebrow when you hear a surprising fact.", a: "Eyebrow" },
{ q: "Wrist — Wear your wristwatch comfortably around your wrist.", a: "Wrist" },
{ q: "Cheek — A dimple appeared on her cheek when she smiled.", a: "Cheek" },
{ q: "Thumb — Give a thumbs up when you are ready to start.", a: "Thumb" },
{ q: "Heart — Your heart pumps blood throughout your entire body.", a: "Heart" },
{ q: "Brain — Your brain helps you think, spell, and solve puzzles.", a: "Brain" },
{ q: "Muscle — Regular exercise builds strong arm and leg muscle.", a: "Muscle" }
]
},
spell_animals: {
name: "🦁 Animals Spelling Pack",
items: [
{ q: "Elephant — The largest land animal with big ears and a long trunk.", a: "Elephant" },
{ q: "Giraffe — Tall African animal with a very long spotted neck.", a: "Giraffe" },
{ q: "Zebra — African wild horse with black and white stripes.", a: "Zebra" },
{ q: "Cheetah — The fastest running land animal in the world.", a: "Cheetah" },
{ q: "Monkey — Clever tree-climbing primate with a long tail.", a: "Monkey" },
{ q: "Rabbit — Fluffy-tailed animal with long ears that loves carrots.", a: "Rabbit" },
{ q: "Turtle — Slow-moving reptile that carries a hard shell on its back.", a: "Turtle" },
{ q: "Penguin — Black and white seabird that swims gracefully in icy waters.", a: "Penguin" },
{ q: "Dolphin — Smart ocean mammal famous for leaping through waves.", a: "Dolphin" },
{ q: "Leopard — Spotted big cat that climbs trees effortlessly.", a: "Leopard" },
{ q: "Ostrich — The world's largest bird that runs fast but cannot fly.", a: "Ostrich" },
{ q: "Parrot — Colorful tropical bird that can mimic human speech.", a: "Parrot" },
{ q: "Gorilla — Powerful gentle giant ape native to African forests.", a: "Gorilla" },
{ q: "Camel — Desert animal famous for storing fat in its hump.", a: "Camel" },
{ q: "Kangaroo — Australian animal that hops and carries its baby in a pouch.", a: "Kangaroo" }
]
},
spell_countries: {
name: "🌍 Countries Spelling Pack",
items: [
{ q: "Nigeria — West African nation known as the Giant of Africa.", a: "Nigeria" },
{ q: "Ghana — West African neighbor famous for cocoa and gold.", a: "Ghana" },
{ q: "Kenya — East African country famous for wildlife safaris.", a: "Kenya" },
{ q: "Egypt — North African country home to the ancient pyramids.", a: "Egypt" },
{ q: "Brazil — South American country famous for football and the Amazon.", a: "Brazil" },
{ q: "Canada — North American country known for maple leaves and politeness.", a: "Canada" },
{ q: "Japan — Island nation in East Asia famous for Tokyo and Mount Fuji.", a: "Japan" },
{ q: "France — European country home to Paris and the Eiffel Tower.", a: "France" },
{ q: "Germany — European country famous for engineering and the Bundesliga.", a: "Germany" },
{ q: "Morocco — North African kingdom famous for Marrakech and Atlas Mountains.", a: "Morocco" },
{ q: "Senegal — West African nation whose capital is Dakar.", a: "Senegal" },
{ q: "Rwanda — East African nation known as the Land of a Thousand Hills.", a: "Rwanda" },
{ q: "England — Home of the English Premier League and London.", a: "England" },
{ q: "Italy — European boot-shaped country famous for pizza and Rome.", a: "Italy" },
{ q: "India — South Asian country home to the Taj Mahal.", a: "India" }
]
}
};
function getAllAvailablePacks() {
const loaded = window.PRO_PACKS || (typeof PRO_PACKS !== 'undefined' ? PRO_PACKS : {});
const packs = Object.assign({}, FALLBACK_TRIVIA_PACKS, loaded);
if (!packs.spelling || (packs.spelling.items && packs.spelling.items.length < 100)) {
packs.spelling = FALLBACK_SPELLING_PACK;
}
Object.keys(EXTRA_SPELLING_PACKS).forEach(function(k) {
packs[k] = EXTRA_SPELLING_PACKS[k];
});
return packs;
}
function populateGroupedPackSelect(sel, filterMode) {
  if (!sel) return;
  const prevVal = sel.value;
  sel.innerHTML = '';

  const packs = getAllAvailablePacks();
  const isSpellOnly = (filterMode === 'spelling');
  if (isSpellOnly) {
    const letterGroup = document.createElement('optgroup');
    letterGroup.label = '🔤 Letter Packs (4–10 Letters)';
    ['spell_4', 'spell_5', 'spell_6', 'spell_7', 'spell_8', 'spell_9', 'spell_10'].forEach(function(key) {
      if (packs[key]) {
        const opt = document.createElement('option');
        opt.value = 'pro:' + key;
        opt.textContent = packs[key].name + ' (' + packs[key].items.length + ')';
        letterGroup.appendChild(opt);
      }
    });
    if (letterGroup.children.length) sel.appendChild(letterGroup);

    const themeSpellGroup = document.createElement('optgroup');
    themeSpellGroup.label = '🌍 Themed Spelling Packs';
    ['spell_fruits', 'spell_body', 'spell_animals', 'spell_countries', 'spelling'].forEach(function(key) {
      if (packs[key]) {
        const opt = document.createElement('option');
        opt.value = 'pro:' + key;
        opt.textContent = packs[key].name + ' (' + packs[key].items.length + ')';
        themeSpellGroup.appendChild(opt);
      }
    });
    if (themeSpellGroup.children.length) sel.appendChild(themeSpellGroup);
  } else {
    const triviaGroup = document.createElement('optgroup');
    triviaGroup.label = '🧠 Built-In Trivia Packs';
    Object.keys(packs).forEach(function(key) {
      if (key !== 'spelling' && key.toLowerCase().indexOf('spell') === -1) {
        const opt = document.createElement('option');
        opt.value = 'pro:' + key;
        opt.textContent = packs[key].name + ' (' + packs[key].items.length + ')';
        triviaGroup.appendChild(opt);
      }
    });
    if (triviaGroup.children.length) sel.appendChild(triviaGroup);
  }
  if (typeof getPackStore === 'function') {
    const store = getPackStore();
    const matchingCustom = Object.keys(store.packs || {}).filter(function(pid) {
      const p = store.packs[pid];
      if (!p || !Array.isArray(p.items) || p.items.length === 0) return false;
      const titleStr = String(p.title || pid);
      const isCustomSpell = p.type ? (p.type === 'spelling') : (titleStr.toLowerCase().indexOf('spell') !== -1);
      return isSpellOnly ? isCustomSpell : !isCustomSpell;
    });
    if (matchingCustom.length) {
      const customGroup = document.createElement('optgroup');
      customGroup.label = isSpellOnly ? '🐝 My Custom Spelling Packs' : '📁 My Custom Trivia Packs';
      matchingCustom.forEach(function(pid) {
        const p = store.packs[pid];
        const titleStr = String(p.title || pid);
        const cOpt = document.createElement('option');
        cOpt.value = 'custom:' + pid;
        cOpt.textContent = (isSpellOnly ? '🐝 ' : '📁 ') + titleStr + ' (' + p.items.length + ')';
        customGroup.appendChild(cOpt);
      });
      sel.appendChild(customGroup);
    }
  }

  if (prevVal && sel.querySelector('option[value="' + prevVal + '"]')) {
    sel.value = prevVal;
  } else if (sel.options.length) {
    sel.selectedIndex = 0;
  }
}
function refreshModePackFilters() {
  const soloStyle = (document.getElementById('botStyleSelect') || {}).value || 'trivia';
  populateGroupedPackSelect(document.getElementById('botPackSelect'), soloStyle === 'spelling' ? 'spelling' : 'trivia');

  const mpMode = (document.getElementById('gameModeSelect') || {}).value || 'standard';
  const isMpSpell = (mpMode === 'spelling_duel' || mpMode === 'spelling_umpire');
  populateGroupedPackSelect(document.getElementById('createPackSelect'), isMpSpell ? 'spelling' : 'trivia');
}
async function importWordStudyDoc(input) {
  const file = input && input.files && input.files[0];
  if (!file) return;
  const statusEl = document.getElementById('docAiStatus');
  const lblEl = document.getElementById('docAiUploadLabel');
  if (statusEl) {
    statusEl.style.color = 'var(--gold)';
    statusEl.textContent = '⏳ Sage Bot is reading "' + file.name + '" and formulating questions...';
  }
  if (lblEl) lblEl.style.opacity = '0.6';

  try {
    const fd = new FormData();
    fd.append('doc', file);
    const resp = await fetch('/api/generate-from-doc', { method: 'POST', body: fd });
    const textResp = await resp.text();
    let data = {};
    try { data = JSON.parse(textResp); } catch (e) { data = { ok: false, error: 'Server returned invalid response.' }; }
    if (!data.ok || !Array.isArray(data.items) || !data.items.length) {
      if (statusEl) {
        statusEl.style.color = '#f87171';
        statusEl.textContent = '❌ ' + (data.error || 'Could not generate questions.');
      }
      return;
    }
    const store = getPackStore();
    if (!store.packs) store.packs = {};
    const pid = 'pack_' + Date.now();
    store.packs[pid] = { title: data.pack_name, locked: false, items: data.items, type: 'trivia' };
    store.activeId = pid;
    savePackStore(store);
    renderQB();
    if (typeof refreshModePackFilters === 'function') refreshModePackFilters();
    if (statusEl) {
      statusEl.style.color = data.ai_powered ? 'var(--green)' : 'var(--gold)';
      statusEl.textContent = (data.ai_powered ? '✨ Gemini AI created "' : '⚡ Quick Extractor created "')
        + data.pack_name + '" with ' + data.items.length + ' questions!'
        + (!data.ai_powered && data.ai_note ? ' (AI note: ' + data.ai_note + ')' : '');
    }
  } catch (err) {
    if (statusEl) {
      statusEl.style.color = '#f87171';
      statusEl.textContent = '❌ Upload error: ' + (err && err.message ? err.message : 'Please try again.');
    }
  } finally {
    if (lblEl) lblEl.style.opacity = '1';
    input.value = '';
  }
}
function downloadSampleCsv(type) {
  const isSpell = (type === 'spelling');
  const rows = isSpell
    ? [
        ['Question', 'Answer'],
        ['Accommodate — The hotel can accommodate two hundred guests.', 'Accommodate'],
        ['Entrepreneur — A young Nigerian entrepreneur launched the tech hub.', 'Entrepreneur'],
        ['Rhythm — The talking drum kept a steady rhythm all night.', 'Rhythm'],
        ['Privilege — Representing the country is a great privilege.', 'Privilege'],
        ['Camouflage — Soldiers wear green camouflage in the forest.', 'Camouflage']
      ]
    : [
        ['Question', 'Answer'],
        ['What is the capital city of Nigeria?', 'Abuja'],
        ['Which Nigerian city is famous for the historic Olumo Rock?', 'Abeokuta'],
        ['How many players are on the pitch for one football team?', '11']
      ];

  const csvContent = rows.map(function(r) {
    return r.map(function(cell) {
      return '"' + String(cell).replace(/"/g, '""') + '"';
    }).join(',');
  }).join('\n');

  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = isSpell ? 'DoubleSage_SpellingBee_Sample.csv' : 'DoubleSage_Trivia_Sample.csv';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
function renderQB() {
  refreshModePackFilters();
  const activeRoomCat = (window.lastRoomData && (window.lastRoomData.mode === 'spelling_duel' || window.lastRoomData.mode === 'spelling_umpire')) ? 'spelling' : 'trivia';
  populateGroupedPackSelect(document.getElementById('livePackSelect'), activeRoomCat);
  const store = getPackStore();
  const firstKey = Object.keys(store.packs).at(0);
  const pack = store.packs[store.activeId] || store.packs[firstKey];
  const activeSel = document.getElementById('activePackSelect');
  const livePackSel = document.getElementById('livePackSelect');
  const botPackSel = document.getElementById('botPackSelect');
  const qSel = document.getElementById('qbQuickSelect');
  const container = document.getElementById('qbListContainer');
  const searchInp = document.getElementById('qbSearchInput');
  const searchVal = (searchInp ? searchInp.value : '').toLowerCase().trim();

  if (activeSel) {
    activeSel.innerHTML = '';
    Object.keys(store.packs).forEach(function(pid) {
      const p = store.packs[pid];
      if (!p || !Array.isArray(p.items)) return;
      const opt = document.createElement('option');
      opt.value = pid;
      opt.textContent = (p.locked ? '🔒 ' : '📁 ') + p.title + ' (' + p.items.length + ')';
      if (pid === store.activeId) opt.selected = true;
      activeSel.appendChild(opt);
    });
  }

  if (livePackSel) {
    const prev = livePackSel.value || store.activeId;
    livePackSel.innerHTML = '';
    Object.keys(store.packs).forEach(function(pid) {
      const p = store.packs[pid];
      if (!p || !Array.isArray(p.items)) return;
      const opt = document.createElement('option');
      opt.value = pid;
      opt.textContent = p.title + ' (' + p.items.length + ')';
      if (pid === prev) opt.selected = true;
      livePackSel.appendChild(opt);
    });
  }

  if (botPackSel) {
    botPackSel.innerHTML = '';
    Object.keys(store.packs).forEach(function(pid) {
      const p = store.packs[pid];
      if (!p || !Array.isArray(p.items)) return;
      if (p.items && p.items.length > 0) {
        const opt = document.createElement('option');
        opt.value = pid;
        opt.textContent = p.title + ' (' + p.items.length + ' Qs)';
        botPackSel.appendChild(opt);
      }
    });
    Object.keys(PRO_PACKS).forEach(function(code) {
      if (!store.packs['pro_' + code.toLowerCase()]) {
        const opt = document.createElement('option');
        opt.value = 'builtin_' + code;
        opt.textContent = '⭐ ' + PRO_PACKS[code].title + ' (' + PRO_PACKS[code].items.length + ' Qs)';
        botPackSel.appendChild(opt);
      }
    });
  }

  const exportBox = document.getElementById('exportSectionBox');
  const lockedNotice = document.getElementById('lockedPackNotice');
  if (exportBox && lockedNotice) {
    exportBox.classList.toggle('hidden', Boolean(pack.locked));
    lockedNotice.classList.toggle('hidden', !pack.locked);
  }

  const livePid = (livePackSel && livePackSel.value) || store.activeId;
  const livePack = store.packs[livePid] || pack;
  if (qSel) {
    qSel.innerHTML = '';
    const defOpt = document.createElement('option');
    defOpt.value = '';
    defOpt.textContent = '-- Pick Specific Question (' + livePack.items.length + ') --';
    qSel.appendChild(defOpt);
    livePack.items.forEach(function(item, i) {
      const opt = document.createElement('option');
      opt.value = i;
      opt.textContent = item.q;
      qSel.appendChild(opt);
    });
  }

  if (!container) return;
  container.innerHTML = '';
  pack.items.forEach(function(item, i) {
    if (searchVal && item.q.toLowerCase().indexOf(searchVal) === -1 && item.a.toLowerCase().indexOf(searchVal) === -1) return;
    const row = document.createElement('div');
    row.className = 'player-item';
    const info = document.createElement('div');
    info.style.fontSize = '13px';
    info.style.paddingRight = '8px';
    const qBold = document.createElement('b');
    qBold.textContent = item.q;
    const aSpan = document.createElement('span');
    aSpan.style.color = 'var(--green)';
    aSpan.textContent = 'Ans: ' + item.a;
    info.appendChild(qBold);
    info.appendChild(document.createElement('br'));
    info.appendChild(aSpan);

    const actions = document.createElement('div');
    actions.style.display = 'flex';
    actions.style.gap = '4px';
    const editBtn = document.createElement('button');
    editBtn.className = 'pill';
    editBtn.type = 'button';
    editBtn.textContent = '✏️';
    editBtn.onclick = function() { editQBItem(i); };
    const delBtn = document.createElement('button');
    delBtn.className = 'pill';
    delBtn.type = 'button';
    delBtn.textContent = '🗑';
    delBtn.onclick = function() { deleteQBItem(i); };
    actions.appendChild(editBtn);
    actions.appendChild(delBtn);

    row.appendChild(info);
    row.appendChild(actions);
    container.appendChild(row);
  });
}

function syncLivePack() { renderQB(); }

function pickFromQB() {
  const sel = document.getElementById('livePackSelect');
  const livePid = (sel && sel.value) || 'pro:naija';
  const items = getBotPackItems(livePid);
  const idx = document.getElementById('qbQuickSelect').value;
  if (idx === '' || !items.length) return;
  const item = items[parseInt(idx, 10)];
  if (item) {
    document.getElementById('liveQuestionInput').value = item.q;
    document.getElementById('liveAnswerInput').value = item.a;
    usedQuestionKeys[livePid + ':' + idx] = true;
  }
}

function autoPickNextQuestion(silent) {
  const sel = document.getElementById('livePackSelect');
  const livePid = (sel && sel.value) || 'pro:naija';
  const items = getBotPackItems(livePid);
  if (!items.length) {
    if (!silent) alert('This pack is empty!');
    return;
  }
  let unplayed = [];
  items.forEach(function(item, i) { if (!usedQuestionKeys[livePid + ':' + i]) unplayed.push(i); });
  if (!unplayed.length) {
    items.forEach(function(item, i) { delete usedQuestionKeys[livePid + ':' + i]; });
    unplayed = items.map(function(item, i) { return i; });
  }
  const pickIdx = unplayed[Math.floor(Math.random() * unplayed.length)];
  usedQuestionKeys[livePid + ':' + pickIdx] = true;
  const chosen = items[pickIdx];
  document.getElementById('liveQuestionInput').value = chosen.q;
  document.getElementById('liveAnswerInput').value = chosen.a;
  const statusEl = document.getElementById('liveAiStatus');
  if (statusEl) statusEl.textContent = '🎲 Loaded word/question automatically!';
}
// --- CREATOR LINK & MODALS ---
function saveCreatorUrl() {
  localStorage.setItem('ds_creator_url', document.getElementById('creatorUrlInput').value.trim());
  renderCreatorUrl();
}
function renderCreatorUrl() {
  const url = localStorage.getItem('ds_creator_url') || '';
  const box = document.getElementById('creatorLinkDisplay');
  if (!box) return;
  box.innerHTML = '';
  if (url) {
    const a = document.createElement('a');
    a.href = url;
    a.target = '_blank';
    a.rel = 'noopener';
    a.className = 'btn btn-gold';
    a.style.display = 'block';
    a.style.textAlign = 'center';
    a.style.textDecoration = 'none';
    a.textContent = '🎟️ Buy Tournament Ticket / Support Creator';
    box.appendChild(a);
  }
}
function openHowToPlay() {
  const m = document.getElementById('howToPlayModal');
  if (m) m.classList.remove('hidden');
}

// --- VICTORY POSTER & REJOIN ---
function saveShareLink(val) { localStorage.setItem('ds_custom_share_link', val); }
function buildVictoryCardBlob(data, onDone) {
  try {
    const W = 900, H = 640;
    const canvas = document.createElement('canvas');
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext('2d');

    const isWin = data.outcome === 'win';
    const isLoss = data.outcome === 'loss';
    const accentGlow = isWin ? '#facc15' : (isLoss ? '#ef4444' : '#38bdf8');
    const accentSoft = isWin ? 'rgba(250,204,21,0.18)' : (isLoss ? 'rgba(239,68,68,0.18)' : 'rgba(56,189,248,0.18)');

    // 1. Dark Arena Card Background + Radial Glow
    ctx.fillStyle = '#090d16';
    ctx.fillRect(0, 0, W, H);
    const rad = ctx.createRadialGradient(W / 2, 40, 20, W / 2, 160, 480);
    rad.addColorStop(0, accentSoft);
    rad.addColorStop(1, '#090d16');
    ctx.fillStyle = rad;
    ctx.fillRect(0, 0, W, H);

    // Outer Border
    ctx.strokeStyle = accentGlow;
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.roundRect(16, 16, W - 32, H - 32, 28);
    ctx.stroke();

    // 2. Top Kicker, Main Heading & Margin Summary
    ctx.textAlign = 'center';
    ctx.fillStyle = '#94a3b8';
    ctx.font = 'bold 16px sans-serif';
    ctx.fillText(data.kicker, W / 2, 66);

    ctx.fillStyle = accentGlow;
    ctx.font = '900 56px sans-serif';
    ctx.fillText(data.heading, W / 2, 128);

    ctx.fillStyle = '#e2e8f0';
    ctx.font = '600 20px sans-serif';
    ctx.fillText(data.summary, W / 2, 166);

    // Load both fighter avatars cleanly before final export
    function loadAv(src) {
      return new Promise(function(resolve) {
        if (!src) return resolve(null);
        const im = new Image();
        im.crossOrigin = 'anonymous';
        im.onload = function() { resolve(im); };
        im.onerror = function() { resolve(null); };
        im.src = src;
      });
    }

    Promise.all([loadAv(data.youAvSrc), loadAv(data.oppAvSrc)]).then(function(imgs) {
      const youImg = imgs[0], oppImg = imgs[1];

      function drawFighterCard(x, y, w, h, name, score, img, isWinner, borderCol) {
        ctx.fillStyle = isWinner ? 'rgba(250,204,21,0.08)' : '#101726';
        ctx.beginPath();
        ctx.roundRect(x, y, w, h, 20);
        ctx.fill();
        ctx.strokeStyle = isWinner ? '#facc15' : '#26334d';
        ctx.lineWidth = isWinner ? 3 : 2;
        ctx.stroke();

        if (isWinner) {
          ctx.fillStyle = '#facc15';
          ctx.beginPath();
          ctx.roundRect(x + 20, y - 13, 86, 24, 8);
          ctx.fill();
          ctx.fillStyle = '#140e00';
          ctx.font = '900 12px sans-serif';
          ctx.textAlign = 'center';
          ctx.fillText('WINNER', x + 63, y + 3);
        }

        // Avatar circle
        const cx = x + 64, cy = y + h / 2;
        ctx.save();
        ctx.beginPath();
        ctx.arc(cx, cy, 38, 0, Math.PI * 2);
        ctx.closePath();
        ctx.fillStyle = '#070b14';
        ctx.fill();
        ctx.lineWidth = 3;
        ctx.strokeStyle = borderCol;
        ctx.stroke();
        if (img) {
          ctx.clip();
          ctx.drawImage(img, cx - 38, cy - 38, 76, 76);
        }
        ctx.restore();

        // Name & Points
        ctx.textAlign = 'left';
        ctx.fillStyle = '#f8fafc';
        ctx.font = '800 20px sans-serif';
        ctx.fillText(String(name).slice(0, 15), x + 118, y + 48);

        ctx.fillStyle = borderCol;
        ctx.font = '900 42px sans-serif';
        ctx.fillText(String(score), x + 118, y + 96);

        ctx.fillStyle = '#94a3b8';
        ctx.font = '800 12px sans-serif';
        ctx.fillText('POINTS', x + 118, y + 118);
      }

      // 3. Side-by-Side Fighter Cards + VS Circle
      drawFighterCard(56, 200, 355, 140, data.youName, data.youScore, youImg, isWin, '#facc15');
      drawFighterCard(489, 200, 355, 140, data.oppName, data.oppScore, oppImg, isLoss, '#38bdf8');

      ctx.fillStyle = '#131b2e';
      ctx.beginPath();
      ctx.arc(W / 2, 270, 24, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#26334d';
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.fillStyle = '#94a3b8';
      ctx.font = '900 14px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('VS', W / 2, 275);

      // 4. 4-Stat Strip (CORRECT | AVG ANSWER | BEST STREAK | FASTEST)
      const stats = [
        { val: data.correct, lbl: 'CORRECT' },
        { val: data.avgTime, lbl: 'AVG ANSWER' },
        { val: data.bestStreak, lbl: 'BEST STREAK' },
        { val: data.fastest, lbl: 'FASTEST' }
      ];
      const boxW = 186, gap = 14, startX = 56;
      stats.forEach(function(st, i) {
        const bx = startX + i * (boxW + gap);
        ctx.fillStyle = '#101726';
        ctx.beginPath();
        ctx.roundRect(bx, 372, boxW, 104, 16);
        ctx.fill();
        ctx.strokeStyle = '#1e293b';
        ctx.lineWidth = 2;
        ctx.stroke();

        ctx.textAlign = 'center';
        ctx.fillStyle = '#f8fafc';
        ctx.font = '900 28px sans-serif';
        ctx.fillText(st.val, bx + boxW / 2, 424);

        ctx.fillStyle = '#94a3b8';
        ctx.font = '800 12px sans-serif';
        ctx.fillText(st.lbl, bx + boxW / 2, 452);
      });

      // 5. Locked Official Brand & Game Link Footer
      ctx.fillStyle = '#101726';
      ctx.beginPath();
      ctx.roundRect(56, 506, W - 112, 82, 16);
      ctx.fill();
      ctx.strokeStyle = 'rgba(250,204,21,0.35)';
      ctx.lineWidth = 1.5;
      ctx.stroke();

      ctx.textAlign = 'center';
      ctx.fillStyle = '#facc15';
      ctx.font = '900 18px sans-serif';
      ctx.fillText('⚔️ DOUBLE SAGE — TWO MINDS • ONE CROWN', W / 2, 540);

      ctx.fillStyle = '#38bdf8';
      ctx.font = '700 16px sans-serif';
      ctx.fillText('Play free now: ' + data.link, W / 2, 568);

      canvas.toBlob(function(blob) { onDone(blob); }, 'image/png');
    });
  } catch (e) {
    onDone(null);
  }
}
function renderVictoryPoster(containerId, winnerName, pointsText, subtitleText, avatarKey, mood) {
  const poster = document.getElementById(containerId);
  if (!poster) return;
  poster.innerHTML = '';
  const officialLink = location.origin;
  const isSoloBoard = (containerId === 'botVictoryPoster' && botState);

  let outcome = 'win'; // 'win' | 'loss' | 'tie'
  let youName = 'You';
  let oppName = 'Sage Bot';
  let youScore = 0;
  let oppScore = 0;
  let youAv = getSelectedAvatar();
  let oppAv = 'black_man';
  let correctCount = 0;
  let totalRounds = 6;
  let avgTime = '—';
  let bestStreak = 0;
  let fastestTime = '—';
  let historyRows = [];

  if (isSoloBoard) {
    const customSoloName = ((document.getElementById('soloNameInput') || {}).value || localStorage.getItem('ds_player_name') || '').trim();
    youName = customSoloName || 'You';
    oppName = botState.isBoss ? 'Boss Pilitus' : 'Sage Bot';
    youScore = botState.userScore || 0;
    oppScore = botState.botScore || 0;
    outcome = youScore > oppScore ? 'win' : (oppScore > youScore ? 'loss' : 'tie');
    historyRows = botState.history || [];
    totalRounds = historyRows.length || botState.totalRounds || 6;
    correctCount = historyRows.filter(function(h) { return h.youPts > 0; }).length;
    bestStreak = botState.bestStreak || correctCount;
    if (botState.times && botState.times.length) {
      const sum = botState.times.reduce(function(a, b) { return a + b; }, 0);
      avgTime = (sum / botState.times.length).toFixed(1) + 's';
      fastestTime = Math.min.apply(null, botState.times).toFixed(1) + 's';
    }
  } else if (window.lastRoomData && Array.isArray(window.lastRoomData.players)) {
    const ranked = window.lastRoomData.players.filter(function(p) { return !p.is_umpire; })
      .sort(function(a, b) { return (b.score - a.score) || (a.total_time - b.total_time); });
    const meP = ranked.find(function(p) { return p.id === myPlayerId; }) || ranked[0];
    const otherP = ranked.find(function(p) { return meP && p.id !== meP.id; }) || ranked[1];
    if (meP) {
      youName = meP.name;
      youScore = meP.score;
      youAv = meP.avatar;
      totalRounds = window.lastRoomData.total_rounds || 6;
      correctCount = Math.round(youScore / 5);
      avgTime = meP.total_time ? (meP.total_time / Math.max(1, totalRounds)).toFixed(1) + 's' : '—';
      fastestTime = meP.total_time ? meP.total_time + 's' : '—';
      bestStreak = correctCount;
    }
    if (otherP) {
      oppName = otherP.name;
      oppScore = otherP.score;
      oppAv = otherP.avatar;
    }
    if (mood === 'tie') outcome = 'tie';
    else if (meP && ranked[0] && ranked[0].id !== meP.id) outcome = 'loss';
    else outcome = 'win';
  }
  poster.className = 'res-board ' + (outcome === 'win' ? 'res-board-win' : (outcome === 'loss' ? 'res-board-loss' : 'res-board-tie'));

  const kickerText = isSoloBoard
    ? ((botState.isBoss ? 'HOUSE OF PILITUS' : 'SOLO VS SAGE BOT') + ' · ' + String(botState.style || 'TRIVIA').toUpperCase())
    : String(subtitleText || 'MULTIPLAYER ARENA').toUpperCase();
  const mainHeading = outcome === 'win' ? 'VICTORY' : (outcome === 'loss' ? 'DEFEAT' : 'DRAW MATCH');
  const headClass = outcome === 'win' ? 'res-headline-win' : (outcome === 'loss' ? 'res-headline-loss' : 'res-headline-tie');
  const margin = Math.abs(youScore - oppScore);
  const summaryLine = outcome === 'win'
    ? ('You defeated ' + oppName + ' by ' + margin + ' points!')
    : (outcome === 'loss'
      ? (oppName + ' defeated you by ' + margin + ' points. Ready for a rematch?')
      : ('Dead heat! You and ' + oppName + ' tied at ' + youScore + ' points.'));

  const avImg = document.createElement('img');
  avImg.src = getAvatarSrc(outcome === 'loss' ? oppAv : youAv, outcome === 'tie' ? 'neutral' : 'champion');

  let roundsHtml = '';
  if (historyRows.length) {
    roundsHtml = '<div class="res-rounds-box"><div class="res-kicker" style="margin-bottom:6px;">ROUND BY ROUND</div>' +
      historyRows.map(function(row) {
        return '<div class="res-round-row">' +
          '<div style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1;"><b style="color:var(--muted);margin-right:8px;">R' + row.r + '</b><span style="color:var(--text);">' + escapeHtml(row.q) + '</span></div>' +
          '<div style="display:flex;gap:12px;font-weight:900;flex-shrink:0;">' +
            '<span style="color:' + (row.youPts > 0 ? 'var(--gold)' : 'var(--muted)') + ';">+' + row.youPts + '</span>' +
            '<span style="color:' + (row.oppPts > 0 ? 'var(--accent)' : 'var(--muted)') + ';">+' + row.oppPts + '</span>' +
          '</div>' +
        '</div>';
      }).join('') +
    '</div>';
  }

  poster.innerHTML =
    '<div class="res-kicker">' + escapeHtml(kickerText) + '</div>' +
    '<h2 class="res-headline ' + headClass + '">' + escapeHtml(mainHeading) + '</h2>' +
    '<div class="res-subline">' + escapeHtml(summaryLine) + '</div>' +
    '<div class="res-vs-grid">' +
      '<div class="res-fighter-box ' + (outcome === 'win' ? 'res-fighter-winner' : '') + '">' +
        (outcome === 'win' ? '<span class="res-winner-tag">WINNER</span>' : '') +
        '<img class="res-av" src="' + getAvatarSrc(youAv, outcome === 'win' ? 'winning' : (outcome === 'loss' ? 'losing' : 'neutral')) + '" alt="' + escapeHtml(youName) + '">' +
        '<div>' +
          '<div style="font-size:13px;font-weight:800;color:var(--text);">' + escapeHtml(youName) + '</div>' +
          '<div style="font-size:30px;font-weight:900;color:var(--gold);line-height:1.1;">' + youScore + '</div>' +
          '<div style="font-size:10px;font-weight:800;color:var(--muted);">POINTS</div>' +
        '</div>' +
      '</div>' +
      '<div class="res-vs-badge">VS</div>' +
      '<div class="res-fighter-box ' + (outcome === 'loss' ? 'res-fighter-winner' : '') + '">' +
        (outcome === 'loss' ? '<span class="res-winner-tag">WINNER</span>' : '') +
        '<img class="res-av" style="border-color:var(--accent);" src="' + getAvatarSrc(oppAv, outcome === 'loss' ? 'winning' : 'neutral') + '" alt="' + escapeHtml(oppName) + '">' +
        '<div>' +
          '<div style="font-size:13px;font-weight:800;color:var(--text);">' + escapeHtml(oppName) + '</div>' +
          '<div style="font-size:30px;font-weight:900;color:var(--accent);line-height:1.1;">' + oppScore + '</div>' +
          '<div style="font-size:10px;font-weight:800;color:var(--muted);">POINTS</div>' +
        '</div>' +
      '</div>' +
    '</div>' +
       '<div class="res-stats-4">' +
      '<div class="res-stat-card"><div class="res-stat-val">' + correctCount + '/' + totalRounds + '</div><div class="res-stat-lbl">CORRECT</div></div>' +
      '<div class="res-stat-card"><div class="res-stat-val">' + avgTime + '</div><div class="res-stat-lbl">AVG ANSWER</div></div>' +
      '<div class="res-stat-card"><div class="res-stat-val">' + bestStreak + '</div><div class="res-stat-lbl">BEST STREAK</div></div>' +
      '<div class="res-stat-card"><div class="res-stat-val">' + fastestTime + '</div><div class="res-stat-lbl">FASTEST</div></div>' +
    '</div>' +
    roundsHtml;

  const missedList = isSoloBoard ? historyRows.filter(function(h) { return h.youPts === 0; }) : [];
  if (missedList.length) {
    window._lastMissedQuestions = missedList;
    const revRow = document.createElement('div');
    revRow.style.marginBottom = '10px';
    const revBtn = document.createElement('button');
    revBtn.className = 'btn btn-dark btn-sm';
    revBtn.type = 'button';
    revBtn.style.borderColor = 'var(--accent)';
    revBtn.style.color = 'var(--accent)';
    revBtn.style.padding = '10px 18px';
    revBtn.textContent = '📖 Review misses (' + missedList.length + ')';
    revBtn.onclick = function() { openReviewMisses(); };
    revRow.appendChild(revBtn);
    poster.appendChild(revRow);
  }

  // Keep Official Link & Downloadable PNG Share Card Bar
  const shareBox = document.createElement('div');
  shareBox.className = 'victory-share-box';
  const row = document.createElement('div');
  row.className = 'row';
  const inp = document.createElement('input');
  inp.id = 'victoryShareUrlInput';
  inp.value = officialLink;
  inp.readOnly = true;
  inp.style.fontSize = '12px';
  inp.style.padding = '8px 10px';
  const btn = document.createElement('button');
  btn.className = 'btn btn-gold btn-sm';
  btn.type = 'button';
  btn.textContent = '📤 Share result';
  btn.onclick = function() {
      const msg = (outcome === 'win' ? '🏆 DOUBLE SAGE VICTORY!\n' : (outcome === 'loss' ? '⚔️ DOUBLE SAGE REMATCH NEEDED!\n' : '🤝 DOUBLE SAGE DRAW!\n'))
      + '👑 ' + summaryLine + ' (' + youScore + ' vs ' + oppScore + ')'
      + '\n\nThink you can beat me? Play Double Sage here:\n' + officialLink;
    const cardPayload = {
      outcome: outcome,
      kicker: kickerText,
      heading: mainHeading,
      summary: summaryLine,
      youName: youName,
      oppName: oppName,
      youScore: youScore,
      oppScore: oppScore,
      youAvSrc: getAvatarSrc(youAv, outcome === 'win' ? 'winning' : (outcome === 'loss' ? 'losing' : 'neutral')),
      oppAvSrc: getAvatarSrc(oppAv, outcome === 'loss' ? 'winning' : 'neutral'),
      correct: correctCount + '/' + totalRounds,
      avgTime: avgTime,
      bestStreak: String(bestStreak),
      fastest: fastestTime,
      link: officialLink
    };
    buildVictoryCardBlob(cardPayload, function(blob) {
      if (blob && navigator.share && navigator.canShare) {
        const file = new File([blob], 'DoubleSage_' + mainHeading.replace(/\s+/g, '_') + '.png', { type: 'image/png' });
        if (navigator.canShare({ files: [file] })) {
          navigator.share({ title: 'Double Sage — ' + mainHeading, text: msg, url: officialLink, files: [file] }).catch(function() {});
          return;
        }
      }
      if (blob) {
        const dlUrl = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = dlUrl;
        a.download = 'DoubleSage_' + mainHeading.replace(/\s+/g, '_') + '.png';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(dlUrl);
      }
      if (navigator.clipboard) navigator.clipboard.writeText(msg);
      alert(mainHeading + ' Card downloaded & invite link copied!\n\n' + msg);
    });
  };
  row.appendChild(inp);
  row.appendChild(btn);
  shareBox.appendChild(row);
  poster.appendChild(shareBox);
}
function saveActiveRoomSession(code, pid, sec) {
  localStorage.setItem('ds_active_room', code);
  localStorage.setItem('ds_active_pid', pid);
  if (sec) localStorage.setItem('ds_active_sec', sec);
}
function clearSavedRoom() {
  localStorage.removeItem('ds_active_room');
  localStorage.removeItem('ds_active_pid');
  localStorage.removeItem('ds_active_sec');
  const b = document.getElementById('rejoinBanner');
  if (b) b.classList.add('hidden');
}
async function confirmLeaveRoom() {
  if (!confirm('Leave the current match and return to Home?')) return;
  if (currentCode && myPlayerId) {
    try { await apiPost('/api/leave', { code: currentCode, player_id: myPlayerId }); } catch (e) {}
  }
  finishAndGoHome();
}
function finishAndGoHome() {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = null;
  currentCode = '';
  myPlayerId = '';
  myPlayerSecret = '';
  if (typeof clearSavedRoom === 'function') clearSavedRoom();
  const roomView = document.getElementById('roomView');
  const homeView = document.getElementById('homeView');
  if (roomView) roomView.classList.add('hidden');
  if (homeView) homeView.classList.remove('hidden');
}
async function checkSavedRoomBanner() {
  const code = localStorage.getItem('ds_active_room');
  const pid = localStorage.getItem('ds_active_pid');
  const sec = localStorage.getItem('ds_active_sec') || '';
  const banner = document.getElementById('rejoinBanner');
  if (!code || !pid || !banner) return;
  try {
    const r = await fetch('/api/state/' + code + '?pid=' + encodeURIComponent(pid) + '&sec=' + encodeURIComponent(sec));
    const data = await r.json();
    if (data.ok && data.room && data.room.phase !== 'gameover') {
      if (data.room.players.some(function(p) { return p.id === pid; })) {
        document.getElementById('rejoinBannerText').textContent = 'Room ' + code + ' • Round ' + data.room.current_round + '/' + data.room.total_rounds;
        banner.classList.remove('hidden');
        return;
      }
    }
  } catch (e) {}
  clearSavedRoom();
}
async function rejoinSavedRoom() {
  const code = localStorage.getItem('ds_active_room');
  const pid = localStorage.getItem('ds_active_pid');
  const sec = localStorage.getItem('ds_active_sec') || '';
  if (!code || !pid) return;
  try {
    const r = await fetch('/api/state/' + code + '?pid=' + encodeURIComponent(pid) + '&sec=' + encodeURIComponent(sec));
    const data = await r.json();
    if (data.ok && data.room) {
      document.getElementById('rejoinBanner').classList.add('hidden');
      enterRoom(data.room, pid, sec);
    } else {
      alert('Room ended or expired.');
      clearSavedRoom();
    }
  } catch (e) { alert('Network error — tap Rejoin again.'); }
}
// --- MULTIPLAYER ROOMS ---
let currentCode = '';
let myPlayerId = '';
let myPlayerSecret = '';
let pollTimer = null;
let lastAutoFilledRound = '';
let lastSpokenMpKey = '';
let lastMpSfxKey = '';


async function apiPost(url, body) {
  const payload = Object.assign({}, body || {});
  if (myPlayerSecret && !payload.player_secret) {
    payload.player_secret = myPlayerSecret;
  }
  const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
  return res.json();
}
async function createRoom() {
  const name = document.getElementById('hostNameInput').value.trim() || 'Host';
  let mode = document.getElementById('gameModeSelect').value;
  const packEl = document.getElementById('createPackSelect');
  const chosenPack = packEl ? packEl.value : 'pro:naija';
  localStorage.setItem('ds_preferred_room_pack', chosenPack);
  if (chosenPack === 'pro:spelling') {
    mode = (mode === 'umpire' || mode === 'spelling_umpire') ? 'spelling_umpire' : 'spelling_duel';
  }
  const rounds = parseInt(document.getElementById('roundsInput').value || 6, 10);
  const timer = parseInt(document.getElementById('timerInput').value || 30, 10);
  const res = await apiPost('/api/create', { name: name, avatar: getSelectedAvatar(), mode: mode, rounds: rounds, timer: timer });
  if (res.ok) enterRoom(res.room, res.player_id, res.player_secret);
  else alert(res.error || 'Failed to create room');
}
async function joinRoom(opts) {
  const joinInp = document.getElementById('joinNameInput');
  const hostInp = document.getElementById('hostNameInput');
  const name = (joinInp && joinInp.value.trim()) || (hostInp && hostInp.value.trim()) || 'Player';
  const code = ((document.getElementById('joinCodeInput') || {}).value || '').trim().toUpperCase();
  if (!code) { alert('Enter a 4-letter room code'); return; }

  if (!opts) {
    try {
      const st = await fetch('/api/state/' + code).then(function(r) { return r.json(); });
      if (st.ok && st.room && st.room.is_special_event) {
        const savedPass = localStorage.getItem('ds_my_tourney_pass') || '';
        const passInp = document.getElementById('specialPassInput');
        if (passInp && savedPass) passInp.value = savedPass;
        document.getElementById('specialJoinModal').classList.remove('hidden');
        return;
      }
    } catch (e) {}
  }

  const payload = {
    code: code,
    name: name,
    avatar: getSelectedAvatar(),
    old_player_id: myPlayerId,
    old_player_secret: myPlayerSecret || localStorage.getItem('ds_active_sec') || '',
    pass_code: (opts && opts.pass_code) || '',
    spectator: Boolean(opts && opts.spectator)
  };
  const res = await apiPost('/api/join', payload);
  if (res.ok) enterRoom(res.room, res.player_id, res.player_secret);
  else alert(res.error || 'Could not join room');
}

function confirmSpecialJoin(asSpectator) {
  const passVal = ((document.getElementById('specialPassInput') || {}).value || '').trim().toUpperCase();
  if (!asSpectator && !passVal) {
    alert('Enter your Pass Code (e.g. SAGE-1234) or tap Watch Live as Spectator.');
    return;
  }
  document.getElementById('specialJoinModal').classList.add('hidden');
  joinRoom({ pass_code: passVal, spectator: asSpectator });
}
function enterRoom(room, pid, sec) {
  currentCode = room.code;
  myPlayerId = pid;
  myPlayerSecret = sec || localStorage.getItem('ds_active_sec') || '';
  lastAutoFilledRound = '';
  saveActiveRoomSession(room.code, pid, myPlayerSecret);
  document.getElementById('homeView').classList.add('hidden');
  document.getElementById('roomView').classList.remove('hidden');
  renderQB();
  renderRoom(room);
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = setInterval(async function() {
    try {
      const r = await fetch('/api/state/' + currentCode + '?pid=' + encodeURIComponent(myPlayerId) + '&sec=' + encodeURIComponent(myPlayerSecret));
      const data = await r.json();
      if (data.ok) renderRoom(data.room);
    } catch (e) {}
  }, 1500);
}
function copyInviteLink() {
  const link = location.origin + '/?room=' + currentCode;
  if (navigator.clipboard) navigator.clipboard.writeText(link);
  alert('Copied invite link: ' + link);
}
async function kickPlayer(targetId) {
  const res = await apiPost('/api/kick', { code: currentCode, host_id: myPlayerId, target_id: targetId });
  if (res.ok) renderRoom(res.room);
}
async function startMatch() {
  unlockSpeechEngine();
  const res = await apiPost('/api/start', { code: currentCode, player_id: myPlayerId });
  if (res.ok) renderRoom(res.room);
}
async function sendQuestion() {
  const qInput = document.getElementById('liveQuestionInput');
  const aInput = document.getElementById('liveAnswerInput');
  let q = (qInput ? qInput.value : '').trim();
  let a = (aInput ? aInput.value : '').trim();
  if (!a && q) a = q.split(/\s*[—\-:]\s*/)[0].trim();
  if (!q && a) q = a;
  if (!q || !a) { alert('Enter a question/word and answer first!'); return; }
  const res = await apiPost('/api/ask', { code: currentCode, player_id: myPlayerId, question: q, answer: a });
  if (res.ok) {
    if (qInput) qInput.value = '';
    if (aInput) aInput.value = '';
    renderRoom(res.room);
  } else {
    alert(res.error || 'Could not send question');
  }
}
async function submitGuess() {
  unlockSpeechEngine();
  const guess = document.getElementById('playerGuessInput').value.trim();
  const res = await apiPost('/api/guess', { code: currentCode, player_id: myPlayerId, guess: guess });
  if (res.ok) { document.getElementById('playerGuessInput').value = ''; renderRoom(res.room); }
}
async function contestRuling() {
  const res = await apiPost('/api/contest', { code: currentCode, player_id: myPlayerId });
  if (res.ok) renderRoom(res.room);
}
async function resolveContest(acceptGuesser) {
  const res = await apiPost('/api/resolve_contest', { code: currentCode, player_id: myPlayerId, accept_guesser: acceptGuesser });
  if (res.ok) renderRoom(res.room);
}
async function nextRound() {
  const res = await apiPost('/api/next_round', { code: currentCode, player_id: myPlayerId });
  if (res.ok) renderRoom(res.room);
}
async function triggerMultiplayerRematch() {
  const res = await apiPost('/api/rematch', { code: currentCode, player_id: myPlayerId });
  if (res.ok) {
    lastAutoFilledRound = '';
    lastSpokenMpKey = '';
    lastMpSfxKey = '';
    renderRoom(res.room);
  } else {
    alert(res.error || 'Could not start rematch');
  }
}
function renderRoom(room) {
  window.lastRoomData = room;
  const me = room.players.find(function(p) { return p.id === myPlayerId; });
  if (!me) { alert('Removed from room.'); finishAndGoHome(); return; }
  const isHost = (room.host_id === myPlayerId);

  const codeEl = document.getElementById('roomCodeBadge');
  const modeEl = document.getElementById('roomModeBadge');
  const roundEl = document.getElementById('roundBadge');
  if (codeEl) codeEl.textContent = 'ROOM: ' + room.code;
   const isSpellRoom = (room.mode === 'spelling_duel' || room.mode === 'spelling_umpire');
  if (modeEl) {
    modeEl.textContent = room.mode === 'spelling_umpire' ? '🐝 SPELLING (UMPIRE)'
      : (room.mode === 'spelling_duel' ? '🐝 SPELLING (1V1)'
      : (room.mode === 'umpire' ? 'UMPIRE MODE' : 'STANDARD MODE'));
  }
  if (roundEl) roundEl.textContent = 'Round ' + room.current_round + '/' + room.total_rounds;

  const sb = document.getElementById('scoreboardArea');
  if (sb) {
    sb.innerHTML = '';
    const scores = room.players.filter(function(x) { return !x.is_umpire; }).map(function(x) { return x.score; });
    const maxScore = scores.length ? Math.max.apply(null, scores) : 0;
    const minScore = scores.length ? Math.min.apply(null, scores) : 0;

    room.players.forEach(function(p) {
      const div = document.createElement('div');
      div.className = 'player-item';
      const left = document.createElement('div');
      let pMood = 'neutral';
      if (!p.is_umpire && maxScore > minScore) {
        if (p.score === maxScore) pMood = 'winning';
        else if (p.score === minScore) pMood = 'losing';
      }
      const miniAv = document.createElement('img');
      miniAv.className = 'mini-avatar' + (pMood === 'winning' ? ' av-winning' : (pMood === 'losing' ? ' av-losing' : ''));
      miniAv.src = getAvatarSrc(p.avatar, pMood);
      left.appendChild(miniAv);
      const nameB = document.createElement('b');
      nameB.textContent = p.name;
      left.appendChild(nameB);
      if (p.id === myPlayerId) left.appendChild(document.createTextNode(' (You)'));

      const right = document.createElement('div');
      if (p.is_umpire) {
        const uBadge = document.createElement('span');
        uBadge.className = 'badge';
        uBadge.style.color = 'var(--gold)';
        uBadge.textContent = '🎙 Umpire';
        right.appendChild(uBadge);
      } else {
        const sSpan = document.createElement('span');
        sSpan.style.fontWeight = '900';
        sSpan.style.color = 'var(--green)';
        sSpan.textContent = p.score + ' pts ';
        const tSpan = document.createElement('span');
        tSpan.style.fontSize = '11px';
        tSpan.style.color = 'var(--muted)';
        tSpan.textContent = '(' + p.total_time + 's)';
        right.appendChild(sSpan);
        right.appendChild(tSpan);
      }
      if (isHost && p.id !== myPlayerId) {
        const kBtn = document.createElement('button');
        kBtn.className = 'pill';
        kBtn.type = 'button';
        kBtn.style.marginLeft = '6px';
        kBtn.textContent = 'Kick';
        kBtn.onclick = function() { kickPlayer(p.id); };
        right.appendChild(kBtn);
      }
      div.appendChild(left);
      div.appendChild(right);
      sb.appendChild(div);
    });
  }

  ['lobbyPhase', 'askingPhase', 'answeringPhase', 'reviewPhase', 'gameoverPhase'].forEach(function(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add('hidden');
  });

  if (room.phase === 'lobby') {    
    document.getElementById('lobbyPhase').classList.remove('hidden');
    document.getElementById('startMatchBtn').classList.toggle('hidden', !isHost);
  } else if (room.phase === 'asking') {
    document.getElementById('askingPhase').classList.remove('hidden');
    const setter = room.players.at(room.setter_idx % room.players.length);
    const amAsker = (room.mode === 'umpire') ? me.is_umpire : (setter && setter.id === myPlayerId);
    document.getElementById('askerControls').classList.toggle('hidden', !amAsker);
    document.getElementById('waitingAskerBox').classList.toggle('hidden', amAsker);
        if (amAsker) {
      const isUmp = (room.mode === 'umpire' || room.mode === 'spelling_umpire');
      const isSpell = (room.mode === 'spelling_duel' || room.mode === 'spelling_umpire');
      document.getElementById('askerTitle').textContent = isUmp
        ? (isSpell ? '🎙 Spelling Bee Umpire: Pick or Type a Word' : '🎙 Ask All Players Simultaneously')
        : (isSpell ? '🐝 Spelling Bee: Pick or Type a Word' : '✍️ Your Turn to Set a Question');
      const liveSel = document.getElementById('livePackSelect');
      const roomCat = isSpell ? 'spelling' : 'trivia';
      if (liveSel && (liveSel.dataset.activeCat !== roomCat || !liveSel.options.length)) {
        populateGroupedPackSelect(liveSel, roomCat);
        liveSel.dataset.activeCat = roomCat;
        if (liveSel.options.length) liveSel.selectedIndex = 0;
        const qSel = document.getElementById('qbQuickSelect');
        const items = getBotPackItems(liveSel.value);
        if (qSel) {
          qSel.innerHTML = '<option value="">-- Pick Word / Question (' + items.length + ') --</option>' +
            items.map(function(it, idx) { return '<option value="' + idx + '">' + it.q + '</option>'; }).join('');
        }
      }

      const roundKey = room.code + ':' + room.current_round;
      if (lastAutoFilledRound !== roundKey) {
        lastAutoFilledRound = roundKey;
        const qBox = document.getElementById('liveQuestionInput');
        if (qBox && !qBox.value.trim()) autoPickNextQuestion(true);
      }
    }
  } else if (room.phase === 'answering') {
    document.getElementById('answeringPhase').classList.remove('hidden');
    const qEl = document.getElementById('activeQuestionText');
    const wordLen = room.answer_len || (room.answer || '').length;
    if (qEl) {
      qEl.textContent = isSpellRoom
        ? ('🐝 SPELLING BEE: Listen carefully and spell the word! (' + wordLen + ' letters)')
        : ('❓ ' + room.question);
    }
    const spokenKey = room.code + ':' + room.current_round + ':' + room.hint;
    if (lastSpokenMpKey !== spokenKey) {
      lastSpokenMpKey = spokenKey;
      if (isSpellRoom) {
        if (room.answer) speakSpellingWord(room.question, room.answer);
        else speakMpSpellingFromServer(room.code);
      } else {
        speakSageQuestion(room.question);
      }
    } 
    document.getElementById('activeHintText').textContent = '💡 Hint: ' + room.hint;
    const mpRepBtn = document.getElementById('mpReplayWordBtn');
    if (mpRepBtn) mpRepBtn.classList.toggle('hidden', !isSpellRoom);
    const setter = room.players.at(room.setter_idx % room.players.length);
    const isAsker = (room.mode === 'umpire') ? me.is_umpire : (setter && setter.id === myPlayerId);
    const alreadySubmitted = Boolean(room.submissions && room.submissions[myPlayerId]);
    document.getElementById('guesserInputBox').classList.toggle('hidden', isAsker || alreadySubmitted);
    const waitBox = document.getElementById('submittedWaitBox');
    waitBox.classList.toggle('hidden', !isAsker && !alreadySubmitted);
    if (isAsker) {
      waitBox.textContent = '⏳ Players are answering...';
      waitBox.style.color = 'var(--accent)';
      waitBox.style.fontWeight = '700';
    } else if (alreadySubmitted) {
      waitBox.textContent = '✔ Answer submitted! Waiting for remaining players...';
      waitBox.style.color = 'var(--green)';
      waitBox.style.fontWeight = '700';
    }
    const rem = Math.max(0, Math.ceil(room.timer - ((Date.now() / 1000) - room.question_sent_at)));
    document.getElementById('countdownDisplay').textContent = '⏱ ' + rem + 's';
    const tickKey = room.code + ':' + room.current_round + ':tick:' + rem;
    if (rem > 0 && rem <= 5 && lastMpSfxKey !== tickKey) {
      lastMpSfxKey = tickKey;
      playSfx('tick');
    }
    if (rem <= 0 && isHost) apiPost('/api/timeout', { code: currentCode, player_id: myPlayerId });
  } else if (room.phase === 'review') {
    document.getElementById('reviewPhase').classList.remove('hidden');
    document.getElementById('revealAnswerText').textContent = room.answer;
    const revKey = room.code + ':' + room.current_round + ':review';
if (lastMpSfxKey !== revKey) {
  lastMpSfxKey = revKey;
  const mySub = room.submissions && room.submissions[myPlayerId];
  if (mySub) playSfx(mySub.correct ? 'correct' : 'wrong');
}
    const subList = document.getElementById('submissionsList');
    subList.innerHTML = '';
    const subs = Object.values(room.submissions || {});
    if (!subs.length) {
      const emptyP = document.createElement('p');
      emptyP.style.color = 'var(--muted)';
      emptyP.textContent = 'No answers submitted (0 pts).';
      subList.appendChild(emptyP);
    } else {
      subs.forEach(function(s) {
        const row = document.createElement('div');
        row.className = 'player-item';
        const left = document.createElement('div');
        const b = document.createElement('b');
        b.textContent = s.name + ': ';
        left.appendChild(b);
        left.appendChild(document.createTextNode(s.guess));
        const right = document.createElement('div');
        right.style.fontWeight = '800';
        right.style.color = s.correct ? 'var(--green)' : 'var(--red)';
        right.textContent = s.correct ? ('✅ +5 pts (' + s.time + 's)') : ('❌ 0 pts (' + s.time + 's)');
        row.appendChild(left);
        row.appendChild(right);
        subList.appendChild(row);
      });
    }
    const contestArea = document.getElementById('contestArea');
    if (room.mode === 'standard') {
      contestArea.classList.remove('hidden');
      const setter = room.players.at(room.setter_idx % room.players.length);
      const amSetter = setter && setter.id === myPlayerId;
      document.getElementById('contestBtn').classList.toggle('hidden', amSetter || room.contest_pending);
      document.getElementById('setterApprovalBox').classList.toggle('hidden', !amSetter || !room.contest_pending);
    } else {
      contestArea.classList.add('hidden');
    }
    document.getElementById('nextRoundBtn').classList.toggle('hidden', !isHost || room.contest_pending);
  } else if (room.phase === 'gameover') {
    const goKey = room.code + ':gameover';
if (lastMpSfxKey !== goKey) {
  lastMpSfxKey = goKey;
  playSfx('fanfare');
}
    document.getElementById('gameoverPhase').classList.remove('hidden');
        const rematchBtn = document.getElementById('mpRematchBtn');
    if (rematchBtn) rematchBtn.classList.toggle('hidden', !isHost);
    const ranked = room.players.filter(function(p) { return !p.is_umpire; }).sort(function(a, b) { return (b.score - a.score) || (a.total_time - b.total_time); });
    const champ = ranked.at(0);
    const second = ranked.at(1);
    if (champ) {
      const isTrueMpTie = Boolean(second && champ.score === second.score && champ.total_time === second.total_time);
      renderVictoryPoster(
        'mpVictoryPoster',
        isTrueMpTie ? 'TIED CHAMPIONS' : champ.name,
        champ.score + ' Points (' + champ.total_time + 's)',
        'Room ' + room.code,
        champ.avatar,
        isTrueMpTie ? 'tie' : 'champion'
      );
    }
    const pod = document.getElementById('finalPodium');
    pod.innerHTML = '';
    ranked.forEach(function(p, idx) {
      const medal = idx === 0 ? '🥇' : idx === 1 ? '🥈' : idx === 2 ? '🥉' : '#' + (idx + 1);
      const row = document.createElement('div');
      row.className = 'player-item';
      const left = document.createElement('div');
      const b = document.createElement('b');
      b.textContent = medal + ' ' + p.name;
      left.appendChild(b);
      const right = document.createElement('div');
      const g = document.createElement('b');
      g.style.color = 'var(--gold)';
      g.textContent = p.score + ' pts';
      right.appendChild(g);
      right.appendChild(document.createTextNode(' (' + p.total_time + 's)'));
      row.appendChild(left);
      row.appendChild(right);
      pod.appendChild(row);
    });
  }
}

// --- SAGE BOT SOLO DUEL ---
let botState = null;
let botTimerInterval = null;

function computeSmartHint(ans) {
  const raw = String(ans || '').trim();
  const words = raw.split(/\s+/).filter(Boolean).length;
  let letters = 0, digits = 0;
  for (let i = 0; i < raw.length; i++) {
    const ch = raw.charAt(i);
    if (/[a-zA-Z]/.test(ch)) letters++;
    else if (/[0-9]/.test(ch)) digits++;
  }
  const parts = [];
  if (letters > 0) {
    parts.push(words + (words === 1 ? ' word' : ' words'));
    parts.push(letters + (letters === 1 ? ' letter' : ' letters'));
  }
  if (digits > 0) parts.push(digits + (digits === 1 ? ' digit' : ' digits'));
  return parts.join(', ');
}
function wordsToDigitsInText(str) {
  const ones = {
    zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9,
    ten: 10, eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16,
    seventeen: 17, eighteen: 18, nineteen: 19
  };
  const tens = { twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90 };
  const ordinals = {
    first: '1st', second: '2nd', third: '3rd', fourth: '4th', fifth: '5th',
    sixth: '6th', seventh: '7th', eighth: '8th', ninth: '9th', tenth: '10th',
    eleventh: '11th', twelfth: '12th', twentieth: '20th', thirtieth: '30th'
  };

  let tokens = str.replace(/-/g, ' ').split(/\s+/).filter(Boolean);
  tokens = tokens.map(function(t) { return ordinals[t] || t; });

  // Handle spoken 4-digit years like "nineteen sixty three" -> "1963"
  if (tokens.length >= 2 && tokens.length <= 4 && ones[tokens[0]] >= 11 && ones[tokens[0]] <= 19 && tens[tokens[1]]) {
    const century = ones[tokens[0]] * 100;
    const dec = tens[tokens[1]];
    const unit = (tokens[2] && ones[tokens[2]] !== undefined && ones[tokens[2]] < 10) ? ones[tokens[2]] : 0;
    if (tokens.length === 2 || (tokens.length === 3 && unit > 0)) {
      return String(century + dec + unit);
    }
  }

  // General number-word sequence parser (e.g. "thirty six" -> "36", "two thousand twenty six" -> "2026")
  const out = [];
  let total = 0, current = 0, inNum = false;
  for (let i = 0; i < tokens.length; i++) {
    const w = tokens[i];
    if (w === 'and' && inNum) continue;
    if (ones[w] !== undefined) {
      current += ones[w];
      inNum = true;
    } else if (tens[w] !== undefined) {
      current += tens[w];
      inNum = true;
    } else if (w === 'hundred' && inNum) {
      current = (current || 1) * 100;
    } else if (w === 'thousand' && inNum) {
      total += (current || 1) * 1000;
      current = 0;
    } else if (w === 'million' && inNum) {
      total += (current || 1) * 1000000;
      current = 0;
    } else {
      if (inNum) {
        out.push(String(total + current));
        total = 0; current = 0; inNum = false;
      }
      out.push(w);
    }
  }
  if (inNum) out.push(String(total + current));
  return out.join(' ');
}

function normBotText(s) {
  const cleaned = String(s || '').toLowerCase().replace(/[^a-z0-9\s-]/g, '').replace(/\s+/g, ' ').trim();
  return wordsToDigitsInText(cleaned);
}
function getBotPackItems(packVal) {
  if (!packVal) return [];
  const packs = getAllAvailablePacks();
  if (packVal.startsWith('custom:')) {
    const pid = packVal.slice(7);
    const store = (typeof getPackStore === 'function') ? getPackStore() : { packs: {} };
    const p = store.packs && store.packs[pid];
    if (p && Array.isArray(p.items)) return p.items.slice();
    if (Array.isArray(p)) return p.slice();
    return [];
  }
  const key = packVal.startsWith('pro:') ? packVal.slice(4) : packVal;
  if (packs[key] && Array.isArray(packs[key].items)) return packs[key].items.slice();
  const store = (typeof getPackStore === 'function') ? getPackStore() : { packs: {} };
  const p = store.packs && store.packs[key];
  return (p && Array.isArray(p.items)) ? p.items.slice() : [];
}
function startBotMatch() {
  unlockSpeechEngine();
  const style = (window.wizardState && window.wizardState.soloCat) || 'trivia';
  let packVal = document.getElementById('botPackSelect').value;
  if (style === 'spelling' && !packVal.startsWith('custom:') && packVal.indexOf('spell') === -1) {
    packVal = 'pro:spelling';
  }
  const diff = document.getElementById('botDiffSelect').value;
  const roundsEl = document.getElementById('botRoundsSelect');
  const chosenRounds = roundsEl ? parseInt(roundsEl.value, 10) : 6;
  const items = getBotPackItems(packVal);
  if (!items.length) { alert('Select a pack with questions!'); return; }
  botState = { items: items, used: {}, diff: diff, style: style, round: 1, totalRounds: chosenRounds, userScore: 0, botScore: 0, currentQ: '', currentA: '', lastUserMissed: false, history: [], streak: 0, bestStreak: 0, times: [], roundStartMs: Date.now() };
  document.getElementById('homeView').classList.add('hidden');
  document.getElementById('botView').classList.remove('hidden');
  document.getElementById('botDiffBadge').textContent = '🤖 ' + diff.toUpperCase() + ' BOT';
  updateBotScores();
  runBotTurn();
}

function exitBotMatch(skipConfirm) {
  const isOver = !document.getElementById('botGameoverBox').classList.contains('hidden');
  if (!skipConfirm && !isOver && botState && !confirm('Do you really want to give up?\n\nPress OK (YES) to quit to Home, or Cancel (NO) to keep playing.')) return;
  if (botState && botState.liveMatchId) {
    apiPost('/api/tourney/live_update', { match_id: botState.liveMatchId, ended: true });
  }
  if (botTimerInterval) clearInterval(botTimerInterval);
  botState = null;
  document.getElementById('botView').classList.add('hidden');
  document.getElementById('homeView').classList.remove('hidden');
}
function updateBotScores() {
  if (!botState) return;
  document.getElementById('botRoundBadge').textContent = 'ROUND ' + botState.round + ' OF ' + botState.totalRounds;
  const progWrap = document.getElementById('duelProgBars');
  if (progWrap) {
    const total = Math.max(1, botState.totalRounds || 6);
    const current = Math.max(1, botState.round || 1);
    let barsHtml = '';
    for (let r = 1; r <= total; r++) {
      barsHtml += '<div class="duel-prog-seg' + (r <= current ? ' active' : '') + '"></div>';
    }
    progWrap.innerHTML = barsHtml;
  }
    const activeName = ((document.getElementById('soloNameInput') || {}).value || localStorage.getItem('ds_player_name') || '').trim();
  const youNameEl = document.querySelector('.duel-fighter-you .duel-fighter-name');
  if (youNameEl) youNameEl.textContent = activeName || 'You';
  document.getElementById('botPlayerScore').textContent = botState.userScore + ' pts';
  document.getElementById('botAiScore').textContent = botState.botScore + ' pts';
  const uAv = document.getElementById('botUserAvImg');
  const bAv = document.getElementById('botAiAvImg');
  const userMood = botState.userScore > botState.botScore ? 'winning' : (botState.userScore < botState.botScore ? 'losing' : 'neutral');
  const botMood = botState.botScore > botState.userScore ? 'winning' : (botState.botScore < botState.userScore ? 'losing' : 'neutral');
  if (uAv) {
    uAv.src = getAvatarSrc(getSelectedAvatar(), userMood);
    uAv.className = 'bot-hud-av' + (userMood === 'winning' ? ' av-winning' : (userMood === 'losing' ? ' av-losing' : ''));
  }
  if (bAv) {
    bAv.src = getAvatarSrc('black_man', botMood);
    bAv.className = 'bot-hud-av' + (botMood === 'winning' ? ' av-winning' : (botMood === 'losing' ? ' av-losing' : ''));
  }
}



function hideAllBotBoxes() {
  ['botAnsweringBox', 'botAskingBox', 'botThinkingBox', 'botReviewBox', 'botGameoverBox', 'botReviewMissesBox'].forEach(function(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add('hidden');
  });
}
function pickUnusedBotItem() {
  const avail = [];
  botState.items.forEach(function(item, i) {
    if (!botState.used[i]) avail.push(i);
  });
  if (!avail.length) {
    botState.used = {};
    botState.items.forEach(function(item, i) { avail.push(i); });
  }
  const idx = avail.at(Math.floor(Math.random() * avail.length));
  botState.used[idx] = true;
  return botState.items.at(idx);
}

function runBotTurn() {
  hideAllBotBoxes();
  updateBotScores();
  if (botState.isBoss || botState.isPractice || botState.round % 2 === 1) {
    const item = pickUnusedBotItem();
    botState.currentQ = item.q;
    botState.currentA = item.a;
    const isSpell = (botState.style === 'spelling' || (!botState.isBoss && String((document.getElementById('botPackSelect') || {}).value || '').indexOf('spell') !== -1));
    if (isSpell) {
      document.getElementById('botQuestionText').textContent = '🐝 SPELLING BEE: Listen carefully and spell the word! (' + item.a.length + ' letters)';
      speakSpellingWord(item.q, item.a);
    } else {
      document.getElementById('botQuestionText').textContent = '🤖 Sage Bot asks: ' + item.q;
      speakSageQuestion(item.q);
    }
    document.getElementById('botHintText').textContent = '💡 Hint: ' + computeSmartHint(item.a);
    const repBtn = document.getElementById('botReplayWordBtn');
    if (repBtn) repBtn.classList.toggle('hidden', !isSpell);
    document.getElementById('botUserGuessInput').value = '';
    document.getElementById('botAnsweringBox').classList.remove('hidden');
    botState.roundStartMs = Date.now();
    if (botState.isTourney && botState.liveMatchId) {
  const pName = ((document.getElementById('soloNameInput') || {}).value || localStorage.getItem('ds_player_name') || 'Sage Player').trim() || 'Sage Player';
  apiPost('/api/tourney/live_update', {
    match_id: botState.liveMatchId,
    event: botState.tourneyName,
    player: pName,
    avatar: getSelectedAvatar(),
    round: botState.round,
    total_rounds: botState.totalRounds,
    score: botState.userScore,
    bot_score: botState.botScore,
    question: isSpell ? ('🐝 Spelling Bee (' + item.a.length + ' letters)') : item.q,
    last_outcome: 'answering'
  });
}
      if (botTimerInterval) clearInterval(botTimerInterval);
    if (botState.isPractice) {
      document.getElementById('botTimerBar').textContent = '∞';
    } else {
      let sec = (botState && botState.isBoss) ? 25 : 30;
      document.getElementById('botTimerBar').textContent = '⏱ ' + sec + 's';
      botTimerInterval = setInterval(function() {
        sec--;
        document.getElementById('botTimerBar').textContent = '⏱ ' + sec + 's';
        if (sec > 0 && sec <= 5) playSfx('tick');
        if (sec <= 0) {
          clearInterval(botTimerInterval);
          finishBotUserAnswer('');
        }
      }, 1000);
    }
  } else {
    document.getElementById('botCustomQInput').value = '';
    document.getElementById('botCustomAInput').value = '';
    document.getElementById('botAskingBox').classList.remove('hidden');
    botAutoFillQuestion();
  }
}

function submitBotUserGuess() {
  if (botTimerInterval) clearInterval(botTimerInterval);
  finishBotUserAnswer(document.getElementById('botUserGuessInput').value.trim());
}

function finishBotUserAnswer(guess) {
  hideAllBotBoxes();
  const isRight = Boolean(guess) && normBotText(guess) === normBotText(botState.currentA);
  botState.lastUserMissed = !isRight;
  const banner = document.getElementById('botResultBanner');
     if (isRight) {
    botState.userScore += 5;
    if (botState.isBoss) {
      botState.bossHp = Math.max(0, botState.bossHp - Math.ceil(100 / botState.totalRounds));
      const hpFill = document.getElementById('pilitusHpFill');
      const hpTxt = document.getElementById('pilitusHpText');
      if (hpFill) hpFill.style.width = botState.bossHp + '%';
      if (hpTxt) hpTxt.textContent = botState.bossHp + '% HP';
    }
    playSfx('correct');
    banner.style.color = 'var(--green)';
    banner.textContent = botState.isBoss ? '💥 Direct Hit on BOSS PILITUS! +5 pts!' : '✅ Spot on! You earned +5 pts!';
  } else {
    botState.botScore += 5;
    playSfx('wrong');
    banner.style.color = 'var(--red)';
    banner.textContent = botState.isBoss ? '🔥 BOSS PILITUS strikes back! +5 pts!' : '❌ Missed. Sage Bot gets +5 pts!';
  }
  const elapsed = Math.max(0.8, Math.round(((Date.now() - (botState.roundStartMs || Date.now())) / 100)) / 10);
  if (isRight) {
    botState.streak = (botState.streak || 0) + 1;
    botState.bestStreak = Math.max(botState.bestStreak || 0, botState.streak);
    if (!botState.times) botState.times = [];
    botState.times.push(elapsed);
  } else {
    botState.streak = 0;
  }
  if (!botState.history) botState.history = [];
  botState.history.push({
    r: botState.round,
    q: botState.currentQ || 'Round ' + botState.round,
    a: botState.currentA || '',
    userGuess: guess || 'No answer',
    isBoss: !!botState.isBoss,
    youPts: isRight ? 5 : 0,
    oppPts: isRight ? 0 : 5
  });
  document.getElementById('botRevealAnswer').textContent = botState.currentA;
  const hideContest = isRight || Boolean(botState.isTourney || botState.isBoss);
  document.getElementById('botContestBtn').classList.toggle('hidden', hideContest);
  updateBotScores();
  if (botState.isTourney && botState.liveMatchId) {
    const pName = ((document.getElementById('soloNameInput') || {}).value || localStorage.getItem('ds_player_name') || 'Sage Player').trim() || 'Sage Player';
    apiPost('/api/tourney/live_update', {
      match_id: botState.liveMatchId,
      event: botState.tourneyName,
      player: pName,
      avatar: getSelectedAvatar(),
      round: botState.round,
      total_rounds: botState.totalRounds,
      score: botState.userScore,
      bot_score: botState.botScore,
      question: botState.style === 'spelling' ? '🐝 Spelling Bee' : botState.currentQ,
      last_outcome: isRight ? 'hit' : 'miss'
    });
  }
  document.getElementById('botReviewBox').classList.remove('hidden');
}
function contestBotRuling() {
  if (!botState || !botState.lastUserMissed) return;
  botState.lastUserMissed = false;
  botState.botScore = Math.max(0, botState.botScore - 5);
  botState.userScore += 5;
  document.getElementById('botContestBtn').classList.add('hidden');
  const banner = document.getElementById('botResultBanner');
  banner.style.color = 'var(--gold)';
  banner.textContent = '⚖️ Contest Accepted! +5 pts to You!';
  updateBotScores();
}

function botAutoFillQuestion() {
  if (!botState) return;
  const item = pickUnusedBotItem();
  document.getElementById('botCustomQInput').value = item.q;
  document.getElementById('botCustomAInput').value = item.a;
}

async function verifyCustomQAInBrowser(q, a) {
  const normA = normBotText(a);
  if (!normA) return { verified: false, reason: 'Invalid answer.' };

  // 1. Strict Math Check
  const cleanedMath = q.toLowerCase().replace(/what is|calculate|solve|\?|=/g, '').replace(/x/g, '*').trim();
  if (/^[0-9+\-*/().\s]+$/.test(cleanedMath) && /[0-9]/.test(cleanedMath) && /[+\-*/]/.test(cleanedMath)) {
    try {
      const val = Function('return (' + cleanedMath + ')')();
      if (typeof val === 'number' && isFinite(val)) {
        const expected = String(Number.isInteger(val) ? val : Math.round(val * 100) / 100);
        if (normBotText(expected) === normA) return { verified: true };
        return { verified: false, reason: 'Math check failed! "' + a + '" is incorrect.' };
      }
    } catch (e) {}
  }

  // 2. Extract core keywords
  const stopWords = ['who','what','where','when','which','how','many','is','was','are','were','the','of','in','a','an','for','to','sang','song','titled','called','name','artist','musician','singer','album','track','by','nigerian','american','british','african','famous','popular','player','footballer','actor','actress','movie','film'];
  const qWords = normBotText(q).split(' ').filter(function(w) { return w.length > 1 && stopWords.indexOf(w) === -1; });
  const cleanQ = qWords.length ? qWords.join(' ') : normBotText(q);
  const ansWords = normA.split(' ').filter(function(w) { return w.length > 1; });
  const chunks = [];

  // 3. Full-Text Wikipedia Search (searches entire article bodies, tracklists & discographies)
  const queries = [(cleanQ + ' ' + a).trim(), cleanQ, a.trim()];
  for (let i = 0; i < queries.length; i++) {
    try {
      const url = 'https://wikipedia.org' + encodeURIComponent(queries.at(i)) + '&gsrlimit=5&prop=extracts&exintro=false&explaintext=true&exchars=4000&format=json&origin=*';
      const res = await fetch(url);
      const data = await res.json();
      const pages = (data.query && data.query.pages) ? Object.values(data.query.pages) : [];
      pages.forEach(function(p) {
        chunks.push(normBotText((p.title || '') + ' ' + (p.extract || '')));
      });
    } catch (e) {}
  }

  // Check if any full article links BOTH the answer AND a core keyword from the question
  for (let c = 0; c < chunks.length; c++) {
    const chunk = chunks.at(c);
    const hasAnswer = chunk.indexOf(normA) !== -1 || (ansWords.length > 0 && ansWords.every(function(w) { return chunk.indexOf(w) !== -1; }));
    const hasContext = qWords.length === 0 || qWords.some(function(kw) { return chunk.indexOf(kw) !== -1; });
    if (hasAnswer && hasContext) return { verified: true };
  }

  return { verified: false, reason: 'Fact-check failed: "' + a + '" could not be verified for that question.' };
}


async function sendQuestionToBot() {
  const q = document.getElementById('botCustomQInput').value.trim();
  const a = document.getElementById('botCustomAInput').value.trim();
  if (!q || !a) { alert('Enter a question and answer!'); return; }

  const inPack = botState && botState.items.some(function(it) {
    return normBotText(it.q) === normBotText(q) && normBotText(it.a) === normBotText(a);
  });

  if (!inPack) {
    const statusEl = document.getElementById('botAiSuggestStatus');
    if (statusEl) statusEl.textContent = '🔍 Sage Bot is fact-checking your question & answer...';
    const check = await verifyCustomQAInBrowser(q, a);
    if (statusEl) statusEl.textContent = '';
    if (!check.verified) {
      alert('🤖 Sage Bot Fact-Check Rejected!\n\n' + check.reason + '\n\nPlease enter a real factual question & answer (or tap Auto-Pick From Pack).');
      return;
    }
  }

  botState.currentQ = q;
  botState.currentA = a;
  hideAllBotBoxes();
  document.getElementById('botThinkingHint').textContent = 'Analyzing hint: ' + computeSmartHint(a);
  document.getElementById('botThinkingBox').classList.remove('hidden');
  const delay = botState.diff === 'grandmaster' ? 1800 : (botState.diff === 'pro' ? 3000 : 4200);
  const winChance = botState.diff === 'grandmaster' ? 0.85 : (botState.diff === 'pro' ? 0.60 : 0.35);
  setTimeout(function() {
    if (!botState) return;
    hideAllBotBoxes();
    const botGotIt = Math.random() < winChance;
    document.getElementById('botContestBtn').classList.add('hidden');
    const banner = document.getElementById('botResultBanner');
    if (botGotIt) {
      botState.botScore += 5;
      playSfx('wrong');
      banner.style.color = 'var(--gold)';
      banner.textContent = '🤖 Sage Bot guessed "' + a + '" (+5 pts)!';
    } else {
      botState.userScore += 5;
      playSfx('correct');
      banner.style.color = 'var(--green)';
      banner.textContent = '🎉 You stumped Sage Bot (+5 pts)!';
    }
    document.getElementById('botRevealAnswer').textContent = a;
    updateBotScores();
    document.getElementById('botReviewBox').classList.remove('hidden');
  }, delay);
}

function nextBotRound() {
  if (!botState) return;
  if (botState.round >= botState.totalRounds) {
    const showFinalCard = function() {
      hideAllBotBoxes();
      const bossHud = document.getElementById('pilitusBossHud');
      if (bossHud) bossHud.classList.add('hidden');
      const isDraw = (botState.userScore === botState.botScore);
      const customSoloName = ((document.getElementById('soloNameInput') || {}).value || localStorage.getItem('ds_player_name') || '').trim();
      const humanDisplay = customSoloName ? customSoloName.toUpperCase() : 'YOU (HUMAN)';
      const winTitle = botState.isBoss ? (humanDisplay + ' (👹 PILITUS CONQUERED!)') : humanDisplay;
      const loseTitle = botState.isBoss ? '👹 BOSS PILITUS' : 'SAGE BOT';
      const winnerLabel = botState.userScore > botState.botScore ? winTitle
        : (botState.botScore > botState.userScore ? loseTitle : 'TIE MATCH');
      const winPts = Math.max(botState.userScore, botState.botScore);
      const winAv = botState.botScore > botState.userScore ? 'black_man' : getSelectedAvatar();
      renderVictoryPoster('botVictoryPoster', winnerLabel, winPts, (botState.isBoss ? 'House of Pilitus • 25s Blitz' : 'Solo Arena • ' + botState.diff.toUpperCase()), winAv, isDraw ? 'tie' : 'champion');
      if (botState && botState.liveMatchId) {
        apiPost('/api/tourney/live_update', { match_id: botState.liveMatchId, ended: true });
      }
      if (botState.isTourney && !botState.isSpectating) {
        const pName = ((document.getElementById('soloNameInput') || {}).value || localStorage.getItem('ds_player_name') || 'Sage Player').trim() || 'Sage Player';
        const matchSec = (botState.times || []).reduce(function(sum, t) { return sum + Number(t || 0); }, 0);
        apiPost('/api/tourney/score', {
          match_id: botState.liveMatchId || ('tm_' + Math.random().toString(36).slice(2, 10)),
          name: pName,
          pts: botState.userScore,
          total_time: Math.round(matchSec * 10) / 10,
          won: botState.userScore > botState.botScore
        }).then(function() { if (typeof refreshWeeklyLeaderboard === 'function') refreshWeeklyLeaderboard(); });
      }
      playSfx('fanfare');
      document.getElementById('botGameoverBox').classList.remove('hidden');
    };

    if (botState.isBoss && typeof playPilitusKickoutAnimation === 'function') {
      playPilitusKickoutAnimation(botState.userScore >= botState.botScore, showFinalCard);
    } else {
      showFinalCard();
    }
    return;
  }
  botState.round++;
  runBotTurn();
}
function toggleAudioBar() {
  const d = document.getElementById('audioDrawer');
  if (d) d.classList.toggle('hidden');
}

function toggleCreatorBar() {
  const c = document.getElementById('creatorHubCard');
  if (c) c.classList.toggle('hidden');
}

function openHeroMode(mode) {
  const soloPanel = document.getElementById('tabPanelSolo');
  const multiWrap = document.getElementById('multiArenaWrapper');
  if (mode === 'solo') {
    if (soloPanel) soloPanel.classList.remove('hidden');
    if (multiWrap) multiWrap.classList.add('hidden');
  } else {
    if (soloPanel) soloPanel.classList.add('hidden');
    if (multiWrap) multiWrap.classList.remove('hidden');
  }
}

function switchHomeTab(tab) {
  if (tab === 'solo') { openHeroMode('solo'); return; }
  openHeroMode('multi');
  ['create', 'join'].forEach(function(t) {
    const cap = t.charAt(0).toUpperCase() + t.slice(1);
    const btn = document.getElementById('tabBtn' + cap);
    const panel = document.getElementById('tabPanel' + cap);
    if (btn) btn.classList.toggle('active', t === tab);
    if (panel) panel.classList.toggle('hidden', t !== tab);
  });
}
function syncPlayerName(val) {
  const clean = String(val || '').trim().slice(0, 24);
  if (clean) {
    localStorage.setItem('ds_player_name', clean);
  } else {
    localStorage.removeItem('ds_player_name');
  }
  ['soloNameInput', 'hostNameInput', 'joinNameInput'].forEach(function(id) {
    const el = document.getElementById(id);
    if (el && el.value !== val) el.value = val;
  });
}
window.addEventListener('DOMContentLoaded', function() {
  syncAudioUi();
  const savedName = localStorage.getItem('ds_player_name') || '';
  if (savedName) syncPlayerName(savedName);
  renderCreatorUrl();
  renderQB();
  initAvatarPickers();
  checkSavedRoomBanner();
  const params = new URLSearchParams(location.search);
  const code = params.get('room');
  if (code) {
    document.getElementById('joinCodeInput').value = code.toUpperCase().slice(0, 4);
    switchHomeTab('join');
  }
});
document.addEventListener('pointerdown', function(e) {
  if (!e.target.closest('button, select, label.pill, .avatar-opt, .tab-btn, .hero-btn, a.btn')) return;
  if (typeof audioPrefs !== 'undefined' && (!audioPrefs.sfx || audioPrefs.vol === 0)) return;
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    if (!window._dsClickCtx) window._dsClickCtx = new AudioCtx();
    if (window._dsClickCtx.state === 'suspended') window._dsClickCtx.resume();

    const now = window._dsClickCtx.currentTime;
    const osc = window._dsClickCtx.createOscillator();
    const gain = window._dsClickCtx.createGain();
    const volLevel = (typeof audioPrefs !== 'undefined' ? audioPrefs.vol / 100 : 0.7) * 0.14;

    osc.type = 'triangle';
    osc.frequency.setValueAtTime(620, now);
    osc.frequency.exponentialRampToValueAtTime(280, now + 0.045);

    gain.gain.setValueAtTime(Math.max(0.001, volLevel), now);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.05);

    osc.connect(gain);
    gain.connect(window._dsClickCtx.destination);
    osc.start(now);
    osc.stop(now + 0.055);
  } catch (err) {}
});
let activeSpeechRec = null;

function startVoiceAnswer(arena) {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    alert('Voice input is not supported in this browser. Please type your answer instead!');
    return;
  }

  const isBot = (arena === 'bot');
  const inp = document.getElementById(isBot ? 'botUserGuessInput' : 'playerGuessInput');
  const btn = document.getElementById(isBot ? 'botMicBtn' : 'mpMicBtn');
  if (!inp || inp.disabled) return;

  if (activeSpeechRec) {
    try { activeSpeechRec.stop(); } catch (e) {}
    activeSpeechRec = null;
    return;
  }

  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
  const isSpellingRound = isBot
    ? (botState && (botState.style === 'spelling' || (!botState.isBoss && String((document.getElementById('botPackSelect') || {}).value || '').indexOf('spell') !== -1)))
    : (window.lastRoomData && String(window.lastRoomData.mode || '').indexOf('spelling') !== -1);

  const rec = new SpeechRec();
  activeSpeechRec = rec;
  rec.lang = 'en-US';
  rec.continuous = !!isSpellingRound;
  rec.interimResults = !!isSpellingRound;
  rec.maxAlternatives = 1;

  if (btn) {
    btn.textContent = '🔴';
    btn.style.borderColor = '#ef4444';
  }
  inp.placeholder = isSpellingRound ? '🎙️ Spell the word letter by letter...' : '🎙️ Listening... speak your answer now!';

  let spellSubmitTimer = null;

  rec.onresult = function(event) {
    let fullTranscript = '';
    for (let i = 0; i < event.results.length; i++) {
      fullTranscript += event.results[i][0].transcript + ' ';
    }
    let spoken = fullTranscript.replace(/[.!?]+$/g, '').trim();
    if (isSpellingRound) {
      const letterMap = {
        ay: 'a', bee: 'b', see: 'c', cee: 'c', dee: 'd', ee: 'e', ef: 'f', eff: 'f',
        gee: 'g', aitch: 'h', eye: 'i', jay: 'j', kay: 'k', el: 'l', em: 'm', en: 'n',
        oh: 'o', pee: 'p', cue: 'q', queue: 'q', ar: 'r', are: 'r', ess: 's', tee: 't',
        tea: 't', you: 'u', vee: 'v', doubleu: 'w', ex: 'x', why: 'y', zee: 'z', zed: 'z'
      };
      const rawTokens = spoken.toLowerCase().replace(/[.,!?]+/g, ' ').split(/[\s\-]+/).filter(Boolean);
      const parsedLetters = [];
      let usedWholeWord = false;

      for (let t = 0; t < rawTokens.length; t++) {
        const tok = rawTokens[t];
        if (tok === 'double' && rawTokens[t + 1] && (rawTokens[t + 1].length === 1 || letterMap[rawTokens[t + 1]])) {
          const ch = rawTokens[t + 1].length === 1 ? rawTokens[t + 1] : letterMap[rawTokens[t + 1]];
          parsedLetters.push(ch + ch);
          t++;
        } else if (/^[a-z]$/.test(tok)) {
          parsedLetters.push(tok);
        } else if (letterMap[tok]) {
          parsedLetters.push(letterMap[tok]);
        } else {
          usedWholeWord = true;
          break;
        }
      }

      if (usedWholeWord || parsedLetters.join('').length < 2) {
        if (spellSubmitTimer) clearTimeout(spellSubmitTimer);
        inp.value = '';
        inp.placeholder = '⚠️ Spell letter-by-letter (e.g. F - I - R - E), do not say the whole word!';
        return;
      }

      const assembled = parsedLetters.join('').toUpperCase();
      inp.value = assembled;
      if (spellSubmitTimer) clearTimeout(spellSubmitTimer);
      spellSubmitTimer = setTimeout(function() {
        try { rec.stop(); } catch (e) {}
        if (isBot && typeof submitBotUserGuess === 'function') submitBotUserGuess();
        else if (!isBot && typeof submitGuess === 'function') submitGuess();
      }, 2500);
    } else {
      inp.value = spoken;
      if (spoken) {
        if (isBot && typeof submitBotUserGuess === 'function') submitBotUserGuess();
        else if (!isBot && typeof submitGuess === 'function') submitGuess();
      }
    }
  };
  rec.onerror = function(event) {
    if (event.error === 'not-allowed') {
      alert('Microphone permission denied. Please allow mic access in your browser settings.');
    }
  };

  rec.onend = function() {
    activeSpeechRec = null;
    if (btn) {
      btn.textContent = '🎤';
      btn.style.borderColor = '';
    }
    inp.placeholder = 'Type or tap 🎤 to speak...';
  };

  try {
    rec.start();
  } catch (e) {
    activeSpeechRec = null;
  }
}
// --- 20s IDLE QB BOX & PILITUS BOSS SHOWDOWN ---
let idleSeconds = 0;
let arenaAvatarPos = { x: 190, y: 195 };
let arenaKeys = { up: false, down: false, left: false, right: false };
let arenaWalkPhase = 0;
let arenaLoopId = null;
let arenaAvatarImg = null;
let tableAnimState = {
  active: false,
  playerX: 95,
  bossX: 285,
  playerRecoil: 0,
  bossRecoil: 0,
  kickWinner: '', // 'player' or 'boss'
  kickProgress: 0,
  bannerText: 'FACE-TO-FACE SHOWDOWN!'
};

setInterval(function() {
  const homeEl = document.getElementById('homeView');
  const modalEl = document.getElementById('pilitusArenaModal');
  const boxBtn = document.getElementById('idleQbBoxBtn');
  if (!homeEl || homeEl.classList.contains('hidden') || (modalEl && !modalEl.classList.contains('hidden'))) {
    idleSeconds = 0;
    if (boxBtn) boxBtn.classList.add('hidden');
    return;
  }
  idleSeconds++;
  if (idleSeconds >= 20 && boxBtn) {
    boxBtn.classList.remove('hidden');
  }
}, 1000);

['pointerdown', 'keydown', 'scroll'].forEach(function(evt) {
  document.addEventListener(evt, function(e) {
    if (e.target && e.target.id === 'idleQbBoxBtn') return;
    idleSeconds = 0;
    const boxBtn = document.getElementById('idleQbBoxBtn');
    if (boxBtn) boxBtn.classList.add('hidden');
  }, { passive: true });
});

function setArenaDir(dir, isDown) {
  arenaKeys[dir] = isDown;
}

document.addEventListener('keydown', function(e) {
  const modal = document.getElementById('pilitusArenaModal');
  if (!modal || modal.classList.contains('hidden')) return;
  const k = e.key.toLowerCase();
  if (k === 'arrowleft' || k === 'a') arenaKeys.left = true;
  if (k === 'arrowright' || k === 'd') arenaKeys.right = true;
  if (k === 'arrowup' || k === 'w') arenaKeys.up = true;
  if (k === 'arrowdown' || k === 's') arenaKeys.down = true;
});

document.addEventListener('keyup', function(e) {
  const k = e.key.toLowerCase();
  if (k === 'arrowleft' || k === 'a') arenaKeys.left = false;
  if (k === 'arrowright' || k === 'd') arenaKeys.right = false;
  if (k === 'arrowup' || k === 'w') arenaKeys.up = false;
  if (k === 'arrowdown' || k === 's') arenaKeys.down = false;
});

function drawFullBodyHero(ctx, x, y, walkPhase, facingRight, recoilOffset, isBoss) {
  const bob = Math.abs(Math.cos(walkPhase)) * 2.5;
  const swing = Math.sin(walkPhase) * 5;
  const rx = x + (recoilOffset || 0);

  // Ground shadow
  ctx.fillStyle = 'rgba(0,0,0,0.55)';
  ctx.beginPath();
  ctx.ellipse(rx, y + 20, 14, 5, 0, 0, Math.PI * 2);
  ctx.fill();

  // Legs
  ctx.strokeStyle = isBoss ? '#991b1b' : '#38bdf8';
  ctx.lineWidth = 4.5;
  ctx.lineCap = 'round';
  ctx.beginPath(); ctx.moveTo(rx - 4, y + 5 - bob); ctx.lineTo(rx - 6, y + 19 + swing); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(rx + 4, y + 5 - bob); ctx.lineTo(rx + 6, y + 19 - swing); ctx.stroke();

  // Torso armor/tunic
  ctx.fillStyle = isBoss ? '#7f1d1d' : '#1d4ed8';
  ctx.beginPath();
  ctx.roundRect(rx - 10, y - 11 - bob, 20, 18, 5);
  ctx.fill();
  ctx.strokeStyle = isBoss ? '#ef4444' : '#60a5fa';
  ctx.lineWidth = 1.5;
  ctx.stroke();

  // Arms
  ctx.strokeStyle = isBoss ? '#f87171' : '#facc15';
  ctx.lineWidth = 3.5;
  const punchReach = (recoilOffset && ((isBoss && recoilOffset < 0) || (!isBoss && recoilOffset > 0))) ? 12 : 0;
  const dirSign = facingRight ? 1 : -1;
  ctx.beginPath();
  ctx.moveTo(rx + dirSign * 8, y - 6 - bob);
  ctx.lineTo(rx + dirSign * (15 + punchReach), y - 2 - swing);
  ctx.stroke();

  // Head
  ctx.save();
  ctx.beginPath();
  ctx.arc(rx, y - 21 - bob, 13, 0, Math.PI * 2);
  ctx.closePath();
  ctx.fillStyle = isBoss ? '#450a0a' : '#0f172a';
  ctx.fill();
  ctx.lineWidth = 2;
  ctx.strokeStyle = isBoss ? '#ef4444' : '#facc15';
  ctx.stroke();

  if (!isBoss && arenaAvatarImg) {
    ctx.clip();
    ctx.drawImage(arenaAvatarImg, rx - 13, y - 34 - bob, 26, 26);
  } else {
    ctx.font = '16px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(isBoss ? '👹' : '🧙', rx, y - 15 - bob);
  }
  ctx.restore();
}
function openPilitusArena() {
  const box = document.getElementById('idleMysteryBox');
  if (box) box.classList.add('hidden');
  const modal = document.getElementById('pilitusQuickChoiceModal');
  if (modal) {
    modal.classList.remove('hidden');
  } else {
    launchPilitusBossMatch('trivia');
  }
}

function launchPilitusBossMatch(doorStyle) {
  unlockSpeechEngine();
  const arenaModal = document.getElementById('pilitusArenaModal');
  if (arenaModal) arenaModal.classList.add('hidden');
  const quickModal = document.getElementById('pilitusQuickChoiceModal');
  if (quickModal) quickModal.classList.add('hidden');

  const isSpell = (doorStyle === 'spelling');
  let bossItems = [];

  if (typeof getAllAvailablePacks === 'function') {
    const allPacks = getAllAvailablePacks() || {};
    Object.keys(allPacks).forEach(function(k) {
      const p = allPacks[k];
      if (!p || !Array.isArray(p.items)) return;
      const pType = String(p.type || (k === 'spelling' ? 'spelling' : 'trivia')).toLowerCase();
      if (isSpell && pType === 'spelling') {
        bossItems = bossItems.concat(p.items);
      } else if (!isSpell && pType !== 'spelling') {
        bossItems = bossItems.concat(p.items);
      }
    });
  }

  if (!bossItems.length) {
    bossItems = isSpell ? [
      { q: 'Spell the word for a fear of confined spaces', a: 'claustrophobia' },
      { q: 'Spell the word for an extraordinary phenomenon', a: 'phenomenon' },
      { q: 'Spell the word for a government by the people', a: 'democracy' },
      { q: 'Spell the word for occurring once every year', a: 'annual' },
      { q: 'Spell the word for a person who writes plays', a: 'playwright' },
      { q: 'Spell the word for genuine or real', a: 'authentic' }
    ] : [
      { q: 'What is the capital city of Nigeria?', a: 'Abuja' },
      { q: 'Which planet is known as the Red Planet?', a: 'Mars' },
      { q: 'In what year did Nigeria gain independence?', a: '1960' },
      { q: 'What is the largest ocean on Earth?', a: 'Pacific Ocean' },
      { q: 'Who painted the Mona Lisa?', a: 'Leonardo da Vinci' },
      { q: 'How many continents are there on Earth?', a: '7' }
    ];
  }

  bossItems = bossItems.slice().sort(function() { return Math.random() - 0.5; }).slice(0, 6);

  botState = {
    style: isSpell ? 'spelling' : 'trivia',
    diff: 'grandmaster',
    items: bossItems,
    used: {},
    round: 1,
    totalRounds: bossItems.length,
    userScore: 0,
    botScore: 0,
    currentQ: '',
    currentA: '',
    lastUserMissed: false,
    isBoss: true,
    bossHp: 100,
    history: [],
    streak: 0,
    bestStreak: 0,
    times: [],
    roundStartMs: Date.now()
  };

  document.getElementById('homeView').classList.add('hidden');
  document.getElementById('botView').classList.remove('hidden');
  document.getElementById('botDiffBadge').textContent = '👹 BOSS PILITUS · ' + (isSpell ? 'SPELLING' : 'TRIVIA');

  const bossHud = document.getElementById('pilitusBossHud');
  const hpFill = document.getElementById('pilitusHpFill');
  const hpTxt = document.getElementById('pilitusHpText');
  if (bossHud) bossHud.classList.remove('hidden');
  if (hpFill) hpFill.style.width = '100%';
  if (hpTxt) hpTxt.textContent = '100% HP';

  updateBotScores();
  runBotTurn();
}
function joinRoomFromHome() {
  const hostInp = document.getElementById('hostNameInput');
  const joinInp = document.getElementById('joinNameInput');
  if (hostInp && joinInp && !joinInp.value.trim()) {
    joinInp.value = hostInp.value.trim();
  }
  if (typeof joinRoom === 'function') joinRoom();
}
// --- REVIEW MISSES & ZERO-PRESSURE PRACTICE MODE ---
function openReviewMisses() {
  const misses = window._lastMissedQuestions || [];
  if (!misses.length) {
    alert('No missed questions to review—you got them all right!');
    return;
  }
  hideAllBotBoxes();
  const sub = document.getElementById('reviewMissesSub');
  if (sub) sub.textContent = misses.length + ' question' + (misses.length === 1 ? '' : 's') + ' to learn. Get them right next time and the rematch is yours.';
   const grid = document.getElementById('reviewMissesGrid');
  if (grid) {
    grid.innerHTML = misses.map(function(m, idx) {
      return '<div class="miss-card">' +
        '<div>' +
          '<div class="miss-card-top">' +
            '<span class="miss-round-tag">ROUND ' + m.r + (m.isBoss ? ' · BOSS' : '') + '</span>' +
            '<span class="miss-badge">MISSED</span>' +
          '</div>' +
          '<div class="miss-q-text">' + escapeHtml(m.q) + '</div>' +
        '</div>' +
        '<div>' +
          '<div class="miss-ans-row miss-you-box"><span>YOU</span><span>' + escapeHtml(m.userGuess) + '</span></div>' +
          '<div class="miss-ans-row miss-right-box"><span>ANSWER</span><span>' + escapeHtml(m.a) + '</span></div>' +
          '<button class="miss-add-btn" type="button" onclick="addMissToPracticePack(' + idx + ', this)">+ Add to my practice list</button>' +
        '</div>' +
      '</div>';
    }).join('');
  }
  const btn = document.getElementById('btnPracticeMisses');
  if (btn) btn.textContent = 'Practice these ' + misses.length + ' →';
  document.getElementById('botReviewMissesBox').classList.remove('hidden');
}

function addMissToPracticePack(idx, btnEl) {
  const misses = window._lastMissedQuestions || [];
  const item = misses[idx];
  if (!item || typeof getPackStore !== 'function') return;
  const store = getPackStore();
  if (!store.packs['my_practice']) {
    store.packs['my_practice'] = { title: '📖 My Practice List', type: 'trivia', items: [] };
  }
  const exists = store.packs['my_practice'].items.some(function(x) { return x.q === item.q; });
  if (!exists) {
    store.packs['my_practice'].items.push({ q: item.q, a: item.a });
    savePackStore(store);
    if (typeof refreshModePackFilters === 'function') refreshModePackFilters();
  }
  if (btnEl) {
    btnEl.textContent = '✅ Added to My Practice List';
    btnEl.style.color = 'var(--green)';
  }
}

function startPracticeMissesMatch() {
  const misses = (window._lastMissedQuestions || []).map(function(m) { return { q: m.q, a: m.a }; });
  if (!misses.length) return;
  botState = {
    items: misses,
    used: {},
    diff: 'practice',
    style: (botState && botState.style) || 'trivia',
    round: 1,
    totalRounds: misses.length,
    userScore: 0,
    botScore: 0,
    currentQ: '',
    currentA: '',
    lastUserMissed: false,
    isPractice: true,
    history: [],
    streak: 0,
    bestStreak: 0,
    times: [],
    roundStartMs: Date.now()
  };
  document.getElementById('botDiffBadge').textContent = '📖 PRACTICE MODE (NO TIMER)';
  updateBotScores();
  runBotTurn();
}
// --- LIVE 1-SECOND COUNTDOWN, EVENT RULES, BOT-UMPIRE EVENTS & WEEKLY LEADERBOARD ---
function switchTourneyTab(tab) {
  ['events', 'support'].forEach(function(k) {
    const panel = document.getElementById('tourneyPanel' + k.charAt(0).toUpperCase() + k.slice(1));
    const btn = document.getElementById('tTab' + k.charAt(0).toUpperCase() + k.slice(1));
    if (panel) panel.classList.toggle('hidden', k !== tab);
    if (btn) btn.classList.toggle('active', k === tab);
  });
}

function openTourneyRules(kind) {
  const titleEl = document.getElementById('tRulesTitle');
  const bodyEl = document.getElementById('tRulesBody');
  const modal = document.getElementById('tourneyRulesModal');
  if (!modal || !titleEl || !bodyEl) return;

  if (kind === 'daily') {
    titleEl.textContent = '📜 Sage Bot Umpire 24/7 Event Rules';
    bodyEl.innerHTML =
      '<p><b>1. 100% Free &amp; Open 24/7:</b> No Pass Code and no closing timer. Jump into any Sage Bot Umpire event anytime day or night.</p>' +
      '<p><b>2. Sage Bot Is the Umpire:</b> Sage Bot asks all 6 rapid-fire questions automatically (<b>+5 pts</b> per right answer). You can also tap <b>👀 Watch</b> to spectate live matches.</p>' +
      '<p><b>3. Weekly Leaderboard Points:</b> Every point you score is automatically added to the <b>Weekly Leaderboard</b> for all players!</p>';
  } else {
    titleEl.textContent = '📜 Daily Showdown Rules';
    bodyEl.innerHTML =
      '<p><b>1. Open 24/7 Format:</b> Live Umpire format — <b>10 rounds · 30 seconds</b> per question whenever the host opens the arena.</p>' +
      '<p><b>2. Free Entry (20 Competitor Pass Codes):</b> Claim 1 of the 20 free competitor spots using your Player Name &amp; 4-digit PIN to get your personal Pass Code (<b>SAGE-XXXX</b>).</p>' +
      '<p><b>3. Unlimited Live Spectators:</b> Anyone without a pass code can join using the 4-letter Room Code to watch live and cheer.</p>' +
      '<p><b>4. Reward:</b> The top scorer claims the <b>Weekly Crown</b> (and sponsored cash prizes once tournament sponsors come on board!).</p>';
  }
  modal.classList.remove('hidden');
}
let liveWatchTimer = null;
let selectedWatchMatchId = '';
let selectedWatchEvent = '';

function startBotUmpireTourney(eventName, packKey) {
  unlockSpeechEngine();
  const isSpell = (packKey === 'spelling');
  const items = getBotPackItems('pro:' + packKey);
  if (!items.length) { alert('Event pack loading — try again in a second!'); return; }

  window._lastTourneyLaunch = { eventName: eventName, packKey: packKey, deadlineIso: deadlineIso || '' };

  botState = {
    items: items,
    used: {},
    diff: 'pro',
    style: isSpell ? 'spelling' : 'trivia',
    round: 1,
    totalRounds: 6,
    userScore: 0,
    botScore: 0,
    currentQ: '',
    currentA: '',
    lastUserMissed: false,
    isBoss: true,
    isTourney: true,
    tourneyName: eventName,
    tourneyPackKey: packKey,
    tourneyDeadline: deadlineIso || '',
    liveMatchId: 'tm_' + Math.random().toString(36).slice(2, 10),
    history: [],
    streak: 0,
    bestStreak: 0,
    times: [],
    roundStartMs: Date.now()
  };
  const pName = ((document.getElementById('soloNameInput') || {}).value || localStorage.getItem('ds_player_name') || 'Sage Player').trim() || 'Sage Player';
  apiPost('/api/tourney/start_session', { name: pName }).then(function(sRes) {
    if (sRes && sRes.ok && sRes.match_id && botState && botState.isTourney) {
      botState.liveMatchId = sRes.match_id;
    }
  }).catch(function() {});

  const hub = document.getElementById('creatorHubCard');
  if (hub) hub.classList.add('hidden');
  document.getElementById('homeView').classList.add('hidden');
  document.getElementById('botView').classList.remove('hidden');
  document.getElementById('botDiffBadge').textContent = '🏆 ' + eventName.toUpperCase();
  updateBotScores();
  runBotTurn();
}

function rematchCurrentArena() {
  if (botState && botState.isTourney) {
    const t = window._lastTourneyLaunch || {
      eventName: botState.tourneyName || 'Daily Tournament',
      packKey: botState.tourneyPackKey || (botState.style === 'spelling' ? 'spelling' : 'naija'),
      deadlineIso: botState.tourneyDeadline || ''
    };
    startBotUmpireTourney(t.eventName, t.packKey, t.deadlineIso);
    return;
  }
  if (botState && botState.isBoss && !botState.isTourney) {
    launchPilitusBossMatch(botState.style || 'trivia');
    return;
  }
  startBotMatch();
}
async function openLiveSpectatorPicker(eventName) {
  selectedWatchEvent = eventName;
  selectedWatchMatchId = '';
  document.getElementById('liveWatchTitle').textContent = '👀 Watch: ' + eventName;
  await pollLiveTournamentFeed();
  document.getElementById('liveWatchModal').classList.remove('hidden');
  if (liveWatchTimer) clearInterval(liveWatchTimer);
  liveWatchTimer = setInterval(pollLiveTournamentFeed, 1800);
}

function closeLiveWatchModal() {
  if (liveWatchTimer) clearInterval(liveWatchTimer);
  liveWatchTimer = null;
  document.getElementById('liveWatchModal').classList.add('hidden');
}

async function pollLiveTournamentFeed() {
  try {
    const res = await fetch('/api/tourney/live').then(function(r) { return r.json(); });
    const allMatches = (res.ok && Array.isArray(res.matches)) ? res.matches : [];
    const matches = allMatches.filter(function(m) { return !selectedWatchEvent || m.event === selectedWatchEvent; });

    const chipsWrap = document.getElementById('livePlayerChips');
    const emptyBox = document.getElementById('liveFeedEmpty');
    const activeBox = document.getElementById('liveFeedActive');

    if (!matches.length) {
      if (chipsWrap) chipsWrap.innerHTML = '';
      if (emptyBox) emptyBox.classList.remove('hidden');
      if (activeBox) activeBox.classList.add('hidden');
      return;
    }

    if (!selectedWatchMatchId || !matches.some(function(m) { return m.id === selectedWatchMatchId; })) {
      selectedWatchMatchId = matches[0].id;
    }
    if (chipsWrap) {
      chipsWrap.innerHTML = matches.map(function(m) {
        const isSel = (m.id === selectedWatchMatchId);
        return '<button type="button" class="pill" style="' + (isSel ? 'border-color:var(--gold);background:#1e293b;color:var(--gold);' : '') + '" onclick="selectedWatchMatchId=\'' + escapeHtml(m.id) + '\';pollLiveTournamentFeed();">👤 ' + escapeHtml(m.player) + ' (' + m.score + ' pts)</button>';
      }).join('');
    }

    const cur = matches.find(function(m) { return m.id === selectedWatchMatchId; }) || matches[0];
    if (emptyBox) emptyBox.classList.add('hidden');
    if (activeBox) activeBox.classList.remove('hidden');

    document.getElementById('liveFeedRound').textContent = 'ROUND ' + cur.round + ' OF ' + cur.total_rounds;
    document.getElementById('liveFeedAv').src = getAvatarSrc(cur.avatar, cur.score > cur.bot_score ? 'winning' : 'neutral');
    document.getElementById('liveFeedPlayerName').textContent = cur.player;
    document.getElementById('liveFeedPlayerPts').textContent = cur.score + ' pts';
    document.getElementById('liveFeedBotPts').textContent = cur.bot_score + ' pts';
    document.getElementById('liveFeedQuestion').textContent = cur.question || 'Preparing next round...';

    const stEl = document.getElementById('liveFeedStatusBanner');
    if (cur.last_outcome === 'hit') {
      stEl.style.background = 'rgba(34,197,94,0.16)';
      stEl.style.color = 'var(--green)';
      stEl.textContent = '✅ ' + cur.player + ' nailed the answer! (+5 pts)';
    } else if (cur.last_outcome === 'miss') {
      stEl.style.background = 'rgba(239,68,68,0.16)';
      stEl.style.color = '#f87171';
      stEl.textContent = '❌ ' + cur.player + ' missed that round! (Answer hidden)';
    } else {
      stEl.style.background = '#1e293b';
      stEl.style.color = 'var(--gold)';
      stEl.textContent = '⏳ ' + cur.player + ' is answering live...';
    }
  } catch (e) {}
}
function renderLeaderboardRows(listEl, leaders) {
  if (!listEl) return;
  if (!leaders || !leaders.length) {
    listEl.innerHTML = '<div style="font-size:12px;color:var(--muted);">No scores yet this week. Play any Sage Bot Umpire event to take #1!</div>';
    return;
  }
  listEl.innerHTML = leaders.map(function(row, idx) {
    const rankCls = idx === 0 ? 'tourney-rank tourney-rank-1' : 'tourney-rank';
    const timeTag = row.total_time ? ' <span style="font-size:11px;font-weight:600;color:var(--muted);">(' + Number(row.total_time).toFixed(1) + 's)</span>' : '';
    return '<div class="tourney-lb-row">' +
      '<span><span class="' + rankCls + '">' + (idx + 1) + '</span><b>' + escapeHtml(row.name) + '</b></span>' +
      '<span><b style="color:' + (idx === 0 ? 'var(--gold)' : 'var(--accent)') + ';">' + row.pts + ' pts</b>' + timeTag + '</span>' +
    '</div>';
  }).join('');
}

async function refreshWeeklyLeaderboard() {
  const listEl = document.getElementById('weeklyLeaderboardList');
  if (!listEl) return;

  // Show cached leaderboard immediately so there is zero blank flash on reload
  let cached = [];
  try { cached = JSON.parse(localStorage.getItem('ds_weekly_lb_cache') || '[]'); } catch (e) {}
  if (cached.length) renderLeaderboardRows(listEl, cached);

  try {
    const res = await fetch('/api/tourney/leaderboard').then(function(r) { return r.json(); });
    if (res.ok && Array.isArray(res.leaders) && res.leaders.length > 0) {
      localStorage.setItem('ds_weekly_lb_cache', JSON.stringify(res.leaders));
      renderLeaderboardRows(listEl, res.leaders);
    }
  } catch (e) {}
}
refreshWeeklyLeaderboard();

// --- 20-PASS TOURNAMENT & LIVE SPECTATOR CONTROLLER ---
function switchTourneyModalStep(step) {
  ['tStepClaim', 'tStepIssued', 'tStepFind'].forEach(function(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add('hidden');
  });
  const target = step === 'issued' ? 'tStepIssued' : (step === 'find' ? 'tStepFind' : 'tStepClaim');
  const showEl = document.getElementById(target);
  if (showEl) showEl.classList.remove('hidden');
  const errEl = document.getElementById('tLookupErrorMsg');
  const pinInp = document.getElementById('tLookupPin');
  if (errEl) errEl.classList.add('hidden');
  if (pinInp) pinInp.style.borderColor = '';
}

function enterFreeTournament(name, timeStr, isFeatured) {
  if (isFeatured) {
    const regModal = document.getElementById('tourneyRegModal');
    if (regModal) {
      switchTourneyModalStep('claim');
      const savedName = localStorage.getItem('ds_player_name') || '';
      const nInp = document.getElementById('tRegName');
      if (nInp && savedName && !nInp.value) nInp.value = savedName;
      refreshTourneySeatCount();
      regModal.classList.remove('hidden');
      return;
    }
  }
  alert('🎉 Free Spot Reserved for ' + name + ' (' + timeStr + ')!');
}

async function submitTourneyRegistration() {
  const name = ((document.getElementById('tRegName') || {}).value || '').trim();
  const pin = ((document.getElementById('tRegPin') || {}).value || '').trim();
  const res = await apiPost('/api/tourney/register', { name: name, pin: pin });
  if (!res.ok) { alert(res.error || 'Registration failed.'); return; }
  localStorage.setItem('ds_player_name', res.entry.name);
  localStorage.setItem('ds_my_tourney_pass', res.entry.pass_code);
  const firstName = res.entry.name.split(/\s+/)[0] || res.entry.name;
  document.getElementById('tIssuedGreeting').textContent = "You're in, " + firstName;
  document.getElementById('tIssuedPassCode').textContent = res.entry.pass_code;
  switchTourneyModalStep('issued');
  refreshTourneySeatCount();
}

async function lookupTourneyPass() {
  const name = ((document.getElementById('tLookupName') || {}).value || '').trim();
  const pinInp = document.getElementById('tLookupPin');
  const errEl = document.getElementById('tLookupErrorMsg');
  const pin = (pinInp ? pinInp.value : '').trim();

  const res = await apiPost('/api/tourney/lookup', { name: name, pin: pin });
  if (!res.ok) {
    if (pinInp) pinInp.style.borderColor = '#ef4444';
    if (errEl) {
      errEl.textContent = res.error || "That name and PIN don't match.";
      errEl.classList.remove('hidden');
    }
    return;
  }
  localStorage.setItem('ds_player_name', res.entry.name);
  localStorage.setItem('ds_my_tourney_pass', res.entry.pass_code);
  const firstName = res.entry.name.split(/\s+/)[0] || res.entry.name;
  document.getElementById('tIssuedGreeting').textContent = "You're in, " + firstName;
  document.getElementById('tIssuedPassCode').textContent = res.entry.pass_code;
  switchTourneyModalStep('issued');
}

async function unlockHostRoster() {
  const pin = ((document.getElementById('tHostPinInput') || {}).value || '').trim();
  const res = await apiPost('/api/tourney/host_roster', { pin: pin });
  if (!res.ok) { alert(res.error || 'Wrong Host PIN'); return; }
  document.getElementById('tHostRosterPanel').classList.remove('hidden');
  const listEl = document.getElementById('tHostRosterList');
  if (!res.roster.length) {
    listEl.innerHTML = '<div style="color:var(--muted);">No players registered yet (0/20).</div>';
  } else {
    listEl.innerHTML = res.roster.map(function(r, idx) {
      return '<div style="display:flex;justify-content:space-between;padding:6px 8px;background:#070b14;border-radius:8px;margin-bottom:4px;">' +
        '<span><b>#' + (idx + 1) + ' ' + escapeHtml(r.name) + '</b> · PIN: <span style="color:var(--accent);">' + escapeHtml(r.pin) + '</span></span>' +
        '<span style="color:var(--gold);font-weight:900;">' + escapeHtml(r.pass_code) + '</span>' +
      '</div>';
    }).join('');
  }
}
async function launchSpecialEventRoom() {
  const res = await apiPost('/api/create', {
    name: 'Umpire Host',
    avatar: getSelectedAvatar(),
    mode: 'umpire',
    rounds: 10,
    timer: 30,
    is_special_event: true
  });
  if (res.ok) {
    document.getElementById('tourneyRegModal').classList.add('hidden');
    toggleCreatorBar();
    enterRoom(res.room, res.player_id, res.player_secret);
  }
}
async function refreshTourneySeatCount() {
  try {
    const res = await fetch('/api/tourney/status').then(function(r) { return r.json(); });
    if (res.ok) {
      const count = Number(res.count || 0);
      const zeroEl = document.getElementById('featTourneyZeroMsg');
      const wrapEl = document.getElementById('featTourneyCounterWrap');
      const cEl = document.getElementById('featTourneyCount');
      const bEl = document.getElementById('featTourneyBar');
      const mCount = document.getElementById('tModalSeatCount');

      if (count <= 0) {
        if (zeroEl) zeroEl.classList.remove('hidden');
        if (wrapEl) wrapEl.classList.add('hidden');
        if (mCount) mCount.textContent = 'Be the first!';
      } else {
        if (zeroEl) zeroEl.classList.add('hidden');
        if (wrapEl) wrapEl.classList.remove('hidden');
        if (cEl) cEl.textContent = String(count);
        if (mCount) mCount.textContent = count + ' / 20';
      }
      if (bEl) bEl.style.width = Math.min(100, Math.round((count / 20) * 100)) + '%';
    }
  } catch (e) {}
}
refreshTourneySeatCount();

function sendRoomReaction(emoji) {
  if (!currentCode) return;
  spawnFloatingEmoji(emoji);
  apiPost('/api/react', { code: currentCode, emoji: emoji });
}

function spawnFloatingEmoji(emoji) {
  const el = document.createElement('div');
  el.textContent = emoji;
  el.style.cssText = 'position:fixed;bottom:85px;right:' + (24 + Math.floor(Math.random() * 70)) + 'px;font-size:30px;z-index:9999;pointer-events:none;transition:transform 1.6s ease-out,opacity 1.6s ease-out;';
  document.body.appendChild(el);
  requestAnimationFrame(function() {
    el.style.transform = 'translateY(-190px) scale(1.25)';
    el.style.opacity = '0';
  });
  setTimeout(function() { if (el.parentNode) el.parentNode.removeChild(el); }, 1650);
}

async function sendSpectatorChat() {
  const inp = document.getElementById('specChatInput');
  const txt = (inp ? inp.value : '').trim();
  if (!txt || !currentCode) return;
  const res = await apiPost('/api/chat', { code: currentCode, player_id: myPlayerId, text: txt });
  if (!res.ok) {
    alert(res.error || 'Chat is paused while the clock is ticking! Tap an emoji reaction instead.');
    return;
  }
  inp.value = '';
  if (res.room) renderRoom(res.room);
}
// --- AUTO-OPEN TOURNAMENTS MODAL WHEN VISITING ?tournaments=1 ---
function openDirectTournamentFromUrl() {
  const params = new URLSearchParams(window.location.search || '');
  const hash = (window.location.hash || '').toLowerCase();
  if (params.get('tournaments') === '1' || params.get('tab') === 'tournaments' || hash === '#tournaments') {
    const intro = document.getElementById('introOverlay');
    if (intro) intro.style.display = 'none';
    if (typeof window.closeIntroNow === 'function') {
      try { window.closeIntroNow(); } catch (e) {}
    }
    const hub = document.getElementById('creatorHubCard');
    if (hub) hub.classList.remove('hidden');
  }
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', openDirectTournamentFromUrl);
} else {
  openDirectTournamentFromUrl();
}
setTimeout(openDirectTournamentFromUrl, 250);
// --- 3-STEP FIRST-VISIT ONBOARDING WIZARD ---
function maybeOpenFirstVisitOnboarding() {
  const params = new URLSearchParams(window.location.search || '');
  if (params.get('tournaments') === '1' || params.get('room')) return;
  if (!localStorage.getItem('ds_onboarded_v1')) {
    openOnboardingWizard(false);
  }
}

function openOnboardingWizard(isManualReopen) {
  const ov = document.getElementById('onboardingOverlay');
  if (!ov) return;
  backToOnboardingStep2();
  ov.classList.remove('hidden');
}

function finishOnboarding() {
  localStorage.setItem('ds_onboarded_v1', '1');
  const ov = document.getElementById('onboardingOverlay');
  if (ov) ov.classList.add('hidden');
}

function backToOnboardingStep2() {
  ['obStep3Bot', 'obStep3Friends', 'obStep3Tourney', 'obStep3Packs'].forEach(function(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add('hidden');
  });
  const s2 = document.getElementById('obStep2');
  if (s2) s2.classList.remove('hidden');
}

function goOnboardingStep3(branch) {
  const s2 = document.getElementById('obStep2');
  if (s2) s2.classList.add('hidden');
  const map = { bot: 'obStep3Bot', friends: 'obStep3Friends', tourney: 'obStep3Tourney', packs: 'obStep3Packs' };
  const target = document.getElementById(map[branch]);
  if (target) target.classList.remove('hidden');
  if (branch === 'bot') setObBotDiff('rookie');
}

function setObBotDiff(diff) {
  const sel = document.getElementById('botDiffSelect');
  if (sel) sel.value = diff;
  ['rookie', 'pro', 'grandmaster'].forEach(function(d) {
    const btn = document.getElementById('obDiff' + d.charAt(0).toUpperCase() + d.slice(1));
    if (btn) btn.classList.toggle('active', d === diff);
  });
  const hints = {
    rookie: 'Rookie is gentle. A good pick for your first game.',
    pro: 'Pro is balanced and fast-paced.',
    grandmaster: 'Grandmaster is sharp and ruthless—bring your A-game.'
  };
  const hEl = document.getElementById('obDiffHint');
  if (hEl) hEl.textContent = hints[diff] || '';
}

function setObBotCat(cat) {
  if (typeof window.setSoloCategory === 'function') window.setSoloCategory(cat);
  const tBtn = document.getElementById('obCatTrivia');
  const sBtn = document.getElementById('obCatSpell');
  if (tBtn) tBtn.classList.toggle('active', cat === 'trivia');
  if (sBtn) sBtn.classList.toggle('active', cat === 'spelling');
}

function launchFromOnboardingBot() {
  finishOnboarding();
  if (typeof startBotMatch === 'function') startBotMatch();
}

function setObMpTab(tab) {
  const cBtn = document.getElementById('obMpTabCreate');
  const jBtn = document.getElementById('obMpTabJoin');
  const pane = document.getElementById('obMpCreatePane');
  if (cBtn) cBtn.classList.toggle('active', tab === 'create');
  if (jBtn) jBtn.classList.toggle('active', tab === 'join');
  if (pane) pane.classList.toggle('hidden', tab !== 'create');
  if (tab === 'join') {
    const jInp = document.getElementById('obJoinCodeInp');
    if (jInp) jInp.focus();
  }
}

function setObMpFmt(fmt) {
  if (typeof window.setMpFormat === 'function') window.setMpFormat(fmt);
  const sBox = document.getElementById('obFmtStandard');
  const uBox = document.getElementById('obFmtUmpire');
  if (sBox) sBox.classList.toggle('active', fmt === 'standard');
  if (uBox) uBox.classList.toggle('active', fmt === 'umpire');
}

function setObMpCat(cat) {
  if (typeof window.setMpCategory === 'function') window.setMpCategory(cat);
  const tBtn = document.getElementById('obMpCatTrivia');
  const sBtn = document.getElementById('obMpCatSpell');
  if (tBtn) tBtn.classList.toggle('active', cat === 'trivia');
  if (sBtn) sBtn.classList.toggle('active', cat === 'spelling');
}
// --- DARK / LIGHT MODE THEME SWITCHER ---
function applySavedTheme() {
  const mode = localStorage.getItem('ds_theme_mode') || 'dark';
  const isLight = (mode === 'light');
  document.body.classList.toggle('light-theme', isLight);
  const btn = document.getElementById('themeToggleBtn');
  if (btn) {
    btn.textContent = isLight ? '🌙' : '☀️';
    btn.title = isLight ? 'Switch to Dark Mode' : 'Switch to Light Mode';
  }
}

function toggleSiteTheme() {
  const isCurrentlyLight = document.body.classList.contains('light-theme');
  localStorage.setItem('ds_theme_mode', isCurrentlyLight ? 'dark' : 'light');
  applySavedTheme();
}

applySavedTheme();
// --- PWA ONE-TAP INSTALL (ANDROID, IPHONE, WINDOWS & MAC) ---
let deferredInstallPrompt = null;

if ('serviceWorker' in navigator) {
  window.addEventListener('load', function() {
    navigator.serviceWorker.register('/sw.js').catch(function() {});
  });
}

window.addEventListener('beforeinstallprompt', function(e) {
  e.preventDefault();
  deferredInstallPrompt = e;
  const btn = document.getElementById('pwaInstallBtn');
  if (btn) btn.classList.remove('hidden');
});

window.addEventListener('appinstalled', function() {
  deferredInstallPrompt = null;
  const btn = document.getElementById('pwaInstallBtn');
  if (btn) btn.classList.add('hidden');
});

function triggerPwaInstall() {
  if (deferredInstallPrompt) {
    deferredInstallPrompt.prompt();
    deferredInstallPrompt.userChoice.then(function() {
      deferredInstallPrompt = null;
    });
    return;
  }
  const isIos = /iphone|ipad|ipod/i.test(navigator.userAgent || '');
  if (isIos) {
    alert('📲 Install Double Sage on iPhone / iPad:\n\n1. Tap the Share button (box with upward arrow) at the bottom of Safari.\n2. Scroll down and tap "Add to Home Screen".\n3. Tap "Add" — Double Sage will appear right on your home screen!');
  } else {
    alert('📲 Install Double Sage on your screen:\n\n• Chrome / Edge (Phone or Laptop): Tap the browser menu (⋮ or ⋯) in the top corner and select "Install Double Sage" or "Add to Home Screen".');
  }
}

if (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) {
  const btn = document.getElementById('pwaInstallBtn');
  if (btn) btn.classList.add('hidden');
}
