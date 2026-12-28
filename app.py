import os
import re
import time
import uuid
import copy
import secrets
import random
import string
import json
import urllib.request
import urllib.parse
from flask import Flask, request, Response, jsonify, send_from_directory, render_template_string

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024  # 8 MB max study file upload

ALLOWED_ASSET_EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.mp3', '.wav', '.ogg', '.m4a', '.js', '.css', '.ico'}

def safe_int(val, default=0, lo=None, hi=None):
    try:
        n = int(val)
    except (TypeError, ValueError):
        n = default
    if lo is not None:
        n = max(lo, n)
    if hi is not None:
        n = min(hi, n)
    return n

def safe_float(val, default=0.0, lo=None, hi=None):
    try:
        n = float(val)
        if n != n or n in (float('inf'), float('-inf')):
            n = default
    except (TypeError, ValueError):
        n = default
    if lo is not None:
        n = max(lo, n)
    if hi is not None:
        n = min(hi, n)
    return n

ROOMS = {}
TOURNAMENT_HOST_PIN = '2026'
TOURNEY_STORE_FILE = '/tmp/tourney_data.json'

def load_tourney_store():
    try:
        if os.path.isfile(TOURNEY_STORE_FILE):
            with open(TOURNEY_STORE_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get('roster', []), data.get('leaderboard', {})
    except Exception:
        pass
    return [], {}

def save_tourney_store():
    try:
        with open(TOURNEY_STORE_FILE, 'w', encoding='utf-8') as f:
            json.dump({'roster': TOURNAMENT_ROSTER, 'leaderboard': WEEKLY_LEADERBOARD}, f)
    except Exception:
        pass

TOURNAMENT_ROSTER, WEEKLY_LEADERBOARD = load_tourney_store()
LIVE_TOURNEY_MATCHES = {}  # { match_id: { 'id', 'event', 'player', 'avatar', 'round', 'total_rounds', 'score', 'bot_score', 'question', 'last_outcome', 'updated_at' } }
ROOM_TTL = 7200
MAX_ROOMS = 250

def cleanup_rooms():
    now = time.time()
    expired = [k for k, v in ROOMS.items() if now - v.get('updated_at', now) > ROOM_TTL]
    for k in expired:
        ROOMS.pop(k, None)
    if len(ROOMS) > MAX_ROOMS:
        oldest = sorted(ROOMS.items(), key=lambda x: x.get('updated_at', 0))
        for k, _ in oldest[:len(ROOMS) - MAX_ROOMS]:
            ROOMS.pop(k, None)


def make_code():
    while True:
        code = ''.join(random.choices(string.ascii_uppercase, k=4))
        if code not in ROOMS:
            return code

def _words_to_digits(text):
    ones = {
        'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9,
        'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14, 'fifteen': 15, 'sixteen': 16,
        'seventeen': 17, 'eighteen': 18, 'nineteen': 19
    }
    tens = {'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50, 'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90}
    ordinals = {
        'first': '1st', 'second': '2nd', 'third': '3rd', 'fourth': '4th', 'fifth': '5th',
        'sixth': '6th', 'seventh': '7th', 'eighth': '8th', 'ninth': '9th', 'tenth': '10th'
    }
    tokens = [ordinals.get(t, t) for t in text.replace('-', ' ').split() if t]
    if len(tokens) in (2, 3) and ones.get(tokens[0], 0) >= 11 and ones.get(tokens[0], 0) <= 19 and tokens[1] in tens:
        unit = ones.get(tokens[2], 0) if len(tokens) == 3 else 0
        if len(tokens) == 2 or (len(tokens) == 3 and tokens[2] in ones and unit < 10):
            return str(ones[tokens[0]] * 100 + tens[tokens[1]] + unit)
    out, total, current, in_num = [], 0, 0, False
    for w in tokens:
        if w == 'and' and in_num:
            continue
        if w in ones:
            current += ones[w]; in_num = True
        elif w in tens:
            current += tens[w]; in_num = True
        elif w == 'hundred' and in_num:
            current = (current or 1) * 100
        elif w == 'thousand' and in_num:
            total += (current or 1) * 1000; current = 0
        else:
            if in_num:
                out.append(str(total + current))
                total, current, in_num = 0, 0, False
            out.append(w)
    if in_num:
        out.append(str(total + current))
    return ' '.join(out)

def normalize(s):
    cleaned = re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9\s-]', '', str(s or '').lower())).strip()
    return _words_to_digits(cleaned)


def build_hint(answer):
    raw = str(answer or '').strip()
    if not raw:
        return ''
    words = [w for w in raw.split() if w]
    word_count = len(words)
    letters = sum(1 for ch in raw if ch.isalpha())
    digits = sum(1 for ch in raw if ch.isdigit())

    parts = []
    if letters > 0:
        parts.append(f"{word_count} {'word' if word_count == 1 else 'words'}")
        parts.append(f"{letters} {'letter' if letters == 1 else 'letters'}")
    if digits > 0:
        parts.append(f"{digits} {'digit' if digits == 1 else 'digits'}")
    return ', '.join(parts) if parts else f"{word_count} {'word' if word_count == 1 else 'words'}"
def find_asset_file(filename):
    clean_name = os.path.basename(str(filename or '')).strip()
    if not clean_name or clean_name.startswith('.'):
        return None, None
    target_lower = clean_name.lower()
    stem, ext = os.path.splitext(target_lower)
    if ext and ext not in ALLOWED_ASSET_EXTS:
        return None, None

    for root_dir in ('.', 'static', 'media', 'images', 'assets', 'public'):
        if not os.path.isdir(root_dir):
            continue
        for f in os.listdir(root_dir):
            fl = f.lower()
            f_stem, f_ext = os.path.splitext(fl)
            if f_ext not in ALLOWED_ASSET_EXTS:
                continue
            if fl == target_lower or (not ext and f_stem == stem):
                return root_dir, f
    return None, None

def get_current_asker_id(room):
    players = room.get('players') or []
    if not players:
        return ''
    if room.get('mode') in ('umpire', 'spelling_umpire'):
        ump = next((p for p in players if p.get('is_umpire')), None)
        return ump['id'] if ump else room.get('host_id', '')
    setter = players[room.get('setter_idx', 0) % len(players)]
    return setter['id']
def authenticate_player(room, data, args=None):
    if not room:
        return None
    src = data or {}
    pid = str(src.get('player_id') or src.get('host_id') or (args.get('pid') if args else '') or '').strip()
    sec = str(src.get('player_secret') or (args.get('sec') if args else '') or '').strip()
    if not pid or not sec:
        return None
    player = next((p for p in room.get('players', []) if p.get('id') == pid), None)
    if not player or not secrets.compare_digest(str(player.get('secret') or ''), sec):
        return None
    return player

def sanitize_room(room, viewer_pid='', viewer_secret=''):
    safe = copy.deepcopy(room)
    authed_viewer = None
    for p in safe.get('players', []):
        if p.get('id') == viewer_pid and viewer_secret and secrets.compare_digest(str(p.get('secret') or ''), viewer_secret):
            authed_viewer = p
        p.pop('secret', None)
    safe.pop('used_passes', None)

    phase = safe.get('phase', 'lobby')
    asker_id = get_current_asker_id(safe)
    can_see_secret = (phase in ('review', 'gameover')) or (authed_viewer and authed_viewer.get('id') == asker_id)
    raw_ans = str(room.get('answer') or '').strip()
    safe['answer_len'] = len(raw_ans)
    if not can_see_secret:
        safe['answer'] = ''
        if safe.get('mode') in ('spelling_duel', 'spelling_umpire'):
            raw_q = str(room.get('question') or '')
            if '—' in raw_q:
                safe['question'] = raw_q.split('—', 1)[1].strip()
            elif ' - ' in raw_q:
                safe['question'] = raw_q.split(' - ', 1)[1].strip()
            else:
                safe['question'] = ''
    return safe
@app.route('/api/rematch', methods=['POST'])
def rematch_room():
    data = request.get_json(silent=True) or {}
    code = str(data.get('code') or '').strip().upper()
    room = ROOMS.get(code)
    actor = authenticate_player(room, data)
    if not room or not actor or actor['id'] != room['host_id']:
        return jsonify({'ok': False, 'error': 'Only the authenticated host can trigger a rematch'}), 403
    for p in room['players']:
        p['score'] = 0
        p['total_time'] = 0.0
    room['current_round'] = 1
    room['phase'] = 'asking'
    room['question'] = ''
    room['answer'] = ''
    room['hint'] = ''
    room['submissions'] = {}
    room['contest_pending'] = False
    room['setter_idx'] = 0
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': sanitize_room(room, actor['id'], actor['secret'])})
@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/<path:filename>')
def serve_files(filename):
    folder, actual = find_asset_file(filename)
    if folder and actual:
        return send_from_directory(folder, actual, max_age=3600)
    return jsonify({'error': 'Not found'}), 404

@app.route('/media/<path:filename>')
def serve_media(filename):
    folder, actual = find_asset_file(filename)
    if folder and actual:
        return send_from_directory(folder, actual)
    return jsonify({'error': 'Media not found'}), 404

@app.route('/health')
def health():
    cleanup_rooms()
    return jsonify({'status': 'ok', 'rooms': len(ROOMS)})

import io
import json
import re
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
def extract_docx_text(file_bytes):
    with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
        if 'word/document.xml' not in zf.namelist():
            return ''
        xml_data = zf.read('word/document.xml')
    root = ET.fromstring(xml_data)
    lines = []
    for elem in root.iter():
        if elem.tag.endswith('}p'):
            texts = [t.text for t in elem.iter() if t.tag.endswith('}t') and t.text]
            line = ''.join(texts).strip()
            if line and (not lines or lines[-1] != line):
                lines.append(line)
    return '\n'.join(lines)

def extract_pdf_text(file_bytes):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(file_bytes))
    lines = []
    for page in reader.pages:
        txt = page.extract_text() or ''
        for raw_line in txt.splitlines():
            line = raw_line.strip()
            if line and (not lines or lines[-1] != line):
                lines.append(line)
    return '\n'.join(lines)

def offline_fallback_qa(text, count=15):
    sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if 35 <= len(s.strip()) <= 220]
    items = []
    for s in sentences:
        words = re.findall(r'\b[A-Z][a-zA-Z0-9\-]{2,}\b', s[1:])
        if not words:
            words = [w for w in re.findall(r'\b[a-zA-Z]{6,}\b', s)]
        if words:
            ans = max(words, key=len)
            blanked = re.sub(r'\b' + re.escape(ans) + r'\b', '_____', s, count=1)
            items.append({'q': 'Complete this statement: ' + blanked, 'a': ans})
        if len(items) >= count:
            break
    return items
@app.route('/api/generate-from-doc', methods=['POST'])
def generate_from_doc():
    try:
        if 'doc' not in request.files:
            return jsonify({'ok': False, 'error': 'Please upload a .docx Word document.'}), 400
        f = request.files['doc']
        fname = (f.filename or 'Study Notes').strip()
        if not (fname.endswith('.docx') or fname.endswith('.pdf')):
            return jsonify({'ok': False, 'error': 'Please upload a valid .docx Word or .pdf document.'}), 400
        raw_bytes = f.read()
        if fname.endswith('.pdf'):
            doc_text = extract_pdf_text(raw_bytes)[:15000]
        else:
            doc_text = extract_docx_text(raw_bytes)[:15000]
        if len(doc_text.strip()) < 60:
            return jsonify({'ok': False, 'error': 'Document has too little readable text (add at least a few paragraphs).'}), 400

        api_key = (os.environ.get('GEMINI_API_KEY') or '').strip()
        items = []
        used_ai = False
        ai_note = ''

        if api_key:
            domain = "generativelanguage" + ".googleapis.com"
            chosen_model = ""
            try:
                list_req = urllib.request.Request(
                    "https://" + domain + "/v1beta/models",
                    headers={"x-goog-api-key": api_key}
                )
                with urllib.request.urlopen(list_req, timeout=8) as lresp:
                    mdata = json.loads(lresp.read().decode('utf-8'))
                    candidates = [
                        m.get('name', '').replace('models/', '')
                        for m in mdata.get('models', [])
                        if 'generateContent' in m.get('supportedGenerationMethods', [])
                    ]
                    text_models = [
                        c for c in candidates
                        if not any(bad in c.lower() for bad in ('tts', 'audio', 'image', 'vision', 'embed', 'aqa', 'robotics', 'computer'))
                    ]
                    flash_models = [c for c in text_models if 'flash' in c.lower() and 'lite' not in c.lower()]
                    chosen_model = (flash_models or text_models or [''])[0]
            except Exception as le:
                ai_note = "Model list: " + str(le)[:90]
            if chosen_model:
                prompt = (
                    "You are an expert quiz master for Double Sage, a competitive trivia game where players type exact answers "
                    "using letter-and-digit count hints.\n"
                    "Read the study material below and generate EXACTLY 15 diverse, high-quality exam questions mixing:\n"
                    "- Comprehension & cause-and-effect (Why, How, What happens when...)\n"
                    "- Definitions & key terms (What term describes..., Which concept refers to...)\n"
                    "- Specific facts, names, numbers, and dates (Who, Which, When, How many...)\n\n"
                    "STRICT RULES:\n"
                    "1. Generate ALL 15 distinct questions covering the entire document evenly from start to finish.\n"
                    "2. NEVER write 'Fill in the blank' or 'Complete this statement'—always ask a full, natural question.\n"
                    "3. Every answer MUST be 1 to 3 words maximum (balanced for names, numbers, or short key phrases directly from the text).\n"
                    "4. Return ONLY a valid JSON array of 15 objects with keys \"q\" and \"a\".\n\n"
                    "STUDY MATERIAL:\n" + doc_text[:10000]
                )
                payload = json.dumps({
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": 0.4,
                        "responseMimeType": "application/json",
                        "thinkingConfig": {"thinkingBudget": 0}
                    }
                }).encode('utf-8')
                gen_req = urllib.request.Request(
                    "https://" + domain + "/v1beta/models/" + chosen_model + ":generateContent",
                    data=payload,
                    headers={"Content-Type": "application/json", "x-goog-api-key": api_key}
                )
                try:
                    with urllib.request.urlopen(gen_req, timeout=26) as resp:
                        body = json.loads(resp.read().decode('utf-8'))
                        raw_out = body['candidates'][0]['content']['parts'][0]['text'].strip()
                        raw_out = re.sub(r'^```json\s*|\s*```$', '', raw_out, flags=re.IGNORECASE).strip()
                        parsed = json.loads(raw_out)
                        if isinstance(parsed, list):
                            for row in parsed:
                                q_txt = str(row.get('q') or '').strip()
                                a_txt = str(row.get('a') or '').strip()
                                if q_txt and a_txt and len(a_txt) <= 45:
                                    items.append({'q': q_txt, 'a': a_txt})
                        if items:
                            used_ai = True
                except Exception as ge:
                    ai_note = chosen_model + ": " + str(ge)[:95]
                    items = []

        if not items:
            items = offline_fallback_qa(doc_text, 15)

        if not items:
            return jsonify({'ok': False, 'error': 'Could not formulate questions from this document. Try richer study notes.'}), 400

        pack_title = re.sub(r'\.docx$', '', fname, flags=re.IGNORECASE)[:28] + (' (AI Study)' if used_ai else ' (Quick Study)')
        return jsonify({'ok': True, 'pack_name': pack_title, 'items': items[:20], 'ai_powered': used_ai, 'ai_note': ai_note})
    except Exception as outer_err:
        return jsonify({'ok': False, 'error': 'Doc processor error: ' + str(outer_err)[:120]}), 500
@app.route('/api/create', methods=['POST'])
def create_room():
    cleanup_rooms()
    data = request.get_json(silent=True) or {}
    name = str(data.get('name') or 'Host').strip()[:24] or 'Host'
    allowed_modes = ('standard', 'umpire', 'spelling_duel', 'spelling_umpire')
    mode = data.get('mode') if data.get('mode') in allowed_modes else 'standard'
    raw_rounds = safe_int(data.get('rounds'), 6, 2, 30)
    rounds = raw_rounds if raw_rounds % 2 == 0 else raw_rounds + 1
    timer = safe_int(data.get('timer'), 30, 10, 120)

    code = make_code()
    pid = 'p_' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    p_secret = secrets.token_urlsafe(24)
    ROOMS[code] = {
        'code': code,
        'host_id': pid,
        'mode': mode,
        'is_special_event': bool(data.get('is_special_event')),
        'total_rounds': rounds,
        'current_round': 1,
        'timer': timer,
        'phase': 'lobby',
        'players': [{
            'id': pid,
            'secret': p_secret,
            'name': name,
            'avatar': str(data.get('avatar') or 'white_man'),
            'score': 0,
            'total_time': 0.0,
            'is_umpire': (mode in ('umpire', 'spelling_umpire'))
        }],
        'setter_idx': 0,
        'question': '',
        'answer': '',
        'hint': '',
        'question_sent_at': 0,
        'submissions': {},
        'contest_pending': False,
        'last_awarded_to': None,
        'updated_at': time.time()
    }
    return jsonify({'ok': True, 'room': sanitize_room(ROOMS[code], pid, p_secret), 'player_id': pid, 'player_secret': p_secret})


@app.route('/api/join', methods=['POST'])
def join_room():
    cleanup_rooms()
    data = request.get_json(silent=True) or {}
    code = str(data.get('code') or '').strip().upper()
    name = str(data.get('name') or 'Player').strip()[:24] or 'Player'
    room = ROOMS.get(code)
    if not room:
        return jsonify({'ok': False, 'error': 'Room not found'}), 404

    old_pid = str(data.get('old_player_id') or '').strip()
    old_sec = str(data.get('old_player_secret') or data.get('player_secret') or '').strip()
    if old_pid and old_sec:
        existing = next((p for p in room['players'] if p['id'] == old_pid and secrets.compare_digest(str(p.get('secret') or ''), old_sec)), None)
        if existing:
            return jsonify({'ok': True, 'room': sanitize_room(room, old_pid, old_sec), 'player_id': old_pid, 'player_secret': old_sec})

    is_spectator = bool(data.get('spectator'))
    pass_code = str(data.get('pass_code') or '').strip().upper()

    if room.get('is_special_event') and not is_spectator:
        if not pass_code:
            return jsonify({'ok': False, 'error': 'Special Event requires a valid Pass Code (or join as Spectator).'}), 403
        reg = next((r for r in TOURNAMENT_ROSTER if r['pass_code'] == pass_code), None)
        if not reg:
            return jsonify({'ok': False, 'error': 'Invalid Pass Code. Check your registration or watch as Spectator.'}), 403
        if pass_code in room.setdefault('used_passes', []):
            return jsonify({'ok': False, 'error': 'This Pass Code has already entered the arena!'}), 403
        name = reg['name']
        room['used_passes'].append(pass_code)

    max_cap = 20 if room.get('is_special_event') else 10
    competing = [p for p in room['players'] if not p.get('is_umpire') and not p.get('is_spectator')]
    if not is_spectator and len(competing) >= max_cap:
        return jsonify({'ok': False, 'error': f'Room full (max {max_cap} players). Join as a Live Spectator instead!'}), 400

    pid = 'p_' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    p_secret = secrets.token_urlsafe(24)
    room['players'].append({
        'id': pid,
        'secret': p_secret,
        'name': name,
        'avatar': str(data.get('avatar') or 'white_woman'),
        'score': 0,
        'total_time': 0.0,
        'is_umpire': False,
        'is_spectator': is_spectator
    })
    if not is_spectator and not any(p['id'] == room['host_id'] for p in room['players']):
        room['host_id'] = pid
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': sanitize_room(room, pid, p_secret), 'player_id': pid, 'player_secret': p_secret})

@app.route('/api/leave', methods=['POST'])
def leave_room():
    data = request.get_json(silent=True) or {}
    code = str(data.get('code') or '').strip().upper()
    room = ROOMS.get(code)
    actor = authenticate_player(room, data)
    if not room or not actor:
        return jsonify({'ok': True})
    pid = actor['id']
    room['players'] = [p for p in room['players'] if p['id'] != pid]
    if not room['players']:
        ROOMS.pop(code, None)
    else:
        if room['host_id'] == pid:
            room['host_id'] = room['players'][0]['id']
        if room.get('setter_idx', 0) >= len(room['players']):
            room['setter_idx'] = 0
        room['updated_at'] = time.time()
    return jsonify({'ok': True})
@app.route('/api/tourney/status', methods=['GET'])
def tourney_status():
    return jsonify({'ok': True, 'count': len(TOURNAMENT_ROSTER), 'max': 20})

@app.route('/api/tourney/leaderboard', methods=['GET'])
def tourney_leaderboard():
    ranked = sorted(WEEKLY_LEADERBOARD.values(), key=lambda x: (-x['pts'], x.get('total_time', 999999.0), -x['wins'], x['name']))[:10]
    return jsonify({'ok': True, 'leaders': ranked})

TOURNEY_SESSIONS = {}  # { token: { 'name': str, 'created_at': float } }

@app.route('/api/tourney/start_session', methods=['POST'])
def tourney_start_session():
    data = request.get_json(silent=True) or {}
    name = str(data.get('name') or 'Sage Player').strip()[:24] or 'Sage Player'
    token = 'tm_' + secrets.token_urlsafe(18)
    TOURNEY_SESSIONS[token] = {'name': name, 'created_at': time.time()}
    if len(TOURNEY_SESSIONS) > 500:
        oldest = sorted(TOURNEY_SESSIONS.items(), key=lambda x: x[1]['created_at'])[:100]
        for k, _ in oldest:
            TOURNEY_SESSIONS.pop(k, None)
    return jsonify({'ok': True, 'match_id': token})

@app.route('/api/tourney/score', methods=['POST'])
def tourney_score():
    data = request.get_json(silent=True) or {}
    mid = str(data.get('match_id') or '').strip()
    session = TOURNEY_SESSIONS.pop(mid, None)
    if not session:
        return jsonify({'ok': False, 'error': 'Invalid or already redeemed match session.'}), 403
    if (time.time() - session.get('created_at', 0)) < 4.0:
        return jsonify({'ok': False, 'error': 'Match completed too quickly.'}), 400
    name = str(data.get('name') or session['name'] or 'Sage Player').strip()[:24] or 'Sage Player'
    pts = safe_int(data.get('pts'), 0, 0, 60)
    elapsed = safe_float(data.get('total_time'), 0.0, 0.0, 600.0)
    won = bool(data.get('won'))
    key = name.lower()
    entry = WEEKLY_LEADERBOARD.setdefault(key, {'name': name, 'pts': 0, 'total_time': 0.0, 'wins': 0})
    entry['name'] = name
    entry['pts'] += pts
    entry['total_time'] = round(entry.get('total_time', 0.0) + elapsed, 1)
    if won:
        entry['wins'] += 1
    save_tourney_store()
    ranked = sorted(WEEKLY_LEADERBOARD.values(), key=lambda x: (-x['pts'], x.get('total_time', 999999.0), -x['wins'], x['name']))[:10]
    return jsonify({'ok': True, 'leaders': ranked})

@app.route('/api/tourney/live', methods=['GET'])
def tourney_live_list():
    now = time.time()
    # Prune matches inactive for > 45 seconds
    stale = [k for k, v in LIVE_TOURNEY_MATCHES.items() if now - v.get('updated_at', 0) > 45]
    for k in stale:
        LIVE_TOURNEY_MATCHES.pop(k, None)
    return jsonify({'ok': True, 'matches': list(LIVE_TOURNEY_MATCHES.values())})

@app.route('/api/tourney/live_update', methods=['POST'])
def tourney_live_update():
    data = request.get_json(silent=True) or {}
    mid = str(data.get('match_id') or '').strip()
    if not mid:
        return jsonify({'ok': False}), 400
    if data.get('ended'):
        LIVE_TOURNEY_MATCHES.pop(mid, None)
        return jsonify({'ok': True})
    LIVE_TOURNEY_MATCHES[mid] = {
        'id': mid,
        'event': str(data.get('event') or 'Daily Tournament')[:32],
        'player': str(data.get('player') or 'Player')[:24],
        'avatar': str(data.get('avatar') or 'white_man'),
        'round': int(data.get('round') or 1),
        'total_rounds': int(data.get('total_rounds') or 6),
        'score': int(data.get('score') or 0),
        'bot_score': int(data.get('bot_score') or 0),
        'question': str(data.get('question') or '')[:160],
        'last_outcome': str(data.get('last_outcome') or 'answering'),  # 'answering' | 'hit' | 'miss'
        'updated_at': time.time()
    }
    return jsonify({'ok': True})
TOURNAMENT_LOOKUP_TRIES = {}

@app.route('/api/tourney/register', methods=['POST'])
def tourney_register():
    data = request.get_json(silent=True) or {}
    name = str(data.get('name') or '').strip()[:24]
    pin = re.sub(r'[^0-9]', '', str(data.get('pin') or '').strip())
    if not name or len(pin) != 4:
        return jsonify({'ok': False, 'error': 'Enter your Name and a 4-digit PIN (e.g. 1234).'}), 400

    existing = next((r for r in TOURNAMENT_ROSTER if r['name'].lower() == name.lower()), None)
    if existing:
        if existing['pin'] == pin:
            return jsonify({'ok': True, 'entry': {'name': existing['name'], 'pass_code': existing['pass_code']}, 'count': len(TOURNAMENT_ROSTER), 'already': True})
        return jsonify({'ok': False, 'error': 'That name is already registered. Tap "Already registered? Find my pass" with your 4-digit PIN.'}), 400

    if len(TOURNAMENT_ROSTER) >= 20:
        return jsonify({'ok': False, 'error': 'All 20 free competitor spots are full! You can still watch live as a Spectator.'}), 400

    code = 'SAGE-' + str(random.randint(1000, 9999))
    while any(r['pass_code'] == code for r in TOURNAMENT_ROSTER):
        code = 'SAGE-' + str(random.randint(1000, 9999))
    entry = {'name': name, 'pin': pin, 'pass_code': code}
    TOURNAMENT_ROSTER.append(entry)
    save_tourney_store()
    return jsonify({'ok': True, 'entry': {'name': name, 'pass_code': code}, 'count': len(TOURNAMENT_ROSTER)})

@app.route('/api/tourney/lookup', methods=['POST'])
def tourney_lookup():
    data = request.get_json(silent=True) or {}
    name = str(data.get('name') or '').strip()[:24]
    pin = re.sub(r'[^0-9]', '', str(data.get('pin') or '').strip())
    if not name or len(pin) != 4:
        return jsonify({'ok': False, 'error': 'Enter your exact Name and 4-digit PIN.'}), 400

    key = name.lower()
    tries = TOURNAMENT_LOOKUP_TRIES.get(key, 0)
    if tries >= 3:
        return jsonify({'ok': False, 'error': 'Too many wrong PIN attempts. Message the host to reissue your pass.'}), 429

    entry = next((r for r in TOURNAMENT_ROSTER if r['name'].lower() == key), None)
    if not entry or entry['pin'] != pin:
        tries += 1
        TOURNAMENT_LOOKUP_TRIES[key] = tries
        left = max(0, 3 - tries)
        msg = f"That name and PIN don't match. {left} {'try' if left == 1 else 'tries'} left." if left > 0 else "No tries left. Message the host to reissue your pass."
        return jsonify({'ok': False, 'error': msg}), 404

    TOURNAMENT_LOOKUP_TRIES.pop(key, None)
    return jsonify({'ok': True, 'entry': {'name': entry['name'], 'pass_code': entry['pass_code']}})

@app.route('/api/tourney/host_roster', methods=['POST'])
def tourney_host_roster():
    data = request.get_json(silent=True) or {}
    if str(data.get('pin') or '').strip() != TOURNAMENT_HOST_PIN:
        return jsonify({'ok': False, 'error': 'Incorrect Host PIN.'}), 403
    return jsonify({'ok': True, 'roster': TOURNAMENT_ROSTER})

@app.route('/api/react', methods=['POST'])
def room_react():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    emoji = str(data.get('emoji') or '🔥')[:4]
    if not room:
        return jsonify({'ok': False}), 404
    room.setdefault('reactions', []).append({'id': uuid.uuid4().hex[:8], 'emoji': emoji, 'ts': time.time()})
    room['reactions'] = room['reactions'][-25:]
    return jsonify({'ok': True})
@app.route('/api/chat', methods=['POST'])
def room_chat():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    actor = authenticate_player(room, data)
    msg = str(data.get('text') or '').strip()[:80]
    if not room or not actor or not msg:
        return jsonify({'ok': False, 'error': 'Unauthorized'}), 403
    if room.get('phase') == 'answering':
        return jsonify({'ok': False, 'error': 'Chat opens between rounds! Use emoji reactions while the clock is ticking.'}), 403
    room.setdefault('chat_messages', []).append({'sender': actor['name'], 'text': msg})
    room['chat_messages'] = room['chat_messages'][-30:]
    return jsonify({'ok': True, 'room': sanitize_room(room, actor['id'], actor['secret'])})

@app.route('/api/state/<code>')
def get_state(code):
    room = ROOMS.get(code.upper())
    if not room:
        return jsonify({'ok': False, 'error': 'Room expired or not found'}), 404
    pid = str(request.args.get('pid') or '').strip()
    sec = str(request.args.get('sec') or '').strip()
    return jsonify({'ok': True, 'room': sanitize_room(room, pid, sec)})

@app.route('/api/pronounce/<code>')
def get_pronounce(code):
    room = ROOMS.get(code.upper())
    if not room or room.get('phase') != 'answering':
        return jsonify({'ok': False}), 400
    actor = authenticate_player(room, None, request.args)
    if not actor:
        return jsonify({'ok': False, 'error': 'Unauthorized'}), 403
    ans = str(room.get('answer') or '').strip()
    q = str(room.get('question') or '').strip()
    sentence = ''
    if '—' in q:
        sentence = q.split('—', 1)[1].strip()
    elif ' - ' in q:
        sentence = q.split(' - ', 1)[1].strip()
    prompt = f"Spell the word: {ans}. {sentence}. Once again, spell: {ans}" if sentence else f"Spell the word: {ans}. Once again: {ans}"
    return jsonify({'ok': True, 'speech': prompt})

@app.route('/api/kick', methods=['POST'])
def kick():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    actor = authenticate_player(room, data)
    if not room or not actor or actor['id'] != room['host_id']:
        return jsonify({'ok': False, 'error': 'Only the host can kick players.'}), 403
    room['players'] = [p for p in room['players'] if p['id'] != data.get('target_id')]
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': sanitize_room(room, actor['id'], actor['secret'])})

@app.route('/api/start', methods=['POST'])
def start():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    actor = authenticate_player(room, data)
    if not room or not actor or actor['id'] != room['host_id']:
        return jsonify({'ok': False, 'error': 'Only the host can start the match.'}), 403
    room['phase'] = 'asking'
    room['current_round'] = 1
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': sanitize_room(room, actor['id'], actor['secret'])})

@app.route('/api/ask', methods=['POST'])
def ask():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    actor = authenticate_player(room, data)
    if not room or not actor:
        return jsonify({'ok': False, 'error': 'Unauthorized'}), 403
    if room.get('phase') != 'asking' or actor['id'] != get_current_asker_id(room):
        return jsonify({'ok': False, 'error': 'Not authorized to set this round question.'}), 403
    q = str(data.get('question') or '').strip()[:240]
    a = str(data.get('answer') or '').strip()[:120]
    if not q or not a:
        return jsonify({'ok': False, 'error': 'Question & answer required'}), 400
    room['question'] = q
    room['answer'] = a
    room['hint'] = build_hint(a)
    room['submissions'] = {}
    room['contest_pending'] = False
    room['last_awarded_to'] = None
    room['question_sent_at'] = time.time()
    room['phase'] = 'answering'
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': sanitize_room(room, actor['id'], actor['secret'])})

@app.route('/api/guess', methods=['POST'])
def guess():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    actor = authenticate_player(room, data)
    if not room or not actor or room['phase'] != 'answering':
        return jsonify({'ok': False, 'error': 'Unauthorized'}), 403
    pid = actor['id']
    ans = str(data.get('guess') or '').strip()[:120]
    elapsed = round(max(0.1, time.time() - room['question_sent_at']), 2)
    if actor.get('is_umpire') or actor.get('is_spectator') or pid == get_current_asker_id(room) or pid in room['submissions']:
        return jsonify({'ok': True, 'room': sanitize_room(room, pid, actor['secret'])})

    correct = (normalize(ans) == normalize(room['answer'])) and bool(ans)
    room['submissions'][pid] = {
        'name': actor['name'], 'guess': ans, 'correct': correct, 'time': elapsed
    }

    if room['mode'] in ('umpire', 'spelling_umpire'):
        if correct:
            actor['score'] += 5
            actor['total_time'] = round(actor['total_time'] + elapsed, 2)
        competing = [p for p in room['players'] if not p.get('is_umpire') and not p.get('is_spectator')]
        if len(room['submissions']) >= len(competing):
            room['phase'] = 'review'
    else:
        setter = room['players'][room['setter_idx'] % len(room['players'])]
        if correct:
            actor['score'] += 5
            actor['total_time'] = round(actor['total_time'] + elapsed, 2)
            room['last_awarded_to'] = pid
        else:
            setter['score'] += 5
            room['last_awarded_to'] = setter['id']
        room['phase'] = 'review'

    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': sanitize_room(room, pid, actor['secret'])})

@app.route('/api/timeout', methods=['POST'])
def timeout():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    actor = authenticate_player(room, data)
    if not room or not actor:
        return jsonify({'ok': False, 'error': 'Unauthorized'}), 403
    if room['phase'] != 'answering':
        return jsonify({'ok': True, 'room': sanitize_room(room, actor['id'], actor['secret'])})
    if (time.time() - room.get('question_sent_at', 0)) < (room.get('timer', 30) - 1):
        return jsonify({'ok': False, 'error': 'Timer has not expired yet'}), 400
    if room['mode'] in ('standard', 'spelling_duel'):
        setter = room['players'][room['setter_idx'] % len(room['players'])]
        setter['score'] += 5
        room['last_awarded_to'] = setter['id']
    room['phase'] = 'review'
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': sanitize_room(room, actor['id'], actor['secret'])})

@app.route('/api/contest', methods=['POST'])
def contest():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    actor = authenticate_player(room, data)
    if not room or not actor or room['mode'] not in ('standard', 'spelling_duel') or room.get('phase') != 'review':
        return jsonify({'ok': False, 'error': 'Unauthorized'}), 403
    if actor['id'] not in room.get('submissions', {}):
        return jsonify({'ok': False, 'error': 'Only the guesser can contest.'}), 403
    room['contest_pending'] = True
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': sanitize_room(room, actor['id'], actor['secret'])})

@app.route('/api/resolve_contest', methods=['POST'])
def resolve_contest():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    actor = authenticate_player(room, data)
    if not room or not actor or not room.get('contest_pending'):
        return jsonify({'ok': False, 'error': 'Unauthorized'}), 403
    setter = room['players'][room['setter_idx'] % len(room['players'])]
    if actor['id'] != setter['id']:
        return jsonify({'ok': False, 'error': 'Only the question setter can resolve this contest.'}), 403
    accept = bool(data.get('accept_guesser'))
    gid = next(iter(room['submissions'].keys()), None)
    guesser = next((p for p in room['players'] if p['id'] == gid), None)
    if accept and guesser and room['last_awarded_to'] == setter['id']:
        setter['score'] = max(0, setter['score'] - 5)
        guesser['score'] += 5
        room['last_awarded_to'] = guesser['id']
    elif (not accept) and guesser and room['last_awarded_to'] == guesser['id']:
        guesser['score'] = max(0, guesser['score'] - 5)
        setter['score'] += 5
        room['last_awarded_to'] = setter['id']
    room['contest_pending'] = False
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': sanitize_room(room, actor['id'], actor['secret'])})

@app.route('/api/next_round', methods=['POST'])
def next_round():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    actor = authenticate_player(room, data)
    if not room or not actor or actor['id'] != room['host_id']:
        return jsonify({'ok': False, 'error': 'Only the host can advance rounds.'}), 403
    if room['current_round'] >= room['total_rounds']:
        room['phase'] = 'gameover'
    else:
        room['current_round'] += 1
        if room['mode'] in ('standard', 'spelling_duel') and room['players']:
            room['setter_idx'] = (room['setter_idx'] + 1) % len(room['players'])
        room['question'] = ''
        room['answer'] = ''
        room['hint'] = ''
        room['submissions'] = {}
        room['contest_pending'] = False
        room['phase'] = 'asking'
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': sanitize_room(room, actor['id'], actor['secret'])})

@app.route('/api/verify_qa', methods=['POST'])
def verify_qa():
    data = request.get_json(silent=True) or {}
    q = str(data.get('question') or '').strip()
    a = str(data.get('answer') or '').strip()
    if not q or not a:
        return jsonify({'ok': False, 'verified': False, 'reason': 'Missing question or answer'})

    norm_a = normalize(a)
    if len(norm_a) < 1:
        return jsonify({'ok': True, 'verified': False, 'reason': 'Invalid answer'})

    # 1. Strict Math Verification
    expr = re.sub(r'[^0-9+\-*/().]', '', q.lower().replace('x', '*'))
    if expr and any(op in expr for op in '+-*/') and any(c.isdigit() for c in expr):
        try:
            val = eval(expr, {"__builtins__": None}, {})
            expected = str(int(val)) if float(val).is_integer() else str(round(float(val), 2))
            if normalize(expected) == norm_a:
                return jsonify({'ok': True, 'verified': True, 'source': 'Math Engine'})
            return jsonify({'ok': True, 'verified': False, 'reason': f'Math check failed! "{a}" is incorrect.'})
        except Exception:
            pass

    # Filter out filler words AND nationality/category adjectives that break music/title searches
    stop_words = {
        'who', 'what', 'where', 'when', 'which', 'how', 'many', 'is', 'was', 'are', 'were',
        'the', 'of', 'in', 'a', 'an', 'for', 'to', 'sang', 'song', 'titled', 'called', 'name',
        'artist', 'musician', 'singer', 'album', 'track', 'by', 'nigerian', 'american', 'british',
        'african', 'famous', 'popular', 'player', 'footballer', 'actor', 'actress', 'movie', 'film'
    }
    q_keywords = [w for w in normalize(q).split() if w not in stop_words and len(w) > 1]
    clean_q = ' '.join(q_keywords) if q_keywords else normalize(q)

    evidence_chunks = []

    # 2. iTunes / Apple Music API (Searches clean title + answer, e.g. "Gratitude Asake")
    try:
        itunes_url = 'https://apple.com' + urllib.parse.quote(f"{clean_q} {a}".strip()) + '&limit=10'
        req_it = urllib.request.Request(itunes_url, headers={'User-Agent': 'DoubleSageGame/1.0'})
        with urllib.request.urlopen(req_it, timeout=4) as resp_it:
            it_data = json.loads(resp_it.read().decode('utf-8'))
        for item in it_data.get('results', []):
            track_info = normalize(f"{item.get('artistName', '')} {item.get('trackName', '')} {item.get('collectionName', '')}")
            evidence_chunks.append(track_info)
    except Exception:
        pass

    # 3. Wikipedia API (Searches clean keywords + answer, and full question)
    for query_str in (f"{clean_q} {a}".strip(), clean_q):
        try:
            wiki_url = 'https://wikipedia.org' + urllib.parse.quote(query_str) + '&format=json'
            req = urllib.request.Request(wiki_url, headers={'User-Agent': 'DoubleSageGame/1.0'})
            with urllib.request.urlopen(req, timeout=4) as resp:
                res_data = json.loads(resp.read().decode('utf-8'))
            for h in res_data.get('query', {}).get('search', [])[:5]:
                evidence_chunks.append(normalize(h.get('title', '') + ' ' + re.sub(r'<[^>]+>', '', h.get('snippet', ''))))
        except Exception:
            pass

    # 4. DuckDuckGo Instant Answer API
    try:
        ddg_url = 'https://duckduckgo.com' + urllib.parse.quote(f"{clean_q} {a}".strip()) + '&format=json&no_html=1'
        req2 = urllib.request.Request(ddg_url, headers={'User-Agent': 'DoubleSageGame/1.0'})
        with urllib.request.urlopen(req2, timeout=4) as resp2:
            ddg_data = json.loads(resp2.read().decode('utf-8'))
        for field in ('AbstractText', 'Answer', 'Heading'):
            if ddg_data.get(field):
                evidence_chunks.append(normalize(ddg_data[field]))
    except Exception:
        pass

    ans_words = [w for w in norm_a.split() if len(w) > 1] or norm_a.split()
    for chunk in evidence_chunks:
        has_answer = (norm_a in chunk) or (ans_words and all(w in chunk for w in ans_words))
        has_question_context = (not q_keywords) or any(kw in chunk for kw in q_keywords)
        if has_answer and has_question_context:
            return jsonify({'ok': True, 'verified': True, 'source': 'Verified Facts'})

    return jsonify({
        'ok': True,
        'verified': False,
        'reason': f'Fact-check failed: "{a}" could not be verified for that question.'
    })


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<meta name="google-site-verification" content="DqbTl5Xqf8ETz3PRIwKS1010gTzP1n3pcM0iDUoSA5c" />
<title>Double Sage — Free Online Multiplayer Trivia &amp; Spelling Bee Game</title>
<meta name="description" content="Play Double Sage free online! Challenge Sage Bot solo or host live multiplayer trivia and spelling bee battles with friends and weekend tournaments.">
<meta name="keywords" content="Double Sage, Double Sage game, online trivia game, multiplayer spelling bee, Nigerian trivia game, free quiz game">
<meta name="robots" content="index, follow">
<link rel="canonical" href="https://double-sage.onrender.com">
<link rel="manifest" href="/manifest.json">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png">
<meta name="theme-color" content="#070b14">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Double Sage">
<link rel="apple-touch-icon" href="/double_sage_icon-192.png">
<!-- Open Graph / WhatsApp / X Social Preview -->
<meta property="og:type" content="website">
<meta property="og:site_name" content="Double Sage">
<meta property="og:title" content="Double Sage — Two Minds. One Crown.">
<meta property="og:description" content="Free real-time trivia &amp; spelling battles. Duel Sage Bot solo or host live rooms of up to 10 friends.">
<meta property="og:url" content="https://double-sage.onrender.com">
<meta property="og:image" content="https://double-sage.onrender.com">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Double Sage — Multiplayer Trivia &amp; Spelling Game">
<meta name="twitter:description" content="Outsmart, outguess, and outscore in real-time trivia &amp; spelling battles.">
<meta name="twitter:image" content="https://double-sage.onrender.com">

<!-- Google Rich Results VideoGame Schema -->
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "VideoGame",
  "name": "Double Sage",
  "alternateName": "Double Sage Game",
  "url": "https://double-sage.onrender.com",
  "description": "Free real-time online multiplayer trivia and spelling bee battle game.",
  "genre": ["Trivia", "Word Game", "Multiplayer"],
  "playMode": ["SinglePlayer", "MultiPlayer"],
  "applicationCategory": "Game",
  "operatingSystem": "Web Browser",
  "offers": {
    "@type": "Offer",
    "price": "0",
    "priceCurrency": "NGN"
  }
}
</script>
<style>
  :root {
    --bg: #070b14;
    --bg-elevated: #0d1424;
    --card: #101829;
    --card-solo: linear-gradient(165deg, #0d1b33 0%, #091224 100%);
    --card-multi: linear-gradient(165deg, #1a1814 0%, #11131c 100%);
    --card2: #182236;
    --accent: #38bdf8;
    --accent-glow: rgba(56, 189, 248, 0.25);
    --gold: #facc15;
    --gold-glow: rgba(250, 204, 21, 0.22);
    --green: #22c55e;
    --red: #ef4444;
    --text: #f8fafc;
    --muted: #94a3b8;
    --border: rgba(148, 163, 184, 0.14);
  }
  * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
  body {
    margin: 0;
    background: radial-gradient(circle at 50% 0%, #101d38 0%, var(--bg) 58%);
    color: var(--text);
    min-height: 100vh;
    padding-bottom: 50px;
  }

  /* DESKTOP & MOBILE HEADER */
  header {
    background: rgba(9, 13, 22, 0.88);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--border);
    padding: 12px 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    position: sticky;
    top: 0;
    z-index: 60;
  }
  .brand {
    font-weight: 900;
    font-size: 18px;
    color: var(--text);
    letter-spacing: 0.6px;
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .brand span { color: var(--gold); }
  .desktop-nav {
    display: flex;
    align-items: center;
    gap: 6px;
    background: #0d1424;
    padding: 4px;
    border-radius: 999px;
    border: 1px solid var(--border);
  }
  .nav-pill {
    background: transparent;
    color: var(--muted);
    border: none;
    padding: 7px 14px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 700;
    cursor: pointer;
    transition: 0.15s;
  }
  .nav-pill:hover, .nav-pill.active {
    background: #1e293b;
    color: var(--text);
  }
  .pill {
    background: #131c2e;
    color: #e2e8f0;
    border: 1px solid #26334d;
    padding: 7px 13px;
    border-radius: 999px;
    font-size: 12px;
    cursor: pointer;
    font-weight: 700;
    transition: 0.15s;
  }
  .pill:hover { border-color: var(--accent); }

  /* MAIN LAYOUT CONTAINER */
  .container { max-width: 980px; margin: 18px auto; padding: 0 16px; }
  .gameplay-narrow { max-width: 660px; margin: 0 auto; }

  /* HERO SECTION */
  .hero-banner { text-align: center; padding: 14px 8px 20px; }
  .hero-kicker {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: rgba(56, 189, 248, 0.1);
    border: 1px solid rgba(56, 189, 248, 0.3);
    color: var(--accent);
    padding: 5px 14px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 1px;
    text-transform: uppercase;
    margin-bottom: 10px;
  }
  .hero-kicker-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--green); box-shadow: 0 0 8px var(--green); }
  .hero-title {
    font-size: 38px;
    font-weight: 900;
    margin: 0;
    letter-spacing: -0.5px;
    line-height: 1.12;
  }
  .hero-title span { color: var(--gold); }
  .hero-sub {
    color: var(--muted);
    font-size: 14px;
    margin: 8px auto 0;
    max-width: 520px;
  }

  /* MOBILE SEGMENTED ARENA SWITCHER (HIDDEN ON DESKTOP) */
  .mobile-arena-tabs {
    display: none;
    background: #0d1424;
    padding: 5px;
    border-radius: 14px;
    border: 1px solid var(--border);
    margin-bottom: 14px;
    gap: 6px;
  }
  .m-arena-tab {
    flex: 1;
    border: none;
    background: transparent;
    color: var(--muted);
    padding: 11px 8px;
    border-radius: 10px;
    font-size: 13px;
    font-weight: 800;
    cursor: pointer;
    transition: 0.15s;
  }
  .m-arena-tab.active-solo { background: linear-gradient(135deg, #0284c7, #38bdf8); color: #04101d; }
  .m-arena-tab.active-multi { background: linear-gradient(135deg, #eab308, #facc15); color: #1a1200; }

  /* DUAL DESKTOP GRID */
  .dual-arena-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
    align-items: stretch;
  }
  .card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 20px;
    padding: 20px;
    margin-bottom: 14px;
    box-shadow: 0 14px 34px rgba(0, 0, 0, 0.4);
  }
  .arena-card-solo {
    background: var(--card-solo);
    border: 1px solid rgba(56, 189, 248, 0.28);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .arena-card-multi {
    background: var(--card-multi);
    border: 1px solid rgba(250, 204, 21, 0.28);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .arena-card-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;
  }
  .arena-card-title { font-size: 19px; font-weight: 900; margin: 0; }
  .arena-tag-solo {
    background: rgba(56, 189, 248, 0.14);
    color: var(--accent);
    font-size: 11px;
    font-weight: 800;
    padding: 4px 10px;
    border-radius: 999px;
  }
  .arena-tag-multi {
    background: rgba(250, 204, 21, 0.14);
    color: var(--gold);
    font-size: 11px;
    font-weight: 800;
    padding: 4px 10px;
    border-radius: 999px;
  }

  /* BOSS NOTICE BOX IN SOLO CARD */
  .boss-notice-pill {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    background: rgba(239, 68, 68, 0.1);
    border: 1px solid rgba(239, 68, 68, 0.35);
    border-radius: 12px;
    padding: 9px 12px;
    margin-top: 12px;
    font-size: 12px;
    color: #fca5a5;
  }
  .boss-notice-pill b { color: #f87171; }

  /* INLINE JOIN STRIP AT BOTTOM OF MULTIPLAYER CARD */
  .inline-join-strip {
    margin-top: 14px;
    padding-top: 14px;
    border-top: 1px solid rgba(255, 255, 255, 0.08);
  }
  .inline-join-row { display: flex; gap: 8px; align-items: center; }
  .inline-join-row input {
    letter-spacing: 4px;
    font-weight: 900;
    text-align: center;
    text-transform: uppercase;
  }

  /* PICK YOUR SAGE STRIP */
  .sage-strip-card {
    background: #0d1424;
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 14px 18px;
    margin-top: 4px;
  }
  .sage-strip-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 1px;
    color: var(--muted);
    text-transform: uppercase;
  }
  .sage-strip-count { color: var(--accent); }
  .avatar-picker { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
  .avatar-opt {
    background: #090e1a;
    border: 1.5px solid #1e293b;
    border-radius: 14px;
    padding: 10px 8px;
    display: flex;
    align-items: center;
    gap: 10px;
    text-align: left;
    cursor: pointer;
    transition: 0.15s;
    color: var(--muted);
  }
  .avatar-opt.selected {
    border-color: var(--gold);
    background: #162036;
    color: var(--text);
    box-shadow: 0 0 18px rgba(250, 204, 21, 0.22);
  }
  .avatar-opt img {
    width: 44px;
    height: 44px;
    border-radius: 50%;
    border: 2px solid var(--accent);
    background: #0f172a;
    flex-shrink: 0;
  }
  .avatar-meta { display: flex; flex-direction: column; overflow: hidden; }
  .avatar-name { font-size: 12px; font-weight: 800; color: var(--text); white-space: nowrap; }
  .avatar-role { font-size: 10px; color: var(--muted); white-space: nowrap; }

  /* FORM ELEMENTS & BUTTONS */
  h2, h3 { margin: 0 0 10px 0; }
  label { display: block; font-size: 11px; color: var(--muted); margin: 10px 0 4px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.4px; }
  input, select, textarea {
    width: 100%;
    background: #080d18;
    border: 1px solid #26334d;
    color: var(--text);
    padding: 10px 12px;
    border-radius: 11px;
    font-size: 14px;
    outline: none;
    transition: 0.15s;
  }
  input:focus, select:focus { border-color: var(--accent); }
  .btn { width: 100%; padding: 13px; border: none; border-radius: 12px; font-size: 14px; font-weight: 900; cursor: pointer; margin-top: 12px; transition: 0.15s; }
  .btn-primary { background: linear-gradient(135deg, #0284c7, #38bdf8); color: #04101d; box-shadow: 0 6px 20px var(--accent-glow); }
  .btn-gold { background: linear-gradient(135deg, #eab308, #facc15); color: #1a1200; box-shadow: 0 6px 20px var(--gold-glow); }
  .btn-green { background: var(--green); color: #041f0e; }
  .btn-red { background: var(--red); color: #fff; }
  .btn-dark { background: #182236; color: #e2e8f0; border: 1px solid #2c3b59; }
  .btn-sm { width: auto; padding: 9px 14px; font-size: 12px; margin-top: 0; border-radius: 10px; }
  .row { display: flex; gap: 8px; align-items: center; }
  .row > * { flex: 1; }
  .badge { display: inline-block; background: #1e293b; color: var(--accent); padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; }
  .hint-box { background: #0f172a; border: 1px dashed var(--gold); color: var(--gold); padding: 10px 12px; border-radius: 10px; font-weight: 700; font-size: 14px; margin: 10px 0; }
  .player-item { display: flex; justify-content: space-between; align-items: center; background: var(--card2); padding: 10px 12px; border-radius: 10px; margin-bottom: 8px; }
  .timer-bar { font-size: 22px; font-weight: 900; color: var(--gold); text-align: center; background: #0f172a; padding: 8px; border-radius: 10px; margin-bottom: 10px; }
  .hidden { display: none !important; }

  /* SEGMENTED TABS INSIDE CARDS */
  .tab-bar { display: flex; gap: 4px; background: #080d18; padding: 4px; border-radius: 12px; border: 1px solid #1e293b; margin-bottom: 10px; }
  .tab-btn { flex: 1; background: transparent; color: var(--muted); border: none; padding: 8px 6px; border-radius: 9px; font-size: 12px; font-weight: 800; cursor: pointer; transition: 0.15s; }
  .tab-btn.active { background: #1e293b; color: var(--text); box-shadow: 0 2px 8px rgba(0,0,0,0.3); }
  /* SOUND SETTINGS DRAWER (EXACT MOCKUP MATCH) */
  .sound-icon-btn {
    width: 40px;
    height: 40px;
    border-radius: 12px;
    background: #141923;
    border: 1.5px solid rgba(250, 204, 21, 0.55);
    color: var(--gold);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 16px;
    cursor: pointer;
    box-shadow: 0 0 14px rgba(250, 204, 21, 0.15);
    transition: 0.15s;
  }
  .sound-icon-btn:hover {
    border-color: var(--gold);
    box-shadow: 0 0 18px rgba(250, 204, 21, 0.3);
  }
  .audio-popover {
    position: fixed;
    top: 66px;
    right: 20px;
    width: 315px;
    background: #131926;
    border: 1px solid rgba(250, 204, 21, 0.32);
    border-radius: 18px;
    padding: 16px;
    z-index: 100;
    box-shadow: 0 22px 50px rgba(0, 0, 0, 0.78);
  }
  .audio-popover::before {
    content: "";
    position: absolute;
    top: -7px;
    right: 14px;
    width: 12px;
    height: 12px;
    background: #131926;
    border-left: 1px solid rgba(250, 204, 21, 0.32);
    border-top: 1px solid rgba(250, 204, 21, 0.32);
    transform: rotate(45deg);
  }
  .sound-sheet-head {
    font-size: 11px;
    font-weight: 900;
    letter-spacing: 1.2px;
    color: var(--gold);
    text-transform: uppercase;
    margin-bottom: 12px;
  }
  .sound-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 8px 0;
  }
  .sound-row-info { display: flex; flex-direction: column; gap: 2px; }
  .sound-row-title { font-size: 13px; font-weight: 800; color: var(--text); }
  .sound-row-sub { font-size: 11px; color: var(--muted); }
  .sage-switch {
    width: 44px;
    height: 24px;
    border-radius: 999px;
    background: #1e293b;
    border: 1px solid #334155;
    position: relative;
    cursor: pointer;
    flex-shrink: 0;
    transition: 0.2s;
    padding: 0;
  }
  .sage-switch::after {
    content: "";
    position: absolute;
    top: 2px;
    left: 2px;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: #94a3b8;
    transition: 0.2s;
  }
  .sage-switch.on {
    background: linear-gradient(135deg, #0284c7, #38bdf8);
    border-color: #38bdf8;
    box-shadow: 0 0 12px rgba(56, 189, 248, 0.4);
  }
  .sage-switch.on::after {
    left: 22px;
    background: #ffffff;
  }
  .sound-divider {
    height: 1px;
    background: rgba(148, 163, 184, 0.14);
    margin: 10px 0 12px;
  }
  .sound-vol-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 0.8px;
    color: var(--muted);
    margin-bottom: 8px;
  }
  .sound-vol-head span:last-child { color: var(--text); font-size: 12px; }
  .sage-vol-range {
    -webkit-appearance: none;
    appearance: none;
    width: 100%;
    height: 6px;
    border-radius: 999px;
    background: linear-gradient(90deg, #38bdf8 0%, #facc15 70%, #1e293b 70%);
    outline: none;
    border: none;
    padding: 0;
    margin: 0 0 14px;
  }
  .sage-vol-range::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: #ffffff;
    border: 2px solid #facc15;
    box-shadow: 0 0 8px rgba(250, 204, 21, 0.6);
    cursor: pointer;
  }
  .sound-btn-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }
  .sound-action-btn {
    background: #0d131f;
    border: 1px solid #26334d;
    color: var(--text);
    border-radius: 10px;
    padding: 9px 10px;
    font-size: 12px;
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    cursor: pointer;
    margin: 0;
    text-transform: none;
    letter-spacing: 0;
    transition: 0.15s;
  }
  .sound-action-btn:hover { border-color: var(--accent); }
/* FIXED MOBILE BOTTOM NAV (HIDDEN ON DESKTOP) */
.mobile-bottom-nav {
display: none;
position: fixed;
bottom: 0;
left: 0;
right: 0;
background: rgba(9, 13, 22, 0.96);
backdrop-filter: blur(12px);
border-top: 1px solid var(--border);
padding: 6px 8px 10px;
z-index: 80;
justify-content: space-around;
}
.m-nav-item {
background: transparent;
border: none;
color: var(--muted);
display: flex;
flex-direction: column;
align-items: center;
gap: 3px;
font-size: 11px;
font-weight: 700;
cursor: pointer;
padding: 4px 10px;
}
.m-nav-item.active { color: var(--accent); }
.m-nav-icon { font-size: 17px; }
  /* LIVE DUEL STAGE (3-COLUMN DESKTOP + COMPACT MOBILE) */
  .duel-wide-wrap { max-width: 960px; margin: 0 auto; }
  .duel-topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 12px;
  }
  .duel-back-btn {
    width: 38px;
    height: 38px;
    border-radius: 12px;
    background: #131926;
    border: 1px solid #26334d;
    color: var(--text);
    font-size: 16px;
    font-weight: 900;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }
  .duel-mode-pill {
    background: #101726;
    border: 1px solid #26334d;
    border-radius: 999px;
    padding: 7px 16px;
    font-size: 12px;
    font-weight: 800;
    color: var(--text);
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .duel-round-header { text-align: center; margin-bottom: 14px; }
  .duel-round-label {
    font-size: 11px;
    font-weight: 900;
    letter-spacing: 1.6px;
    color: var(--muted);
    text-transform: uppercase;
    margin-bottom: 8px;
  }
  .duel-progress-bars {
    display: flex;
    justify-content: center;
    gap: 6px;
    max-width: 240px;
    margin: 0 auto;
  }
  .duel-prog-seg {
    height: 5px;
    flex: 1;
    border-radius: 999px;
    background: #1e293b;
    transition: 0.25s;
  }
  .duel-prog-seg.done { background: var(--gold); }
  .duel-prog-seg.active { background: var(--accent); box-shadow: 0 0 10px var(--accent); }

  .duel-3col-grid {
    display: grid;
    grid-template-columns: 215px 1fr 215px;
    gap: 16px;
    align-items: stretch;
  }
  .duel-fighter-card {
    border-radius: 20px;
    padding: 20px 14px;
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 6px;
  }
  .duel-fighter-you {
    background: linear-gradient(180deg, #1b1a17 0%, #0e121d 100%);
    border: 1.5px solid rgba(250, 204, 21, 0.42);
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.45);
  }
  .duel-fighter-bot {
    background: linear-gradient(180deg, #0d1e29 0%, #0b111c 100%);
    border: 1.5px solid rgba(56, 189, 248, 0.42);
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.45);
  }
  .duel-fighter-av {
    width: 78px;
    height: 78px;
    border-radius: 50%;
    object-fit: cover;
    background: #090d16;
    margin-bottom: 4px;
  }
  .duel-fighter-you .duel-fighter-av { border: 3px solid var(--gold); box-shadow: 0 0 22px rgba(250, 204, 21, 0.35); }
  .duel-fighter-bot .duel-fighter-av { border: 3px solid var(--accent); box-shadow: 0 0 22px rgba(56, 189, 248, 0.35); }
  .duel-fighter-name { font-size: 16px; font-weight: 900; color: var(--text); }
  .duel-fighter-sub { font-size: 11px; color: var(--muted); font-weight: 600; }
  .duel-fighter-pts { font-size: 36px; font-weight: 900; line-height: 1; margin-top: 6px; }
  .duel-fighter-you .duel-fighter-pts { color: var(--gold); }
  .duel-fighter-bot .duel-fighter-pts { color: var(--accent); }
  .duel-pts-cap { font-size: 10px; font-weight: 800; letter-spacing: 1px; color: var(--muted); text-transform: uppercase; }
  .duel-status-chip {
    margin-top: 8px;
    padding: 5px 12px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 800;
  }
  .chip-you { background: rgba(250, 204, 21, 0.14); border: 1px solid rgba(250, 204, 21, 0.35); color: var(--gold); }
  .chip-bot { background: rgba(56, 189, 248, 0.14); border: 1px solid rgba(56, 189, 248, 0.35); color: var(--accent); }

  /* CENTER TIMER RING & QUESTION CARD */
  .duel-center-col { display: flex; flex-direction: column; align-items: center; }
  .duel-ring-wrap {
    position: relative;
    width: 108px;
    height: 108px;
    margin-bottom: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .duel-ring-svg { transform: rotate(-90deg); width: 108px; height: 108px; }
  .duel-ring-bg { fill: none; stroke: #1e293b; stroke-width: 8; }
  .duel-ring-fg {
    fill: none;
    stroke: var(--gold);
    stroke-width: 8;
    stroke-linecap: round;
    stroke-dasharray: 289;
    stroke-dashoffset: 0;
    transition: stroke-dashoffset 0.9s linear, stroke 0.3s;
  }
  .duel-ring-text {
    position: absolute;
    text-align: center;
    line-height: 1;
  }
  .duel-ring-sec { font-size: 28px; font-weight: 900; color: var(--text); display: block; }
  .duel-ring-unit { font-size: 10px; font-weight: 800; letter-spacing: 1px; color: var(--muted); }

  .duel-q-card {
    width: 100%;
    background: linear-gradient(180deg, #162447 0%, #101829 100%);
    border: 1px solid rgba(56, 189, 248, 0.28);
    border-radius: 20px;
    padding: 20px 18px;
    text-align: center;
    box-shadow: 0 14px 34px rgba(0, 0, 0, 0.45);
    margin-bottom: 12px;
  }
  .duel-q-kicker {
    font-size: 11px;
    font-weight: 900;
    letter-spacing: 1.4px;
    color: var(--accent);
    text-transform: uppercase;
    margin-bottom: 8px;
  }
  .duel-q-text {
    font-size: 21px;
    font-weight: 900;
    color: var(--text);
    line-height: 1.3;
    margin-bottom: 14px;
  }
  .duel-hint-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: rgba(250, 204, 21, 0.1);
    border: 1px solid rgba(250, 204, 21, 0.42);
    color: var(--gold);
    padding: 6px 14px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 800;
  }

  .duel-input-bar {
    width: 100%;
    display: flex;
    gap: 8px;
    align-items: center;
  }
  .duel-answer-inp {
    flex: 1;
    background: #070b14;
    border: 1.5px solid var(--accent);
    box-shadow: 0 0 16px rgba(56, 189, 248, 0.22);
    color: var(--text);
    padding: 13px 14px;
    border-radius: 14px;
    font-size: 16px;
    font-weight: 800;
  }
  .duel-lock-btn {
    background: linear-gradient(135deg, #eab308, #facc15);
    color: #1a1200;
    border: none;
    border-radius: 14px;
    padding: 13px 18px;
    font-size: 14px;
    font-weight: 900;
    cursor: pointer;
    white-space: nowrap;
    box-shadow: 0 6px 20px rgba(250, 204, 21, 0.3);
  }
  .duel-sub-tip {
    font-size: 11px;
    color: var(--muted);
    margin-top: 8px;
    text-align: center;
  }
  .duel-boss-footer {
    margin-top: 12px;
    font-size: 11px;
    color: #fca5a5;
    text-align: center;
  }

  @media (max-width: 768px) {
    .duel-3col-grid {
      grid-template-columns: 1fr auto 1fr;
      gap: 8px;
      align-items: center;
    }
    .duel-fighter-card { padding: 10px 6px; border-radius: 14px; }
    .duel-fighter-av { width: 44px; height: 44px; }
    .duel-fighter-name { font-size: 12px; }
    .duel-fighter-sub, .duel-status-chip { display: none; }
    .duel-fighter-pts { font-size: 22px; margin-top: 2px; }
    .duel-ring-wrap { width: 76px; height: 76px; margin-bottom: 0; }
    .duel-ring-svg { width: 76px; height: 76px; }
    .duel-ring-sec { font-size: 20px; }
    .duel-center-col { display: contents; }
    .duel-q-card, #botAnsweringBox, #botAskingBox, #botThinkingBox, #botReviewBox, #botGameoverBox, #pilitusBossHud {
      grid-column: 1 / -1;
    }
    .duel-q-text { font-size: 17px; }
    .duel-input-bar { flex-wrap: wrap; }
    .duel-lock-btn { width: 100%; padding: 14px; }
  }
  /* QUESTION PACKS STUDIO (DESKTOP 2-COL + MOBILE ACCORDION) */
  .qb-studio-box {
    background: #0b101d;
    border: 1px solid #1e293b;
    border-radius: 22px;
    max-width: 1020px;
    width: 100%;
    max-height: 90vh;
    overflow-y: auto;
    padding: 22px;
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.78);
  }
  .qb-studio-top {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 18px;
  }
  .qb-studio-title { font-size: 28px; font-weight: 900; margin: 0; letter-spacing: -0.4px; }
  .qb-studio-title span { color: var(--gold); }
  .qb-studio-sub { font-size: 13px; color: var(--muted); margin: 3px 0 0; }
  .qb-top-controls { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }

  .qb-workspace-grid {
    display: grid;
    grid-template-columns: 255px 1fr;
    gap: 16px;
    align-items: start;
  }
  .qb-sidebar { display: flex; flex-direction: column; gap: 12px; }
  .qb-side-panel {
    background: #101726;
    border: 1px solid #1e293b;
    border-radius: 18px;
    padding: 14px;
  }
  .qb-side-label {
    font-size: 10px;
    font-weight: 900;
    letter-spacing: 1.2px;
    color: var(--muted);
    text-transform: uppercase;
    margin-bottom: 10px;
  }
  .qb-mystery-card {
    background: linear-gradient(135deg, rgba(139, 92, 246, 0.16), rgba(56, 189, 248, 0.08));
    border: 1px solid rgba(167, 139, 250, 0.35);
    border-radius: 16px;
    padding: 12px 14px;
    display: flex;
    align-items: center;
    gap: 10px;
    cursor: pointer;
    transition: 0.15s;
  }
  .qb-mystery-card:hover { border-color: #a78bfa; transform: translateY(-1px); }

  .qb-main-col { display: flex; flex-direction: column; gap: 14px; }
  .qb-active-card {
    background: #101726;
    border: 1px solid #1e293b;
    border-radius: 18px;
    padding: 16px;
  }
  .qb-active-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding-bottom: 12px;
    border-bottom: 1px solid rgba(148, 163, 184, 0.12);
    margin-bottom: 12px;
  }
  .qb-pack-actions { display: flex; gap: 6px; flex-wrap: wrap; }
  .qb-act-btn {
    background: #161f33;
    border: 1px solid #26334d;
    color: var(--text);
    padding: 6px 11px;
    border-radius: 9px;
    font-size: 12px;
    font-weight: 700;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }
  .qb-act-btn:hover { border-color: var(--accent); }
  .qb-act-del {
    background: rgba(239, 68, 68, 0.12);
    border-color: rgba(239, 68, 68, 0.35);
    color: #fca5a5;
  }

  .qb-add-inline {
    display: grid;
    grid-template-columns: 1.4fr 1fr auto auto;
    gap: 8px;
    align-items: center;
    margin-top: 8px;
  }
  .qb-lock-strip {
    margin-top: 12px;
    background: #0b101d;
    border: 1px solid #1e293b;
    border-radius: 14px;
    padding: 10px 14px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }

  /* BOTTOM 3 TOOL CARDS */
  .qb-tools-3grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
  }
  .qb-tool-card {
    background: #101726;
    border: 1px solid #1e293b;
    border-radius: 18px;
    padding: 14px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .qb-tool-icon {
    width: 32px;
    height: 32px;
    border-radius: 9px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 15px;
    margin-bottom: 8px;
  }
  .qb-tool-title { font-size: 14px; font-weight: 800; color: var(--text); margin-bottom: 4px; }
  .qb-tool-desc { font-size: 11px; color: var(--muted); line-height: 1.4; margin-bottom: 10px; }
  .qb-tpl-links {
    display: flex;
    justify-content: center;
    gap: 12px;
    margin-top: 8px;
    font-size: 11px;
  }
  .qb-tpl-links button {
    background: none;
    border: none;
    color: var(--accent);
    font-size: 11px;
    font-weight: 700;
    cursor: pointer;
    padding: 0;
    text-decoration: underline;
  }

  /* MOBILE QUESTION PACKS ADAPTATION */
  @media (max-width: 820px) {
    .qb-studio-box { padding: 14px; border-radius: 18px; }
    .qb-studio-title { font-size: 22px; }
    .qb-workspace-grid { grid-template-columns: 1fr; }
    .qb-add-inline { grid-template-columns: 1fr; }
    .qb-tools-3grid { grid-template-columns: 1fr; }
  }  
    /* POST-MATCH RESULTS DASHBOARD (VICTORY / DEFEAT / DRAW) */
  .res-board {
    border-radius: 22px;
    padding: 22px 18px;
    text-align: center;
    margin-bottom: 14px;
    box-shadow: 0 20px 50px rgba(0, 0, 0, 0.65);
  }
  .res-board-win {
    background: radial-gradient(circle at 50% 0%, rgba(250, 204, 21, 0.16) 0%, #0d1322 65%);
    border: 1.5px solid rgba(250, 204, 21, 0.45);
  }
  .res-board-loss {
    background: radial-gradient(circle at 50% 0%, rgba(239, 68, 68, 0.18) 0%, #0d1322 65%);
    border: 1.5px solid rgba(239, 68, 68, 0.45);
  }
  .res-board-tie {
    background: radial-gradient(circle at 50% 0%, rgba(56, 189, 248, 0.16) 0%, #0d1322 65%);
    border: 1.5px solid rgba(56, 189, 248, 0.45);
  }
  .res-kicker {
    font-size: 11px;
    font-weight: 900;
    letter-spacing: 1.6px;
    color: var(--muted);
    text-transform: uppercase;
    margin-bottom: 6px;
  }
  .res-headline {
    font-size: 40px;
    font-weight: 900;
    letter-spacing: 2px;
    line-height: 1.05;
    margin: 0;
  }
  .res-headline-win { color: var(--gold); text-shadow: 0 0 28px rgba(250, 204, 21, 0.4); }
  .res-headline-loss { color: #f87171; text-shadow: 0 0 28px rgba(239, 68, 68, 0.4); }
  .res-headline-tie { color: var(--accent); text-shadow: 0 0 28px rgba(56, 189, 248, 0.4); }
  .res-subline { font-size: 13px; color: #cbd5e1; margin: 8px 0 18px; }

  .res-vs-grid {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    gap: 12px;
    align-items: center;
    margin-bottom: 14px;
  }
  .res-fighter-box {
    position: relative;
    background: #101726;
    border: 1.5px solid #26334d;
    border-radius: 18px;
    padding: 16px 14px;
    display: flex;
    align-items: center;
    gap: 12px;
    text-align: left;
  }
  .res-fighter-winner {
    border-color: rgba(250, 204, 21, 0.55);
    background: linear-gradient(180deg, rgba(250, 204, 21, 0.08) 0%, #101726 100%);
  }
  .res-winner-tag {
    position: absolute;
    top: -10px;
    left: 14px;
    background: var(--gold);
    color: #140e00;
    font-size: 10px;
    font-weight: 900;
    letter-spacing: 0.8px;
    padding: 2px 9px;
    border-radius: 6px;
  }
  .res-av {
    width: 58px;
    height: 58px;
    border-radius: 50%;
    object-fit: cover;
    border: 2.5px solid var(--gold);
    background: #070b14;
    flex-shrink: 0;
  }
  .res-vs-badge {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    background: #131b2e;
    border: 1px solid #26334d;
    color: var(--muted);
    font-size: 11px;
    font-weight: 900;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .res-stats-4 {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin-bottom: 14px;
  }
  .res-stat-card {
    background: #101726;
    border: 1px solid #1e293b;
    border-radius: 14px;
    padding: 12px 8px;
  }
  .res-stat-val { font-size: 20px; font-weight: 900; color: var(--text); }
  .res-stat-lbl { font-size: 10px; font-weight: 800; letter-spacing: 0.8px; color: var(--muted); margin-top: 3px; }

  .res-rounds-box {
    background: #101726;
    border: 1px solid #1e293b;
    border-radius: 16px;
    padding: 12px 14px;
    text-align: left;
    margin-bottom: 12px;
  }
  .res-round-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 7px 0;
    border-bottom: 1px solid rgba(148, 163, 184, 0.08);
    font-size: 12px;
  }
  .res-round-row:last-child { border-bottom: none; }

  @media (max-width: 768px) {
    .res-headline { font-size: 30px; }
    .res-vs-grid { grid-template-columns: 1fr 1fr; }
    .res-vs-badge { display: none; }
    .res-fighter-box { flex-direction: column; text-align: center; padding: 14px 8px; gap: 6px; }
    .res-winner-tag { left: 50%; transform: translateX(-50%); }
    .res-stats-4 { grid-template-columns: repeat(4, 1fr); gap: 6px; }
    .res-stat-val { font-size: 16px; }
  }
    /* REVIEW MISSES & PRACTICE MODE */
  .misses-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 12px;
    margin: 16px 0;
    text-align: left;
  }
  .miss-card {
    background: #101726;
    border: 1px solid #26334d;
    border-radius: 18px;
    padding: 16px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .miss-card-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;
  }
  .miss-round-tag { font-size: 10px; font-weight: 900; letter-spacing: 1.2px; color: var(--muted); }
  .miss-badge {
    background: rgba(239, 68, 68, 0.14);
    border: 1px solid rgba(239, 68, 68, 0.4);
    color: #f87171;
    font-size: 10px;
    font-weight: 900;
    padding: 2px 8px;
    border-radius: 999px;
  }
  .miss-q-text { font-size: 15px; font-weight: 800; color: var(--text); margin-bottom: 12px; line-height: 1.35; }
  .miss-ans-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 10px;
    border-radius: 10px;
    font-size: 12px;
    font-weight: 800;
    margin-bottom: 6px;
  }
  .miss-you-box { background: rgba(239, 68, 68, 0.1); border: 1px solid rgba(239, 68, 68, 0.35); color: #fca5a5; }
  .miss-right-box { background: rgba(34, 197, 94, 0.1); border: 1px solid rgba(34, 197, 94, 0.35); color: #86efac; }
  .miss-add-btn {
    background: none;
    border: none;
    color: var(--accent);
    font-size: 12px;
    font-weight: 700;
    cursor: pointer;
    padding: 8px 0 0;
    text-align: left;
  }
  .miss-add-btn:hover { text-decoration: underline; }
  /* TOURNAMENTS HUB (DESKTOP 2-COL + PHONE RESPONSIVE) */
  .tourney-hub-wrap {
    background: linear-gradient(180deg, #0d1424 0%, #090d16 100%);
    border: 1px solid rgba(250, 204, 21, 0.28);
    border-radius: 22px;
    padding: 22px;
    margin-top: 14px;
    box-shadow: 0 20px 50px rgba(0, 0, 0, 0.6);
  }
  .tourney-top-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 18px;
  }
  .tourney-title { font-size: 28px; font-weight: 900; color: var(--gold); margin: 0; letter-spacing: -0.4px; }
  .tourney-sub { font-size: 13px; color: var(--muted); margin: 3px 0 0; }
  .tourney-tabs {
    display: inline-flex;
    background: #070b14;
    border: 1px solid #1e293b;
    padding: 4px;
    border-radius: 12px;
    gap: 4px;
  }
  .tourney-tab-btn {
    background: transparent;
    border: none;
    color: var(--muted);
    padding: 8px 14px;
    border-radius: 9px;
    font-size: 12px;
    font-weight: 800;
    cursor: pointer;
    transition: 0.15s;
  }
  .tourney-tab-btn.active {
    background: linear-gradient(135deg, #eab308, #facc15);
    color: #140e00;
  }
  .tourney-main-grid {
    display: grid;
    grid-template-columns: 1fr 280px;
    gap: 16px;
    align-items: start;
  }
  .tourney-featured-card {
    background: radial-gradient(circle at 20% 0%, rgba(250, 204, 21, 0.14) 0%, #101726 65%);
    border: 1.5px solid rgba(250, 204, 21, 0.42);
    border-radius: 20px;
    padding: 20px;
    margin-bottom: 14px;
  }
  .tourney-kicker {
    font-size: 10px;
    font-weight: 900;
    letter-spacing: 1.4px;
    color: var(--gold);
    text-transform: uppercase;
    margin-bottom: 6px;
  }
  .tourney-feat-title { font-size: 24px; font-weight: 900; color: var(--text); margin: 0 0 10px; }
  .tourney-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 14px; }
  .tourney-chip {
    background: rgba(15, 23, 42, 0.85);
    border: 1px solid #26334d;
    color: #cbd5e1;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
  }
  .tourney-metrics-3 {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 10px;
    margin-bottom: 16px;
  }
  .tourney-metric-box {
    background: rgba(7, 11, 20, 0.72);
    border: 1px solid #1e293b;
    border-radius: 14px;
    padding: 12px;
  }
  .tourney-metric-lbl { font-size: 10px; font-weight: 800; letter-spacing: 0.8px; color: var(--muted); text-transform: uppercase; }
  .tourney-metric-val { font-size: 19px; font-weight: 900; color: var(--text); margin-top: 4px; }
  .tourney-prog-track {
    width: 100%;
    height: 5px;
    background: #1e293b;
    border-radius: 999px;
    overflow: hidden;
    margin-top: 8px;
  }
  .tourney-prog-fill {
    height: 100%;
    background: linear-gradient(90deg, var(--accent), var(--gold));
    border-radius: 999px;
    transition: width 0.3s;
  }
  .tourney-feat-footer {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .tourney-countdown { display: flex; align-items: center; gap: 8px; }
  .tourney-cd-box {
    background: #070b14;
    border: 1px solid #26334d;
    border-radius: 10px;
    padding: 6px 10px;
    text-align: center;
    min-width: 48px;
  }
  .tourney-cd-num { font-size: 16px; font-weight: 900; color: var(--text); display: block; line-height: 1.1; }
  .tourney-cd-unit { font-size: 9px; font-weight: 800; color: var(--muted); }
  .tourney-more-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 10px;
  }
  .tourney-mini-card {
    background: #101726;
    border: 1px solid #1e293b;
    border-radius: 16px;
    padding: 14px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .tourney-free-badge {
    background: rgba(34, 197, 94, 0.14);
    border: 1px solid rgba(34, 197, 94, 0.4);
    color: var(--green);
    font-size: 10px;
    font-weight: 800;
    padding: 3px 8px;
    border-radius: 999px;
  }
  .tourney-side-col { display: flex; flex-direction: column; gap: 12px; }
  .tourney-lb-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 7px 0;
    border-bottom: 1px solid rgba(148, 163, 184, 0.08);
    font-size: 13px;
  }
  .tourney-lb-row:last-child { border-bottom: none; }
  .tourney-rank {
    width: 22px;
    height: 22px;
    border-radius: 50%;
    background: #1e293b;
    color: var(--text);
    font-size: 11px;
    font-weight: 900;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    margin-right: 8px;
  }
  .tourney-rank-1 { background: var(--gold); color: #140e00; }
  .tourney-entries-empty {
    border: 1px dashed #26334d;
    border-radius: 12px;
    padding: 14px;
    text-align: center;
    font-size: 12px;
    color: var(--muted);
    line-height: 1.45;
  }
  @media (max-width: 820px) {
    .tourney-hub-wrap { padding: 14px; }
    .tourney-main-grid { grid-template-columns: 1fr; }
    .tourney-metrics-3 { gap: 6px; }
    .tourney-metric-val { font-size: 14px; }
    .tourney-more-grid { grid-template-columns: 1fr; }
    .tourney-feat-footer { flex-direction: column; align-items: stretch; }
  }

  /* CLEAN HOMEPAGE VISUAL HIERARCHY */
  .hero-header-clean {
    text-align: center;
    padding: 12px 12px 18px;
    max-width: 640px;
    margin: 0 auto;
  }
  .hero-kicker-pill {
    display: inline-block;
    background: rgba(250, 204, 21, 0.12);
    border: 1px solid rgba(250, 204, 21, 0.35);
    color: var(--gold);
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 1px;
    padding: 4px 12px;
    border-radius: 999px;
    margin-bottom: 10px;
  }
  .hero-main-h1 {
    font-size: 36px;
    font-weight: 900;
    margin: 0 0 8px;
    letter-spacing: -0.6px;
    line-height: 1.1;
  }
  .hero-sub-desc {
    font-size: 14px;
    color: #cbd5e1;
    margin: 0;
    line-height: 1.5;
  }
  .primary-start-cta {
    width: 100%;
    padding: 16px 20px;
    border: none;
    border-radius: 14px;
    background: linear-gradient(135deg, #eab308, #facc15);
    color: #140e00;
    font-size: 16px;
    font-weight: 900;
    letter-spacing: 0.4px;
    cursor: pointer;
    box-shadow: 0 10px 26px rgba(250, 204, 21, 0.35);
    margin-top: 12px;
    transition: transform 0.15s;
  }
  .primary-start-cta:hover { transform: translateY(-1px); }
  .customize-drawer-toggle {
    width: 100%;
    background: #0b1120;
    border: 1px solid #26334d;
    color: #cbd5e1;
    padding: 9px 12px;
    border-radius: 10px;
    font-size: 12px;
    font-weight: 700;
    cursor: pointer;
    margin-top: 10px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .customize-drawer-body {
    background: #090e1a;
    border: 1px solid #1e293b;
    border-radius: 12px;
    padding: 12px;
    margin-top: 8px;
  }
  @media (max-width: 768px) {
    .hero-main-h1 { font-size: 28px; }
    .hero-sub-desc { font-size: 13px; }
  }
  /* 3-STEP ONBOARDING WIZARD (MATCHES DESIGN MOCKUPS) */
  .ob-overlay {
    position: fixed;
    inset: 0;
    background: #070b14;
    z-index: 99990;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 18px 16px;
    overflow-y: auto;
  }
  .ob-shell {
    width: 100%;
    max-width: 440px;
    margin: auto;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .ob-progress-top {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 4px;
  }
  .ob-back-circle {
    width: 38px;
    height: 38px;
    border-radius: 50%;
    background: #131926;
    border: 1px solid #26334d;
    color: var(--text);
    font-size: 16px;
    font-weight: 900;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .ob-step-meta { flex: 1; }
  .ob-step-label { font-size: 12px; color: var(--muted); font-weight: 700; margin-bottom: 6px; }
  .ob-bars { display: flex; gap: 6px; }
  .ob-bar { height: 4px; flex: 1; border-radius: 999px; background: #1e293b; }
  .ob-bar.active { background: var(--gold); }
  .ob-h1 { font-size: 28px; font-weight: 900; color: var(--text); margin: 0; line-height: 1.15; }
  .ob-sub { font-size: 13px; color: var(--muted); margin: 4px 0 6px; }
  .ob-choice-card {
    background: #111625;
    border: 1.5px solid #1e293b;
    border-radius: 16px;
    padding: 14px;
    display: flex;
    align-items: center;
    gap: 14px;
    text-align: left;
    cursor: pointer;
    width: 100%;
    transition: 0.15s;
  }
  .ob-choice-card:hover { border-color: var(--accent); transform: translateY(-1px); }
  .ob-choice-card.featured {
    border-color: var(--gold);
    background: linear-gradient(135deg, rgba(250, 204, 21, 0.08), #111625);
  }
  .ob-icon-sq {
    width: 44px;
    height: 44px;
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 20px;
    flex-shrink: 0;
  }
  .ob-icon-gold { background: var(--gold); color: #140e00; }
  .ob-icon-indigo { background: #4f46e5; color: #ffffff; }
  .ob-pill-tag {
    background: var(--gold);
    color: #140e00;
    font-size: 9px;
    font-weight: 900;
    padding: 2px 7px;
    border-radius: 6px;
    letter-spacing: 0.5px;
    margin-left: 6px;
    vertical-align: middle;
  }
  .ob-seg-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .ob-seg-grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .ob-pill-btn {
    background: #111625;
    border: 1.5px solid #1e293b;
    color: var(--text);
    padding: 12px 8px;
    border-radius: 12px;
    font-size: 13px;
    font-weight: 800;
    cursor: pointer;
    text-align: center;
  }
  .ob-pill-btn.active { background: var(--gold); border-color: var(--gold); color: #140e00; }
  .ob-radio-box {
    background: #111625;
    border: 1.5px solid #1e293b;
    border-radius: 14px;
    padding: 14px;
    display: flex;
    align-items: flex-start;
    gap: 12px;
    cursor: pointer;
    text-align: left;
    width: 100%;
  }
  .ob-radio-box.active { border-color: var(--gold); }
  .ob-radio-dot {
    width: 18px;
    height: 18px;
    border-radius: 50%;
    border: 2px solid #475569;
    margin-top: 2px;
    flex-shrink: 0;
    position: relative;
  }
  .ob-radio-box.active .ob-radio-dot { border-color: var(--gold); }
  .ob-radio-box.active .ob-radio-dot::after {
    content: "";
    position: absolute;
    inset: 3px;
    border-radius: 50%;
    background: var(--gold);
  }
  .ob-skip-link {
    background: none;
    border: none;
    color: var(--muted);
    text-decoration: underline;
    font-size: 13px;
    font-weight: 700;
    cursor: pointer;
    margin-top: 6px;
    text-align: center;
  }
  /* DAYLIGHT ARENA LIGHT MODE */
  body.light-theme {
    --bg: #f1f5f9;
    --bg-elevated: #ffffff;
    --card: #ffffff;
    --card-solo: linear-gradient(165deg, #f0f9ff 0%, #ffffff 100%);
    --card-multi: linear-gradient(165deg, #fefce8 0%, #ffffff 100%);
    --card2: #f8fafc;
    --accent: #0284c7;
    --accent-glow: rgba(2, 132, 199, 0.18);
    --gold: #d97706;
    --gold-glow: rgba(217, 119, 6, 0.18);
    --green: #16a34a;
    --red: #dc2626;
    --text: #0f172a;
    --muted: #475569;
    --border: rgba(15, 23, 42, 0.12);
    background: radial-gradient(circle at 50% 0%, #e0f2fe 0%, #f1f5f9 60%);
    color: #0f172a;
  }
  body.light-theme header {
    background: rgba(255, 255, 255, 0.92);
    border-bottom: 1px solid rgba(15, 23, 42, 0.1);
  }
  body.light-theme .desktop-nav,
  body.light-theme .mobile-arena-tabs,
  body.light-theme .tab-bar,
  body.light-theme .tourney-tabs {
    background: #e2e8f0;
    border-color: rgba(15, 23, 42, 0.12);
  }
  body.light-theme .nav-pill.active,
  body.light-theme .tab-btn.active {
    background: #ffffff;
    color: #0f172a;
  }
  body.light-theme .pill,
  body.light-theme .sound-icon-btn,
  body.light-theme .duel-back-btn,
  body.light-theme .duel-mode-pill,
  body.light-theme .qb-act-btn,
  body.light-theme .customize-drawer-toggle,
  body.light-theme .sound-action-btn {
    background: #ffffff;
    color: #0f172a;
    border-color: #cbd5e1;
  }
  body.light-theme .card,
  body.light-theme .modal-box,
  body.light-theme .qb-studio-box,
  body.light-theme .tourney-hub-wrap,
  body.light-theme .audio-popover {
    background: #ffffff;
    border-color: #cbd5e1;
    box-shadow: 0 14px 34px rgba(15, 23, 42, 0.1);
  }
  body.light-theme .sage-strip-card,
  body.light-theme .qb-side-panel,
  body.light-theme .qb-active-card,
  body.light-theme .qb-tool-card,
  body.light-theme .tourney-mini-card,
  body.light-theme .tourney-metric-box,
  body.light-theme .tourney-cd-box,
  body.light-theme .res-fighter-box,
  body.light-theme .res-stat-card,
  body.light-theme .res-rounds-box,
  body.light-theme .miss-card,
  body.light-theme .victory-share-box,
  body.light-theme .customize-drawer-body,
  body.light-theme .qb-lock-strip,
  body.light-theme footer,
  body.light-theme #tourneyPanelSupport,
  body.light-theme #tourneyPanelSupport a {
    background: #ffffff !important;
    border-color: #cbd5e1 !important;
    color: #0f172a !important;
    box-shadow: 0 6px 18px rgba(15, 23, 42, 0.06);
  }
  body.light-theme footer strong {
    color: #0f172a !important;
  }
  body.light-theme .tourney-featured-card {
    background: radial-gradient(circle at 20% 0%, rgba(250, 204, 21, 0.22) 0%, #fffbeb 70%);
    border-color: #f59e0b;
  }
  body.light-theme .tourney-chip {
    background: #ffffff;
    border-color: #cbd5e1;
    color: #334155;
  }
  body.light-theme input,
  body.light-theme select,
  body.light-theme textarea {
    background: #ffffff;
    color: #0f172a;
    border-color: #cbd5e1;
  }
  body.light-theme .avatar-opt {
    background: #ffffff;
    border-color: #cbd5e1;
  }
  body.light-theme .avatar-opt.selected {
    background: #fef9c3;
    border-color: #eab308;
  }
  body.light-theme .duel-fighter-you {
    background: linear-gradient(180deg, #fef9c3 0%, #ffffff 100%);
  }
  body.light-theme .duel-fighter-bot {
    background: linear-gradient(180deg, #e0f2fe 0%, #ffffff 100%);
  }
  body.light-theme .duel-q-card {
    background: linear-gradient(180deg, #e0f2fe 0%, #f8fafc 100%);
  }
  body.light-theme .mobile-bottom-nav {
    background: rgba(255, 255, 255, 0.96);
    border-top-color: #cbd5e1;
  }
  body.light-theme .ob-overlay {
    background: #f1f5f9;
  }
  body.light-theme .ob-back-circle {
    background: #ffffff;
    border-color: #cbd5e1;
    color: #0f172a;
  }
  body.light-theme .ob-bar {
    background: #cbd5e1;
  }
  body.light-theme .ob-bar.active {
    background: #facc15 !important;
  }
  body.light-theme .ob-choice-card,
  body.light-theme .ob-pill-btn,
  body.light-theme .ob-radio-box,
  body.light-theme #onboardingOverlay div[style*="background:#111625"] {
    background: #ffffff !important;
    border-color: #cbd5e1 !important;
    color: #0f172a !important;
  }
  body.light-theme #onboardingOverlay div[style*="color:#e2e8f0"] {
    color: #1e293b !important;
  }
  body.light-theme .ob-pill-btn.active {
    background: #facc15 !important;
    border-color: #eab308 !important;
    color: #140e00 !important;
  }
  body.light-theme .ob-radio-box.active {
    border-color: #eab308 !important;
    background: #fefce8 !important;
  }
/* RESPONSIVE MOBILE BREAKPOINT */
@media (max-width: 768px) {
body { padding-bottom: 78px; }
header { padding: 10px 14px; }
.desktop-nav { display: none; }
.hero-title { font-size: 27px; }
.hero-sub { font-size: 13px; }
.mobile-home-stack { display: flex; flex-direction: column; }
.sage-strip-card { order: -2; margin-bottom: 12px; padding: 10px 12px; }
.avatar-picker { gap: 6px; }
.avatar-opt { flex-direction: column; text-align: center; padding: 8px 4px; gap: 4px; }
.avatar-opt img { width: 42px; height: 42px; }
.avatar-role { display: none; }
.mobile-arena-tabs { display: flex; order: -1; }
.dual-arena-grid { grid-template-columns: 1fr; }
.mobile-hide-card { display: none !important; }
.mobile-bottom-nav { display: flex; }
.audio-popover {
top: auto;
bottom: 0;
left: 0;
right: 0;
width: 100%;
border-radius: 22px 22px 0 0;
padding: 18px 18px 28px;
}
}
  /* FULL-BLEED INTRO SPLASH (DESKTOP & PHONE MOCKUP MATCH) */
  #introOverlay {
    position: fixed;
    inset: 0;
    background: #060913;
    z-index: 99999;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: space-between;
    padding: 36px 20px 28px;
    text-align: center;
    overflow: hidden;
  }
  .intro-art-bg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center 48%;
    opacity: 0.92;
    pointer-events: none;
  }
  .intro-vignette {
    position: absolute;
    inset: 0;
    background: linear-gradient(
      180deg,
      rgba(6, 9, 19, 0.88) 0%,
      rgba(6, 9, 19, 0.25) 34%,
      rgba(6, 9, 19, 0.22) 66%,
      rgba(6, 9, 19, 0.94) 100%
    );
    pointer-events: none;
  }
  .intro-top-head {
    position: relative;
    z-index: 2;
    margin-top: 6px;
  }
  .intro-logo-title {
    font-size: 56px;
    font-weight: 900;
    letter-spacing: 2px;
    line-height: 1;
    margin: 0;
    text-transform: uppercase;
  }
  .intro-logo-gold {
    color: #facc15;
    text-shadow: 0 0 28px rgba(250, 204, 21, 0.45);
  }
  .intro-logo-silver {
    color: #e2e8f0;
    text-shadow: 0 0 24px rgba(148, 163, 184, 0.35);
  }
  .intro-tagline {
    margin-top: 12px;
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 3.5px;
    color: #cbd5e1;
    text-transform: uppercase;
  }
  .intro-bottom-dock {
    position: relative;
    z-index: 2;
    width: 100%;
    max-width: 420px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
  }
  .intro-phone-pills {
    display: none;
    flex-wrap: wrap;
    justify-content: center;
    gap: 8px;
    margin-bottom: 4px;
  }
  .intro-mini-pill {
    background: rgba(15, 23, 42, 0.82);
    border: 1px solid rgba(148, 163, 184, 0.28);
    backdrop-filter: blur(8px);
    color: #e2e8f0;
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }
  .intro-cta-frame {
    padding: 6px;
    border-radius: 20px;
    border: 1.5px solid rgba(250, 204, 21, 0.38);
    background: rgba(250, 204, 21, 0.05);
    width: 100%;
    max-width: 310px;
  }
  .intro-cta-btn {
    width: 100%;
    padding: 15px 20px;
    border: none;
    border-radius: 14px;
    background: linear-gradient(135deg, #eab308, #facc15);
    color: #140e00;
    font-size: 15px;
    font-weight: 900;
    letter-spacing: 1px;
    cursor: pointer;
    box-shadow: 0 8px 26px rgba(250, 204, 21, 0.42);
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    transition: transform 0.15s;
  }
  .intro-cta-btn:hover { transform: scale(1.02); }
  .intro-sub-row {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 16px;
    font-size: 12px;
    color: #94a3b8;
    font-weight: 600;
  }
  @media (max-width: 768px) {
    #introOverlay { padding: 34px 18px 26px; }
    .intro-logo-title { font-size: 36px; letter-spacing: 1.2px; }
    .intro-tagline { font-size: 11px; letter-spacing: 2.2px; margin-top: 8px; }
    .intro-art-bg { object-fit: contain; object-position: center 42%; }
    .intro-phone-pills { display: flex; }
    .intro-desktop-only { display: none; }
    .intro-cta-frame { max-width: 100%; }
  }
.modal-bg { position:fixed; inset:0; background:rgba(0,0,0,0.8); z-index:10000; display:flex; align-items:center; justify-content:center; padding:16px; }
.modal-box { background:var(--card); border:1px solid #334155; border-radius:16px; max-width:520px; width:100%; max-height:85vh; overflow-y:auto; padding:18px; }
.victory-poster { background:radial-gradient(circle at top,#1e293b 0%,#090d16 85%); border:2px solid var(--gold); border-radius:18px; padding:20px 16px; text-align:center; box-shadow:0 0 30px rgba(250,204,21,0.25); margin-bottom:14px; }
.victory-trophy { font-size:52px; line-height:1.1; margin-bottom:6px; }
.victory-title { font-size:13px; font-weight:800; letter-spacing:2px; color:var(--accent); text-transform:uppercase; }
.victory-winner { font-size:28px; font-weight:900; color:var(--gold); margin:6px 0; }
.victory-score-pill { display:inline-block; background:rgba(34,197,94,0.15); border:1px solid var(--green); color:var(--green); font-weight:900; font-size:16px; padding:6px 16px; border-radius:999px; margin:6px 0 12px; }
.victory-share-box { background:#0b1120; border:1px solid #334155; border-radius:12px; padding:10px; text-align:left; margin-top:10px; }
@keyframes sageWinBounce { 0%, 100% { transform: translateY(0) scale(1); } 50% { transform: translateY(-5px) scale(1.08); } }
@keyframes sageLoseShake { 0%, 100% { transform: translateX(0); } 25% { transform: translateX(-3px) rotate(-3deg); } 75% { transform: translateX(3px) rotate(3deg); } }
.mini-avatar { width: 32px; height: 32px; border-radius: 50%; vertical-align: middle; margin-right: 8px; border: 2px solid var(--accent); background: #0f172a; transition: 0.2s; }
.av-winning { border-color: var(--gold) !important; box-shadow: 0 0 14px rgba(250,204,21,0.65); animation: sageWinBounce 1.1s infinite ease-in-out; }
.av-losing { border-color: var(--red) !important; box-shadow: 0 0 10px rgba(239,68,68,0.45); animation: sageLoseShake 1.4s infinite ease-in-out; }
.bot-hud-av { width: 44px; height: 44px; border-radius: 50%; border: 2px solid var(--accent); display: block; margin: 0 auto 4px; background: #0f172a; }
.victory-avatar { width: 96px; height: 96px; border-radius: 50%; border: 3px solid var(--gold); box-shadow: 0 0 28px rgba(250,204,21,0.6); margin: 0 auto 8px; display: block; background: #0f172a; animation: sageWinBounce 1.2s infinite ease-in-out; }
</style>
</head>
<body>
<div id="introOverlay" onclick="closeIntroNow()">
  <img class="intro-art-bg" src="/double_sage_battle_2.jpg" alt="Double Sage Clash" onerror="if(!this.dataset.tried){this.dataset.tried='1';this.src='/double_sage_battle.jpg';}else{this.style.display='none';}">
  <div class="intro-vignette"></div>

  <div class="intro-top-head">
    <h1 class="intro-logo-title"><span class="intro-logo-gold">DOUBLE</span> <span class="intro-logo-silver">SAGE</span></h1>
    <div class="intro-tagline">OUTSMART. OUTGUESS. OUTSCORE.</div>
  </div>

  <div class="intro-bottom-dock">
    <div class="intro-phone-pills">
      <span class="intro-mini-pill">🕒 Beat the clock</span>
      <span class="intro-mini-pill">👥 1v1 or up to 10</span>
      <span class="intro-mini-pill">Aa Trivia &amp; spelling</span>
    </div>

    <div class="intro-cta-frame">
      <button type="button" class="intro-cta-btn" onclick="closeIntroNow()">⚔️ TAP TO ENTER ARENA</button>
    </div>

    <div class="intro-sub-row">
      <span>🔊 Tap to start with sound</span>
      <span class="intro-desktop-only">Free to play · No sign-up</span>
    </div>
  </div>
</div>
<script>
  (function() {
    window.closeIntroNow = function() {
      var ov = document.getElementById('introOverlay');
      if (ov && ov.style.display !== 'none') {
        ov.style.display = 'none';
        if (typeof window.maybeOpenFirstVisitOnboarding === 'function') {
          window.maybeOpenFirstVisitOnboarding();
        }
        if (window.startThemeAudio) {
          window.startThemeAudio();
        } else {
          var bg = document.getElementById('bgMusic');
          if (bg) bg.play().catch(function() {});
        }
      }
    };
    setTimeout(window.closeIntroNow, 2800);

    window.switchMobileArena = function(mode) {
      var soloCard = document.getElementById('soloWizardCard');
      var multiCard = document.getElementById('multiWizardCard');
      var tabSolo = document.getElementById('mTabSolo');
      var tabMulti = document.getElementById('mTabMulti');
      if (mode === 'multi') {
        if (soloCard) soloCard.classList.add('mobile-hide-card');
        if (multiCard) { multiCard.classList.remove('hidden'); multiCard.classList.remove('mobile-hide-card'); }
        if (tabSolo) tabSolo.className = 'm-arena-tab';
        if (tabMulti) tabMulti.className = 'm-arena-tab active-multi';
      } else {
        if (multiCard) multiCard.classList.add('mobile-hide-card');
        if (soloCard) { soloCard.classList.remove('hidden'); soloCard.classList.remove('mobile-hide-card'); }
        if (tabSolo) tabSolo.className = 'm-arena-tab active-solo';
        if (tabMulti) tabMulti.className = 'm-arena-tab';
      }
    };
  })();
</script>

<audio id="bgMusic" src="/theme.mp3" loop preload="metadata"></audio>

<header>
  <div class="brand">⚔️ <span>DOUBLE SAGE</span></div>
  <nav class="desktop-nav">
    <button class="nav-pill active" type="button" onclick="window.scrollTo({top:0,behavior:'smooth'})">Play</button>
    <button class="nav-pill" type="button" onclick="openQBModal()">Question Packs</button>
    <button class="nav-pill" type="button" onclick="toggleCreatorBar()">Tournaments</button>
    <button class="nav-pill" type="button" onclick="openHowToPlay()">How to play</button>
    <button class="nav-pill" type="button" style="color:var(--gold);" onclick="openOnboardingWizard(true)">🧭 Guide</button>
  </nav>
  <div style="display:flex;align-items:center;gap:8px;">
    <button class="pill" id="pwaInstallBtn" type="button" style="border-color:rgba(56,189,248,0.45);color:var(--accent);" onclick="triggerPwaInstall()">📲 Install</button>
    <button class="sound-icon-btn" id="themeToggleBtn" type="button" title="Switch Light / Dark Mode" onclick="var isL=document.body.classList.toggle('light-theme'); localStorage.setItem('ds_theme_mode', isL?'light':'dark'); this.textContent=isL?'🌙':'☀️';">☀️</button>
    <button class="sound-icon-btn" id="musicQuickIcon" type="button" title="Sound Settings" onclick="toggleAudioBar()">🔊</button>
  </div>
</header>

<div id="audioDrawer" class="audio-popover hidden">
  <div class="sound-sheet-head">SOUND</div>

  <div class="sound-row">
    <div class="sound-row-info">
      <span class="sound-row-title">Music</span>
      <span class="sound-row-sub">Theme song in the arena</span>
    </div>
    <button id="btnToggleMusic" class="sage-switch on" type="button" aria-label="Toggle Music" onclick="toggleAudioChannel('music')"></button>
  </div>

  <div class="sound-row">
    <div class="sound-row-info">
      <span class="sound-row-title">Game sounds</span>
      <span class="sound-row-sub">Correct, wrong and timer cues</span>
    </div>
    <button id="btnToggleSfx" class="sage-switch on" type="button" aria-label="Toggle Game Sounds" onclick="toggleAudioChannel('sfx')"></button>
  </div>

  <div class="sound-row">
    <div class="sound-row-info">
      <span class="sound-row-title">Voice</span>
      <span class="sound-row-sub">Reads words and questions aloud</span>
    </div>
    <button id="btnToggleVoice" class="sage-switch on" type="button" aria-label="Toggle Voice" onclick="toggleAudioChannel('voice')"></button>
  </div>

  <div class="sound-divider"></div>

  <div class="sound-vol-head">
    <span>VOLUME</span>
    <span id="masterVolumeLabel">70%</span>
  </div>
  <input id="masterVolumeSlider" class="sage-vol-range" type="range" min="0" max="100" value="70" oninput="setMasterVolume(this.value); this.style.background='linear-gradient(90deg,#38bdf8 0%,#facc15 '+this.value+'%,#1e293b '+this.value+'%)';">

  <div class="sound-btn-grid">
    <label class="sound-action-btn">
      <span>📁</span> <span>Load song</span>
      <input type="file" id="songUploadInput" accept="audio/*" style="display:none" onchange="handleSongUpload(this)">
    </label>
    <button class="sound-action-btn" id="resetThemeBtn" type="button" onclick="resetDefaultTheme()">
      <span>↻</span> <span>Default</span>
    </button>
  </div>
</div>
<div class="container">
  <div id="homeView" class="mobile-home-stack">
    <div id="rejoinBanner" class="card hidden" style="border:1px solid var(--green);background:#0d1f17;">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
        <div>
          <div style="font-weight:900;color:var(--green);">🔄 Active Match Found!</div>
          <div id="rejoinBannerText" style="font-size:12px;color:#cbd5e1;">Room ----</div>
        </div>
        <div style="display:flex;gap:6px;">
          <button class="btn btn-green btn-sm" type="button" onclick="rejoinSavedRoom()">Rejoin Now</button>
          <button class="btn btn-dark btn-sm" type="button" onclick="clearSavedRoom()">Dismiss</button>
        </div>
      </div>
    </div>
    <!-- HERO BANNER -->
    <div class="hero-banner">
      <div class="hero-kicker"><span class="hero-kicker-dot"></span> FREE TO PLAY · NO SIGN-UP</div>
      <h1 class="hero-title">Two minds. <span>One crown.</span></h1>
      <p class="hero-sub">Real-time trivia &amp; spelling battles—jump into a 1-tap solo duel against Sage Bot or host live rooms of up to 10 friends.</p>
    </div>

    <!-- MOBILE SEGMENTED SWITCHER -->
    <div class="mobile-arena-tabs">
      <button id="mTabSolo" class="m-arena-tab active-solo" type="button" onclick="switchMobileArena('solo')">Solo vs Bot</button>
      <button id="mTabMulti" class="m-arena-tab" type="button" onclick="switchMobileArena('multi')">With friends</button>
    </div>

    <!-- SIDE-BY-SIDE DUAL ARENA CARDS -->
    <div class="dual-arena-grid">
      <!-- LEFT CARD: PRIMARY 1-TAP SOLO DUEL -->
      <div id="soloWizardCard" class="card arena-card-solo">
        <div>
          <div class="arena-card-head">
            <h2 class="arena-card-title" style="color:var(--accent);">Duel Sage Bot</h2>
            <span class="arena-tag-solo">1-Tap Start</span>
          </div>
          <div class="tab-bar">
            <button id="soloCatTrivia" class="tab-btn active" type="button" onclick="setSoloCategory('trivia')">🧠 Trivia</button>
            <button id="soloCatSpell" class="tab-btn" type="button" onclick="setSoloCategory('spelling')">🐝 Spelling Bee</button>
          </div>

          <button class="primary-play-cta" type="button" onclick="startBotMatch()">▶ Start Solo Duel</button>

          <button class="customize-toggle-btn" type="button" onclick="var d=document.getElementById('soloSettingsDrawer'); d.classList.toggle('hidden'); this.textContent = d.classList.contains('hidden') ? '⚙️ Customize pack, difficulty & rounds ▾' : '⚙️ Hide match settings ▴';">
            ⚙️ Customize pack, difficulty &amp; rounds ▾
          </button>

          <div id="soloSettingsDrawer" class="settings-drawer hidden">
            <label style="margin-top:0;">Your Name (Optional)</label>
            <input id="soloNameInput" placeholder="Enter your name or leave blank for YOU" maxlength="24" oninput="syncPlayerName(this.value)">
            <label>Question / Word Pack</label>
            <select id="botPackSelect"></select>
            <div class="row">
              <div>
                <label>Bot Level</label>
                <select id="botDiffSelect">
                  <option value="rookie">Rookie</option>
                  <option value="pro" selected>Pro</option>
                  <option value="grandmaster">Grandmaster</option>
                </select>
              </div>
              <div>
                <label>Rounds</label>
                <select id="botRoundsSelect">
                  <option value="2">2 rounds</option>
                  <option value="4">4 rounds</option>
                  <option value="6" selected>6 rounds</option>
                  <option value="8">8 rounds</option>
                  <option value="10">10 rounds</option>
                  <option value="12">12 rounds</option>
                  <option value="14">14 rounds</option>
                  <option value="16">16 rounds</option>
                  <option value="18">18 rounds</option>
                  <option value="20">20 rounds</option>
                </select>
              </div>
            </div>
          </div>
        </div>

        <div class="boss-notice-pill" style="margin-top:12px;">
        <span>👹 <b>Boss round: Pilitus</b> · 25s blitz</span>
          <button class="pill" type="button" style="border-color:#ef4444;color:#fca5a5;padding:4px 10px;" onclick="openPilitusArena()">Enter</button>
        </div>
      </div>

      <!-- RIGHT CARD: SECONDARY PLAY WITH FRIENDS -->
      <div id="multiWizardCard" class="card arena-card-multi mobile-hide-card">
        <div>
          <div class="arena-card-head">
            <h2 class="arena-card-title" style="color:var(--gold);">Play with friends</h2>
            <span class="arena-tag-multi">2–10 Players</span>
          </div>
          <div class="tab-bar">
            <button id="mpCatTrivia" class="tab-btn active" type="button" onclick="setMpCategory('trivia')">🧠 Trivia</button>
            <button id="mpCatSpell" class="tab-btn" type="button" onclick="setMpCategory('spelling')">🐝 Spelling Bee</button>
          </div>
          <label>Your Name</label>
          <input id="hostNameInput" placeholder="Enter your name" maxlength="24" oninput="syncPlayerName(this.value)">
          <label>Format</label>
          <div class="tab-bar">
            <button id="mpFmtStandard" class="tab-btn active" type="button" onclick="setMpFormat('standard')">Head to head</button>
            <button id="mpFmtUmpire" class="tab-btn" type="button" onclick="setMpFormat('umpire')">Umpire (up to 10)</button>
          </div>

          <button class="customize-toggle-btn" type="button" onclick="var d=document.getElementById('mpSettingsDrawer'); d.classList.toggle('hidden'); this.textContent = d.classList.contains('hidden') ? '⚙️ Room rounds & timer (6 rounds · 30s) ▾' : '⚙️ Hide room settings ▴';">
            ⚙️ Room rounds &amp; timer (6 rounds · 30s) ▾
          </button>

          <div id="mpSettingsDrawer" class="settings-drawer hidden">
            <div class="row">
              <div>
                <label style="margin-top:0;">Rounds</label>
                <select id="roundsInput">
                  <option value="2">2 rounds</option>
                  <option value="4">4 rounds</option>
                  <option value="6" selected>6 rounds</option>
                  <option value="8">8 rounds</option>
                  <option value="10">10 rounds</option>
                  <option value="12">12 rounds</option>
                  <option value="14">14 rounds</option>
                  <option value="16">16 rounds</option>
                  <option value="18">18 rounds</option>
                  <option value="20">20 rounds</option>
                </select>
              </div>
              <div>
                <label style="margin-top:0;">Seconds / Round</label>
                <input id="timerInput" type="number" value="30" min="10" max="120">
              </div>
            </div>
          </div>

          <button class="btn btn-dark" style="border:1.5px solid rgba(250,204,21,0.45);color:var(--gold);margin-top:12px;" type="button" onclick="createRoomWizard()">+ Create room</button>
        </div>

        <div class="inline-join-strip">
          <div class="inline-join-row">
            <input id="joinCodeInput" placeholder="A B C D" maxlength="4" style="max-width:130px;">
            <button class="btn btn-dark btn-sm" type="button" style="flex:1;padding:11px;font-weight:800;" onclick="joinRoomFromHome()">Join room</button>
          </div>
        </div>
      </div>
    </div>

    <!-- PICK YOUR SAGE CHARACTER STRIP -->
    <div class="sage-strip-card">
      <div class="sage-strip-top">
        <span>PICK YOUR SAGE</span>
        <span class="sage-strip-count">300+ built-in questions</span>
      </div>
      <div class="avatar-picker">
        <button type="button" class="avatar-opt selected" data-av="white_man" onclick="pickSageAvatar('white_man')">
          <img data-av-img="white_man" alt="The Scholar">
          <div class="avatar-meta"><span class="avatar-name">The Scholar</span><span class="avatar-role">Steady strategist</span></div>
        </button>
        <button type="button" class="avatar-opt" data-av="white_woman" onclick="pickSageAvatar('white_woman')">
          <img data-av-img="white_woman" alt="The Strategist">
          <div class="avatar-meta"><span class="avatar-name">The Strategist</span><span class="avatar-role">Sharp analyst</span></div>
        </button>
        <button type="button" class="avatar-opt" data-av="black_man" onclick="pickSageAvatar('black_man')">
          <img data-av-img="black_man" alt="The Speedster">
          <div class="avatar-meta"><span class="avatar-name">The Speedster</span><span class="avatar-role">Quick reflexes</span></div>
        </button>
        <button type="button" class="avatar-opt" data-av="black_woman" onclick="pickSageAvatar('black_woman')">
          <img data-av-img="black_woman" alt="The Wordsmith">
          <div class="avatar-meta"><span class="avatar-name">The Wordsmith</span><span class="avatar-role">Spelling ace</span></div>
        </button>
      </div>
    </div>
        <footer style="margin-top:20px;padding:16px 18px;background:#090e1a;border:1px solid var(--border);border-radius:16px;text-align:center;font-size:12px;color:var(--muted);line-height:1.55;">
      <strong style="color:var(--text);">Double Sage</strong> is a free online multiplayer trivia and spelling bee game. Duel <strong style="color:var(--accent);">Sage Bot</strong> solo across 300+ built-in questions, import custom study packs, or host live rooms of up to 10 players with friends and weekly tournaments.
    </footer>
    <!-- TOURNAMENTS POP-UP MODAL (ALL 7 UPGRADES) -->
    <div id="creatorHubCard" class="modal-bg hidden" onclick="if(event.target===this)toggleCreatorBar()">
      <div class="tourney-hub-wrap" style="max-width:980px;width:100%;max-height:90vh;overflow-y:auto;margin-top:0;">
        <div class="tourney-top-bar">
          <div>
            <h2 class="tourney-title">Tournaments</h2>
            <p class="tourney-sub">Free weekly events. Climb the board, claim the crown.</p>
          </div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <div class="tourney-tabs">
              <button id="tTabEvents" class="tourney-tab-btn active" type="button" onclick="switchTourneyTab('events')">Tournaments</button>
              <button id="tTabSupport" class="tourney-tab-btn" type="button" onclick="switchTourneyTab('support')">Support the game</button>
            </div>
            <button class="pill" type="button" onclick="toggleCreatorBar()">✕ Close</button>
          </div>
        </div>

        <!-- TAB 1: TOURNAMENTS -->
        <div id="tourneyPanelEvents" class="tourney-main-grid">
          <div>
            <!-- FEATURED WEEKEND SHOWDOWN -->
            <div class="tourney-featured-card">
              <div class="tourney-kicker">FEATURED · LIVE UMPIRE SHOWDOWN</div>
              <h3 class="tourney-feat-title">Daily Showdown</h3>
              <div class="tourney-chips">
                <span class="tourney-chip">💡 Trivia</span>
                <span class="tourney-chip">👥 Live Umpire + 20 Pass Codes</span>
                <span class="tourney-chip">🕒 10 rounds · 30s each</span>
                <span class="tourney-chip" style="color:var(--green);border-color:rgba(34,197,94,0.4);">🟢 Open 24/7</span>
              </div>
              <div class="tourney-metrics-3">
                <div class="tourney-metric-box">
                  <div class="tourney-metric-lbl">REWARD</div>
                  <div class="tourney-metric-val" style="color:var(--gold);font-size:14px;line-height:1.25;">Weekly Crown (Sponsored Cash Soon)</div>
                </div>
                <div class="tourney-metric-box">
                  <div class="tourney-metric-lbl">ENTRY</div>
                  <div class="tourney-metric-val" style="color:var(--green);">Free</div>
                </div>
                <div class="tourney-metric-box">
                  <div class="tourney-metric-lbl">PLAYERS</div>
                  <div id="featTourneyZeroMsg" style="font-size:13px;font-weight:900;color:var(--accent);margin-top:4px;line-height:1.25;">Be the first to register!</div>
                  <div id="featTourneyCounterWrap" class="tourney-metric-val hidden"><span id="featTourneyCount">0</span> <span style="font-size:13px;color:var(--muted);">/ 20</span></div>
                  <div class="tourney-prog-track"><div id="featTourneyBar" class="tourney-prog-fill" style="width:0%;"></div></div>
                </div>
              </div>
              <div class="tourney-feat-footer">
                <div class="tourney-countdown">
                  <span style="background:rgba(34,197,94,0.14);border:1px solid rgba(34,197,94,0.45);color:var(--green);padding:6px 12px;border-radius:999px;font-size:12px;font-weight:900;letter-spacing:0.6px;">● AVAILABLE 24/7 · NO COUNTDOWN</span>
                </div>

                <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
                  <button class="btn btn-dark btn-sm" type="button" onclick="openTourneyRules('showdown')">View rules</button>
                  <button id="btnEnterFeatTourney" class="btn btn-gold btn-sm" type="button" style="padding:10px 18px;font-size:13px;" onclick="enterFreeTournament('Daily Showdown', 'Open 24/7', true)">Enter for Free</button>
                </div>
              </div>
            </div>

                       <!-- ALWAYS-OPEN 24/7 SAGE BOT UMPIRE EVENTS -->
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;flex-wrap:wrap;gap:6px;">
              <span style="font-size:11px;font-weight:900;letter-spacing:1.2px;color:var(--muted);text-transform:uppercase;">SAGE BOT UMPIRE EVENTS · FREE &amp; OPEN 24/7</span>
              <button class="pill" type="button" style="font-size:11px;padding:3px 9px;" onclick="openTourneyRules('daily')">📖 Event Rules</button>
            </div>
            <div class="tourney-more-grid">
              <div class="tourney-mini-card">
                <div>
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                    <span style="font-size:16px;">🐝</span>
                    <span class="tourney-free-badge">OPEN 24/7</span>
                  </div>
                  <div style="font-size:15px;font-weight:800;color:var(--text);">Spelling Bee Sprint</div>
                  <div style="font-size:11px;color:var(--muted);margin:3px 0 8px;">Bot Umpire · Always Open</div>
                </div>
                <div style="display:flex;gap:6px;">
                  <button class="btn btn-gold btn-sm" type="button" style="flex:1;" onclick="startBotUmpireTourney('Spelling Bee Sprint', 'spelling')">⚔️ Play</button>
                  <button class="btn btn-dark btn-sm" type="button" onclick="openLiveSpectatorPicker('Spelling Bee Sprint')">👀 Watch</button>
                </div>
              </div>

              <div class="tourney-mini-card">
                <div>
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                    <span style="font-size:16px;">💡</span>
                    <span class="tourney-free-badge">OPEN 24/7</span>
                  </div>
                  <div style="font-size:15px;font-weight:800;color:var(--text);">Naija Culture Night</div>
                  <div style="font-size:11px;color:var(--muted);margin:3px 0 8px;">Bot Umpire · Always Open</div>
                </div>
                <div style="display:flex;gap:6px;">
                  <button class="btn btn-gold btn-sm" type="button" style="flex:1;" onclick="startBotUmpireTourney('Naija Culture Night', 'naija')">⚔️ Play</button>
                  <button class="btn btn-dark btn-sm" type="button" onclick="openLiveSpectatorPicker('Naija Culture Night')">👀 Watch</button>
                </div>
              </div>

              <div class="tourney-mini-card">
                <div>
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                    <span style="font-size:16px;">⚽</span>
                    <span class="tourney-free-badge">OPEN 24/7</span>
                  </div>
                  <div style="font-size:15px;font-weight:800;color:var(--text);">Football Frenzy</div>
                  <div style="font-size:11px;color:var(--muted);margin:3px 0 8px;">Bot Umpire · Always Open</div>
                </div>
                <div style="display:flex;gap:6px;">
                  <button class="btn btn-gold btn-sm" type="button" style="flex:1;" onclick="startBotUmpireTourney('Football Frenzy', 'football')">⚔️ Play</button>
                  <button class="btn btn-dark btn-sm" type="button" onclick="openLiveSpectatorPicker('Football Frenzy')">👀 Watch</button>
                </div>
              </div>
            </div>
          </div>

          <!-- RIGHT SIDEBAR: REAL WEEKLY LEADERBOARD + YOUR ENTRIES -->
          <div class="tourney-side-col">
            <div class="qb-side-panel">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                <span class="qb-side-label" style="margin:0;">WEEKLY LEADERBOARD</span>
                <button class="pill" type="button" style="padding:2px 8px;font-size:10px;" onclick="refreshWeeklyLeaderboard()">↻</button>
              </div>
              <div id="weeklyLeaderboardList">
                <div style="font-size:12px;color:var(--muted);">Play any Sage Bot Umpire tournament event to put your name on the live board!</div>
              </div>
            </div>

            <div class="qb-side-panel">
              <div class="qb-side-label">YOUR ENTRIES</div>
              <div id="myTourneyEntriesList" class="tourney-entries-empty">
                No entries yet. Claim a free pass for Daily Showdown or jump into a daily Sage Bot Umpire event.
              </div>
            </div>
          </div>
        </div>
        <!-- TAB 2: SUPPORT THE GAME (DIRECT WHATSAPP LINKS: +2349139157890) -->
        <div id="tourneyPanelSupport" class="hidden" style="background:#101726;border:1px solid #1e293b;border-radius:18px;padding:20px;">
          <h3 style="color:var(--gold);margin:0 0 6px;">💛 Support &amp; Partner With Double Sage</h3>
          <p style="font-size:13px;color:var(--muted);margin:0 0 16px;">Have an idea to make Double Sage even better, or want to sponsor a future cash prize tournament for the community? Message the creator directly on WhatsApp:</p>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;">
            <a href="https://wa.me:" target="_blank" rel="noopener" style="text-decoration:none;background:#070b14;border:1.5px solid rgba(56,189,248,0.45);border-radius:16px;padding:16px;display:flex;flex-direction:column;justify-content:space-between;">
              <div>
                <div style="font-size:24px;margin-bottom:6px;">💬</div>
                <div style="font-size:16px;font-weight:900;color:var(--accent);">WhatsApp Link for Suggestion</div>
                <div style="font-size:12px;color:var(--muted);margin-top:4px;line-height:1.45;">Share feedback, new question ideas, or bug reports directly (+234 913 915 7890).</div>
              </div>
              <div style="margin-top:12px;font-size:12px;font-weight:800;color:var(--accent);">Message on WhatsApp →</div>
            </a>

            <a href="https://wa.me:" target="_blank" rel="noopener" style="text-decoration:none;background:#070b14;border:1.5px solid rgba(250,204,21,0.45);border-radius:16px;padding:16px;display:flex;flex-direction:column;justify-content:space-between;">
              <div>
                <div style="font-size:24px;margin-bottom:6px;">🤝</div>
                <div style="font-size:16px;font-weight:900;color:var(--gold);">WhatsApp Link to Sponsor a Tournament</div>
                <div style="font-size:12px;color:var(--muted);margin-top:4px;line-height:1.45;">Sponsor a branded weekend cash or airtime showdown for Double Sage players.</div>
              </div>
              <div style="margin-top:12px;font-size:12px;font-weight:800;color:var(--gold);">Sponsor via WhatsApp →</div>
            </a>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- MULTIPLAYER ROOM ARENA -->
  <div id="roomView" class="gameplay-narrow hidden">
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
        <div>
          <span class="badge" id="roomCodeBadge" style="color:var(--gold);">ROOM: ----</span>
          <span class="badge" id="roomModeBadge">STANDARD MODE</span>
          <span class="badge" id="roundBadge">Round 1/6</span>
        </div>
        <button class="pill" type="button" style="border-color:var(--red);color:#fca5a5;" onclick="confirmLeaveRoom()">🚪 Leave</button>
      </div>
      <div id="scoreboardArea"></div>
    </div>

    <!-- LOBBY PHASE -->
    <div id="lobbyPhase" class="card hidden" style="text-align:center;">
      <h3 style="color:var(--gold);">⏳ Waiting in Lobby</h3>
      <p style="font-size:13px;color:var(--muted);">Share the 4-letter Room Code or invite link with friends to join.</p>
      <button class="btn btn-dark btn-sm" type="button" onclick="copyInviteLink()">📋 Copy Invite Link</button>
      <button id="startMatchBtn" class="btn btn-gold hidden" type="button" onclick="startMatch()">🚀 Start Match</button>
    </div>

    <!-- ASKING PHASE -->
    <div id="askingPhase" class="card hidden">
      <div id="askerControls" class="hidden">
        <h3 id="askerTitle" style="color:var(--gold);">✍️ Your Turn to Set a Question</h3>
        <div class="row" style="margin-bottom:8px;">
          <select id="livePackSelect" onchange="syncLivePack()"></select>
          <select id="qbQuickSelect" onchange="pickFromQB()"></select>
        </div>
        <button class="btn btn-gold btn-sm" type="button" style="margin-bottom:8px;" onclick="autoPickNextQuestion(false)">🎲 Auto-Pick Next</button>
        <label>Question / Word</label>
        <input id="liveQuestionInput" placeholder="Type question or pick from pack">
        <label>Secret Answer</label>
        <div class="row">
          <input id="liveAnswerInput" placeholder="Secret answer">
          <button class="btn btn-dark btn-sm" type="button" onclick="suggestAnswer('liveQuestionInput','liveAnswerInput','liveAiStatus')">✨ Suggest</button>
        </div>
        <div id="liveAiStatus" style="font-size:12px;color:var(--accent);margin-top:4px;"></div>
        <button class="btn btn-primary" type="button" onclick="sendQuestion()">📤 Send Question</button>
      </div>
      <div id="waitingAskerBox" class="hidden" style="text-align:center;padding:16px 0;">
        <h3 style="color:var(--accent);">⏳ Waiting for Question...</h3>
        <p style="font-size:13px;color:var(--muted);margin:0;">The Setter / Umpire is preparing this round's challenge.</p>
      </div>
    </div>

    <!-- ANSWERING PHASE -->
    <div id="answeringPhase" class="card hidden">
      <div class="timer-bar" id="countdownDisplay">⏱ 30s</div>
      <div style="font-size:18px;font-weight:900;margin-bottom:8px;" id="activeQuestionText"></div>
      <div class="hint-box" id="activeHintText"></div>
      <button id="mpReplayWordBtn" type="button" class="btn btn-dark btn-sm hidden" style="margin-bottom:10px;border-color:var(--accent);color:var(--accent);" onclick="replayMpAudio()">🔊 Hear Word Again</button>
      <div id="guesserInputBox">
        <div class="row">
          <input id="playerGuessInput" placeholder="Type or tap 🎤 to speak..." autocomplete="off" onkeydown="if(event.key==='Enter')submitGuess()">
          <button id="mpMicBtn" class="btn btn-dark btn-sm" type="button" onclick="startVoiceAnswer('mp')">🎤</button>
        </div>
        <button class="btn btn-gold" type="button" onclick="submitGuess()">✅ Submit Answer</button>
      </div>
      <div id="submittedWaitBox" class="hidden" style="text-align:center;padding:12px 0;"></div>
    </div>

    <!-- REVIEW PHASE -->
    <div id="reviewPhase" class="card hidden">
      <h3>📊 Round Summary</h3>
      <div style="background:#080d18;padding:10px;border-radius:10px;margin-bottom:10px;border:1px solid #1e293b;">
        <div style="font-size:11px;color:var(--muted);">CORRECT ANSWER</div>
        <div style="font-size:18px;font-weight:900;color:var(--green);" id="revealAnswerText"></div>
      </div>
      <div id="submissionsList"></div>
      <div id="contestArea" class="hidden" style="margin-top:10px;">
        <button id="contestBtn" class="btn btn-red hidden" type="button" onclick="contestRuling()">⚖️ Contest Ruling</button>
        <div id="setterApprovalBox" class="hidden" style="background:#1e293b;padding:10px;border-radius:10px;">
          <div style="font-size:13px;font-weight:800;margin-bottom:8px;">⚖️ Guesser contested your ruling! Accept their answer?</div>
          <div class="row">
            <button class="btn btn-green btn-sm" type="button" onclick="resolveContest(true)">✅ Accept (+5 Guesser)</button>
            <button class="btn btn-red btn-sm" type="button" onclick="resolveContest(false)">❌ Reject</button>
          </div>
        </div>
      </div>
      <button id="nextRoundBtn" class="btn btn-primary hidden" type="button" onclick="nextRound()">➡️ Next Round</button>
    </div>

    <!-- GAMEOVER PHASE -->
    <div id="gameoverPhase" class="card hidden">
      <div id="mpVictoryPoster" class="victory-poster"></div>
      <h3 style="color:var(--gold);">🏆 Final Podium</h3>
      <div id="finalPodium"></div>
      <button id="mpRematchBtn" class="btn btn-green hidden" type="button" onclick="triggerMultiplayerRematch()">🔄 Play Rematch</button>
      <button class="btn btn-gold" type="button" onclick="finishAndGoHome()">🏠 Return to Home</button>
    </div>
  </div>

  <div class="duel-wide-wrap">
    <div id="botView" class="hidden">
      <!-- TOP DUEL BAR -->
      <div class="duel-topbar">
        <button class="duel-back-btn" type="button" title="Back to Home" onclick="exitBotMatch()">‹</button>
        <div class="duel-mode-pill">
          <span>⚔️ Solo vs <b style="color:var(--gold);">Sage Bot</b></span>
          <span>·</span>
          <span id="botDiffBadge" style="color:var(--accent);">PRO</span>
        </div>
        <button class="duel-back-btn" type="button" title="Hear Question Again" onclick="replayBotAudio()">🔊</button>
      </div>

      <!-- ROUND PROGRESS HEADER -->
      <div class="duel-round-header">
        <div class="duel-round-label" id="botRoundBadge">ROUND 1 OF 6</div>
        <div id="duelProgBars" class="duel-progress-bars">
          <div class="duel-prog-seg active"></div>
          <div class="duel-prog-seg"></div>
          <div class="duel-prog-seg"></div>
          <div class="duel-prog-seg"></div>
          <div class="duel-prog-seg"></div>
          <div class="duel-prog-seg"></div>
        </div>
      </div>

      <!-- PILITUS BOSS STAGE (SHOWN ONLY IN BOSS MODE) -->
      <div id="pilitusBossHud" class="hidden" style="background:#1c1917;border:1px solid #ef4444;border-radius:14px;padding:10px 12px;margin-bottom:12px;">
        <div style="display:flex;justify-content:space-between;font-size:12px;font-weight:900;color:#f87171;margin-bottom:4px;">
        <span>👹 BOSS PILITUS (25s BLITZ)</span>
          <span id="pilitusHpText">100% HP</span>
        </div>
            <div style="background:#0f172a;height:10px;border-radius:6px;overflow:hidden;border:1px solid #450a0a;">
          <div id="pilitusHpFill" style="width:100%;height:100%;background:linear-gradient(90deg,#dc2626,#facc15);transition:width 0.35s;"></div>
        </div>
      </div>

      <!-- 3-COLUMN DUEL ARENA -->
      <div class="duel-3col-grid">
        <!-- LEFT FIGHTER: YOU -->
        <div class="duel-fighter-card duel-fighter-you">
          <img id="botUserAvImg" class="duel-fighter-av" alt="You">
          <div class="duel-fighter-name">You</div>
          <div class="duel-fighter-sub">Player 1</div>
          <div id="botPlayerScore" class="duel-fighter-pts">0</div>
          <div class="duel-pts-cap">POINTS</div>
          <div class="duel-status-chip chip-you">✍️ Ready</div>
        </div>

        <!-- CENTER STAGE: CIRCULAR TIMER + QUESTION + ANSWER -->
        <div class="duel-center-col">
          <div class="duel-ring-wrap">
            <svg class="duel-ring-svg" viewBox="0 0 108 108">
              <circle class="duel-ring-bg" cx="54" cy="54" r="46"></circle>
              <circle id="duelTimerRingFg" class="duel-ring-fg" cx="54" cy="54" r="46"></circle>
            </svg>
            <div class="duel-ring-text">
              <span id="botTimerBar" class="duel-ring-sec">30</span>
              <span class="duel-ring-unit">SEC</span>
            </div>
          </div>

          <!-- ANSWERING PHASE -->
          <div id="botAnsweringBox" class="hidden" style="width:100%;">
                    <div class="duel-q-card">
              <div class="duel-q-kicker">ACTIVE CHALLENGE</div>
              <div id="botQuestionText" class="duel-q-text"></div>
              <div style="display:flex;justify-content:center;align-items:center;gap:8px;flex-wrap:wrap;">
                <div id="botHintText" class="duel-hint-pill"></div>
                <button id="botReplayWordBtn" type="button" class="pill" style="border-color:var(--accent);color:var(--accent);" onclick="replayBotAudio()">🔊 Hear Word Again</button>
              </div>
            </div>
            <div class="duel-input-bar">
              <input id="botUserGuessInput" class="duel-answer-inp" placeholder="Type or tap 🎤..." autocomplete="off" onkeydown="if(event.key==='Enter')submitBotUserGuess()">
              <button id="botMicBtn" class="btn btn-dark" type="button" title="Speak Answer" onclick="startVoiceAnswer('bot')" style="width:50px;margin:0;padding:13px;">🎤</button>
              <button class="duel-lock-btn" type="button" onclick="submitBotUserGuess()">Lock in →</button>
            </div>
            <div class="duel-sub-tip">Press Enter or tap 🎤 to speak · Faster answers score more</div>
          </div>

          <!-- ASKING PHASE -->
          <div id="botAskingBox" class="card hidden" style="width:100%;">
            <h3 style="color:var(--gold);">✍️ Challenge Sage Bot</h3>
            <button class="btn btn-gold btn-sm" type="button" style="margin-bottom:8px;" onclick="botAutoFillQuestion()">🎲 Auto-Pick From Pack</button>
            <label>Question for Sage Bot</label>
            <input id="botCustomQInput" placeholder="Type a question or tap Auto-Pick">
            <label>Secret Answer</label>
            <div class="row">
              <input id="botCustomAInput" placeholder="Type secret answer">
              <button class="btn btn-dark btn-sm" type="button" onclick="suggestAnswer('botCustomQInput','botCustomAInput','botAiSuggestStatus')">✨ Suggest</button>
            </div>
            <div id="botAiSuggestStatus" style="font-size:12px;color:var(--accent);margin-top:4px;"></div>
            <button class="btn btn-primary" type="button" onclick="sendQuestionToBot()">📤 Send Challenge</button>
          </div>

          <!-- THINKING PHASE -->
          <div id="botThinkingBox" class="card hidden" style="width:100%;text-align:center;">
            <h3 style="color:var(--accent);">🤖 Sage Bot is thinking...</h3>
            <p id="botThinkingHint" style="color:var(--muted);font-size:13px;"></p>
          </div>

          <!-- ROUND REVIEW PHASE -->
          <div id="botReviewBox" class="card hidden" style="width:100%;">
            <h3>📊 Round Summary</h3>
            <div id="botResultBanner" style="font-size:16px;font-weight:800;margin-bottom:8px;"></div>
            <div style="background:#080d18;padding:10px;border-radius:10px;margin-bottom:10px;border:1px solid #1e293b;">
              <div style="font-size:11px;color:var(--muted);">CORRECT ANSWER</div>
              <div style="font-size:18px;font-weight:900;color:var(--green);" id="botRevealAnswer"></div>
            </div>
            <button id="botContestBtn" class="btn btn-red hidden" type="button" onclick="contestBotRuling()">⚖️ Contest Ruling (My Answer Was Right!)</button>
            <button class="btn btn-primary" type="button" onclick="nextBotRound()">➡️ Next Round</button>
          </div>
          <!-- GAMEOVER PHASE -->
          <div id="botGameoverBox" class="hidden" style="width:100%;">
            <div id="botVictoryPoster" class="victory-poster"></div>
            <button class="btn btn-green" type="button" onclick="rematchCurrentArena()">🔄 Play Rematch</button>
            <button class="btn btn-gold" type="button" onclick="exitBotMatch()">🏠 Return to Home</button>
          </div>

          <!-- REVIEW MISSES SCREEN -->
          <div id="botReviewMissesBox" class="hidden" style="width:100%;text-align:center;">
            <h2 style="font-size:30px;font-weight:900;margin:0 0 4px;">Review misses</h2>
            <p id="reviewMissesSub" style="font-size:13px;color:var(--muted);margin:0;">Questions to learn. Get them right next time and the rematch is yours.</p>
            <div id="reviewMissesGrid" class="misses-grid"></div>
            <div style="display:flex;flex-wrap:wrap;justify-content:center;gap:10px;margin-top:8px;">
              <button id="btnPracticeMisses" class="duel-lock-btn" type="button" onclick="startPracticeMissesMatch()">Practice these →</button>
              <button class="btn btn-dark btn-sm" type="button" style="padding:12px 18px;" onclick="rematchCurrentArena()">Rematch</button>
              <button class="btn btn-dark btn-sm" type="button" style="padding:12px 18px;" onclick="exitBotMatch(true)">Home</button>
            </div>
            <div style="font-size:11px;color:var(--muted);margin-top:10px;">Practice mode has no bot and no timer pressure. Answers you get right are removed from the list.</div>
          </div>
          <div class="duel-boss-footer">👹 Boss round after round 6: Pilitus, 25-second blitz</div>
        </div>

        <!-- RIGHT FIGHTER: SAGE BOT -->
        <div class="duel-fighter-card duel-fighter-bot">
          <img id="botAiAvImg" class="duel-fighter-av" alt="Sage Bot">
          <div class="duel-fighter-name">Sage Bot</div>
          <div class="duel-fighter-sub">AI Challenger</div>
          <div id="botAiScore" class="duel-fighter-pts">0</div>
          <div class="duel-pts-cap">POINTS</div>
          <div class="duel-status-chip chip-bot">🤖 Ready</div>
        </div>
      </div>
    </div>
  </div>
</div>
<div id="howToPlayModal" class="modal-bg hidden" onclick="if(event.target===this)this.classList.add('hidden')">
  <div class="modal-box">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <h2 style="color:var(--gold);">📖 How to Play Double Sage</h2>
      <button class="pill" type="button" onclick="document.getElementById('howToPlayModal').classList.add('hidden')">✕</button>
    </div>
    <p style="font-size:14px;line-height:1.5;"><b>1. Standard Mode (Setter vs. Guesser):</b> Players take turns setting a secret question & answer. You get a smart hint showing word count, letter count, and digits (only when numbers exist). Match the answer before time runs out for <b>+5 pts</b>; miss and the Setter gets <b>+5 pts</b>. Think you were judged unfairly? Tap <b>⚖️ Contest</b> for Setter review!</p>
    <p style="font-size:14px;line-height:1.5;"><b>2. Simultaneous Umpire Mode (1–10 Players):</b> The Umpire is the organizer (<b>0 points</b>) who sets total rounds and asks <b>all players the exact same question at once</b>. Everyone who gets it right earns <b>+5 pts</b> with their speed recorded; if nobody gets it, <b>0 points</b> are awarded.</p>
    <p style="font-size:14px;line-height:1.5;"><b>3. 🤖 Sage Bot & Pro QB Studio:</b> Battle Sage Bot anytime using 300 built-in questions, import Excel/CSV sheets, or unlock Pro Packs in <b>📚 My QBs</b>!</p>
  </div>
</div>

<div id="qbModal" class="modal-bg hidden" onclick="if(event.target===this)this.classList.add('hidden')">
  <div class="qb-studio-box">
    <!-- TOP HEADER -->
    <div class="qb-studio-top">
      <div>
        <h2 class="qb-studio-title">Question <span>Packs</span></h2>
        <p class="qb-studio-sub">Build, import and manage the questions you play with.</p>
      </div>
      <div class="qb-top-controls">
        <button class="pill" type="button" style="border-color:rgba(250,204,21,0.4);color:var(--gold);" onclick="document.getElementById('qbModal').classList.add('hidden'); toggleCreatorBar();">🛒 Browse Pro Packs</button>
        <button class="pill" type="button" onclick="document.getElementById('qbModal').classList.add('hidden')">✕ Close</button>
      </div>
    </div>

    <!-- 2-COLUMN STUDIO WORKSPACE -->
    <div class="qb-workspace-grid">
      <!-- LEFT SIDEBAR: PACK SELECTOR + NEW PACK + MYSTERY QB BOX -->
      <div class="qb-sidebar">
        <div class="qb-side-panel">
          <div class="qb-side-label">YOUR PACKS</div>
          <select id="activePackSelect" onchange="switchActivePack(this.value)" style="margin-bottom:10px;font-weight:800;"></select>

          <div class="qb-side-label" style="margin-top:6px;">CREATE NEW PACK</div>
          <div class="row">
            <select id="newPackTypeSelect">
              <option value="trivia" selected>🧠 Trivia</option>
              <option value="spelling">🐝 Spelling</option>
            </select>
            <button class="btn btn-primary btn-sm" type="button" style="white-space:nowrap;" onclick="createNewPack()">+ New pack</button>
          </div>
          <div style="font-size:11px;color:var(--muted);margin-top:8px;line-height:1.35;">Select <b>🐝 Spelling</b> when creating a new pack so it appears in Spelling Bee Mode.</div>
        </div>

        <div class="qb-mystery-card" onclick="document.getElementById('qbModal').classList.add('hidden'); openPilitusArena();">
          <div style="width:36px;height:36px;border-radius:10px;background:rgba(167,139,250,0.2);display:flex;align-items:center;justify-content:center;font-size:18px;flex-shrink:0;">🎁</div>
          <div>
            <div style="font-size:13px;font-weight:800;color:var(--text);">Mystery QB Box</div>
            <div style="font-size:11px;color:#c4b5fd;">Open for a boss challenge</div>
          </div>
        </div>
      </div>

      <!-- RIGHT MAIN WORKSPACE -->
      <div class="qb-main-col">
        <!-- ACTIVE PACK EDITOR CARD -->
        <div class="qb-active-card">
          <div class="qb-active-head">
            <div style="display:flex;align-items:center;gap:8px;">
              <span style="font-size:18px;">📚</span>
              <div>
                <div style="font-size:15px;font-weight:900;color:var(--text);">Active Question Bank</div>
                <div style="font-size:11px;color:var(--green);font-weight:700;">Active for play</div>
              </div>
            </div>
            <div class="qb-pack-actions">
              <button class="qb-act-btn" type="button" onclick="renameActivePack()">✏️ Rename</button>
              <button class="qb-act-btn" type="button" onclick="exportActivePackCsv()">📥 Export CSV</button>
              <button class="qb-act-btn" type="button" onclick="clearCurrentPack()">🧹 Clear</button>
              <button class="qb-act-btn qb-act-del" type="button" onclick="deleteActivePack()">🗑 Delete</button>
            </div>
          </div>

          <!-- SEARCH & QUESTION LIST -->
          <div style="margin-bottom:10px;">
            <input id="qbSearchInput" placeholder="🔍 Search questions in this pack..." oninput="renderQB()">
          </div>
          <div id="qbListContainer" style="max-height:220px;overflow-y:auto;margin-bottom:12px;"></div>

          <!-- ADD QUESTION INLINE BAR -->
          <div class="qb-side-label" style="margin-bottom:4px;">ADD QUESTION TO THIS PACK</div>
          <div class="qb-add-inline">
            <input id="qbQInput" placeholder="Type your question">
            <input id="qbAInput" placeholder="Secret answer">
            <button class="btn btn-dark btn-sm" type="button" onclick="suggestAnswer('qbQInput','qbAInput','qbAiStatus')">✨ Suggest</button>
            <button class="btn btn-gold btn-sm" type="button" onclick="addQBItem()">+ Save question</button>
          </div>
          <div id="qbAiStatus" style="font-size:11px;color:var(--accent);margin-top:4px;"></div>

          <!-- COMMERCIAL LOCK & DSPACK EXPORT BAR -->
          <div id="exportSectionBox" class="qb-lock-strip">
            <label style="margin:0;display:flex;align-items:center;gap:8px;cursor:pointer;text-transform:none;letter-spacing:0;">
              <input type="checkbox" id="lockPackCheckbox" style="width:16px;height:16px;accent-color:#8b5cf6;">
              <span>
                <b style="color:var(--text);font-size:12px;display:block;">🔒 Lock pack from buyer re-export</b>
                <span style="font-size:11px;color:var(--muted);font-weight:500;">Buyers can play it but never download its questions</span>
              </span>
            </label>
            <button class="qb-act-btn" type="button" style="border-color:rgba(167,139,250,0.45);color:#ddd6fe;" onclick="exportSellablePack()">🎟️ Export sellable DSPACK code</button>
            <textarea id="exportedPackBox" class="hidden" rows="2" style="width:100%;margin-top:6px;font-size:11px;" readonly></textarea>
          </div>
          <div id="lockedPackNotice" class="hidden" style="margin-top:10px;font-size:12px;color:var(--gold);background:#1e293b;padding:8px 12px;border-radius:10px;">
            🔒 Commercial Pro Pack — Licensed for gameplay (Re-export disabled by creator).
          </div>
        </div>

        <!-- BOTTOM 3 STUDIO CARDS: EXCEL/CSV | SAGE AI STUDY STUDIO | UNLOCK PRO PACK -->
        <div class="qb-tools-3grid">
          <!-- CARD 1: IMPORT EXCEL OR CSV -->
          <div class="qb-tool-card">
            <div>
              <div class="qb-tool-icon" style="background:rgba(56,189,248,0.15);color:var(--accent);">📊</div>
              <div class="qb-tool-title">Import Excel or CSV</div>
              <div class="qb-tool-desc">Add many questions at once to the current pack.</div>
            </div>
            <div>
              <label class="btn btn-dark btn-sm" style="width:100%;text-align:center;cursor:pointer;display:block;margin:0;text-transform:none;letter-spacing:0;">
                ⬆️ Upload .xlsx / .csv
                <input type="file" id="qbFileImport" accept=".csv,.xlsx,.xls" style="display:none" onchange="importQBSpreadsheet(this)">
              </label>
              <div class="qb-tpl-links">
                <button type="button" onclick="downloadSampleCsv('trivia')">Trivia template</button>
                <button type="button" onclick="downloadSampleCsv('spelling')">Spelling template</button>
              </div>
            </div>
          </div>

          <!-- CARD 2: SAGE AI STUDY STUDIO -->
          <div class="qb-tool-card">
            <div>
              <div class="qb-tool-icon" style="background:rgba(167,139,250,0.18);color:#c4b5fd;">✨</div>
              <div class="qb-tool-title">Sage AI Study Studio</div>
              <div class="qb-tool-desc">Upload lecture notes. Sage Bot writes 15 questions and answers.</div>
            </div>
            <div>
              <label id="docAiUploadLabel" class="btn btn-dark btn-sm" style="width:100%;text-align:center;cursor:pointer;display:block;margin:0;border-color:rgba(167,139,250,0.45);color:#ddd6fe;text-transform:none;letter-spacing:0;">
                📄 Upload Word (.docx) or PDF (.pdf)
                <input type="file" id="qbDocxImport" accept=".docx,.pdf" style="display:none" onchange="importWordStudyDoc(this)">
              </label>
              <div id="docAiStatus" style="font-size:10px;color:var(--muted);margin-top:6px;line-height:1.3;">Notes in, 15 questions out.</div>
              <div id="importStatusMsg" style="font-size:11px;color:var(--green);margin-top:4px;"></div>
            </div>
          </div>

          <!-- CARD 3: UNLOCK A PRO PACK -->
          <div class="qb-tool-card">
            <div>
              <div class="qb-tool-icon" style="background:rgba(250,204,21,0.15);color:var(--gold);">🎟️</div>
              <div class="qb-tool-title">Unlock a Pro pack</div>
              <div class="qb-tool-desc">Have a code from a purchase or a creator? Enter it here.</div>
            </div>
            <div>
              <div class="row">
                <input id="packCodeInput" placeholder="DSPACK:..." style="padding:8px 10px;font-size:12px;">
                <button class="btn btn-gold btn-sm" type="button" onclick="redeemPack()">Unlock</button>
              </div>
              <div style="font-size:10px;color:var(--muted);margin-top:7px;">🔒 Checked securely on redeem.</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</div>
<!-- IDLE MYSTERY QB BOX -->
<button id="idleQbBoxBtn" type="button" onclick="openPilitusArena()" class="hidden" style="position:fixed;bottom:18px;right:18px;z-index:999;background:linear-gradient(135deg,#facc15,#ea580c);color:#0f172a;border:3px solid #fff;border-radius:16px;padding:12px 16px;font-weight:900;font-size:14px;box-shadow:0 0 25px rgba(250,204,21,0.85);cursor:pointer;animation:pulseBoss 1.2s infinite;">
  🎁 Mystery QB Box!
</button>
<!-- BOSS PILITUS QUICK MODE PICKER (TRIVIA OR SPELLING BEE) -->
<div id="pilitusQuickChoiceModal" class="modal-bg hidden" onclick="if(event.target===this)this.classList.add('hidden')">
  <div class="modal-box" style="background:#0c1220;border:1.5px solid #ef4444;border-radius:22px;max-width:390px;padding:22px;text-align:center;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
    <span style="font-size:11px;font-weight:900;letter-spacing:1.2px;color:#f87171;">👹 HOUSE OF PILITUS · 25S BLITZ</span>
      <button class="pill" type="button" onclick="document.getElementById('pilitusQuickChoiceModal').classList.add('hidden')">✕</button>
    </div>
    <h2 style="color:var(--gold);margin:4px 0 6px;">Challenge Boss Pilitus</h2>
    <p style="font-size:13px;color:var(--muted);margin:0 0 16px;">Choose your battle style to enter the 6-round 25-second blitz immediately:</p>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;">
      <button type="button" class="btn btn-primary" style="margin:0;padding:16px 10px;display:flex;flex-direction:column;align-items:center;gap:6px;" onclick="document.getElementById('pilitusQuickChoiceModal').classList.add('hidden'); launchPilitusBossMatch('trivia');">
        <span style="font-size:24px;">🧠</span>
        <span style="font-size:14px;font-weight:900;">Trivia</span>
      </button>

      <button type="button" class="btn btn-gold" style="margin:0;padding:16px 10px;display:flex;flex-direction:column;align-items:center;gap:6px;" onclick="document.getElementById('pilitusQuickChoiceModal').classList.add('hidden'); launchPilitusBossMatch('spelling');">
        <span style="font-size:24px;">🐝</span>
        <span style="font-size:14px;font-weight:900;">Spelling Bee</span>
      </button>
    </div>
  </div>
</div>
<script src="/game.js?v=114" defer></script>
<script>
  (function() {
    window.wizardState = { soloCat: 'trivia', mpCat: 'trivia', mpFmt: 'standard' };

    window.selectMainArena = function(arena) {
      var solo = document.getElementById('soloWizardCard');
      var multi = document.getElementById('multiWizardCard');
      if (solo) solo.classList.toggle('hidden', arena !== 'solo');
      if (multi) multi.classList.toggle('hidden', arena !== 'multi');
    };

    window.setMultiAction = function(act) {
      var cBtn = document.getElementById('tabBtnCreate');
      var jBtn = document.getElementById('tabBtnJoin');
      var cPan = document.getElementById('tabPanelCreate');
      var jPan = document.getElementById('tabPanelJoin');
      if (cBtn) cBtn.classList.toggle('active', act === 'create');
      if (jBtn) jBtn.classList.toggle('active', act === 'join');
      if (cPan) cPan.classList.toggle('hidden', act !== 'create');
      if (jPan) jPan.classList.toggle('hidden', act !== 'join');
    };

    window.setSoloCategory = function(cat) {
      window.wizardState.soloCat = cat;
      var tBtn = document.getElementById('soloCatTrivia');
      var sBtn = document.getElementById('soloCatSpell');
      if (tBtn) tBtn.classList.toggle('active', cat === 'trivia');
      if (sBtn) sBtn.classList.toggle('active', cat === 'spelling');
      if (window.populateGroupedPackSelect) {
        window.populateGroupedPackSelect(document.getElementById('botPackSelect'), cat);
      }
    };

    window.setMpCategory = function(cat) {
      window.wizardState.mpCat = cat;
      var tBtn = document.getElementById('mpCatTrivia');
      var sBtn = document.getElementById('mpCatSpell');
      if (tBtn) tBtn.classList.toggle('active', cat === 'trivia');
      if (sBtn) sBtn.classList.toggle('active', cat === 'spelling');
    };

    window.setMpFormat = function(fmt) {
      window.wizardState.mpFmt = fmt;
      var stBtn = document.getElementById('mpFmtStandard');
      var umBtn = document.getElementById('mpFmtUmpire');
      if (stBtn) stBtn.classList.toggle('active', fmt === 'standard');
      if (umBtn) umBtn.classList.toggle('active', fmt === 'umpire');
    };

    window.createRoomWizard = async function() {
      var name = (document.getElementById('hostNameInput').value || '').trim() || 'Host';
      var isSpell = (window.wizardState.mpCat === 'spelling');
      var isUmp = (window.wizardState.mpFmt === 'umpire');
      var finalMode = isSpell ? (isUmp ? 'spelling_umpire' : 'spelling_duel') : (isUmp ? 'umpire' : 'standard');
      var rounds = parseInt(document.getElementById('roundsInput').value || '6', 10);
      var timer = parseInt(document.getElementById('timerInput').value || '30', 10);
      var av = window.getSelectedAvatar ? window.getSelectedAvatar() : 'white_man';
      var res = await apiPost('/api/create', { name: name, avatar: av, mode: finalMode, rounds: rounds, timer: timer });
      if (res.ok) enterRoom(res.room, res.player_id, res.player_secret);
      else alert(res.error || 'Failed to create room');
    };

    window.addEventListener('load', function() {
      window.setSoloCategory('trivia');
      var params = new URLSearchParams(location.search);
      if (params.get('room')) {
        window.selectMainArena('multi');
        window.setMultiAction('join');
      }
    });
  })();
  (function() {
    var q = (window.location.search || '') + (window.location.hash || '');
    if (q.indexOf('tournaments') !== -1) {
      var intro = document.getElementById('introOverlay');
      if (intro) intro.style.display = 'none';
      var hub = document.getElementById('creatorHubCard');
      if (hub) hub.classList.remove('hidden');
    }
  })();
</script>
<!-- TOURNAMENT REGISTRATION & FIND MY PASS MODAL (NAME + 4-DIGIT PIN) -->
<div id="tourneyRegModal" class="modal-bg hidden" onclick="if(event.target===this)this.classList.add('hidden')">
  <div class="modal-box" style="background:#0c1220;border:1.5px solid #26334d;border-radius:22px;max-width:410px;padding:22px;">
    <!-- STEP 1: CLAIM A PASS -->
    <div id="tStepClaim">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:8px;">
        <div>
          <div style="font-size:10px;font-weight:900;letter-spacing:1.2px;color:var(--gold);">FEATURED · 24/7 SHOWDOWN</div>
          <h2 style="color:var(--gold);font-size:24px;line-height:1.15;margin:4px 0 0;">Daily<br>Showdown</h2>
        </div>
        <button class="pill" type="button" onclick="document.getElementById('tourneyRegModal').classList.add('hidden')">✕</button>
      </div>

      <div style="display:flex;gap:6px;flex-wrap:wrap;margin:10px 0 12px;">
        <span class="tourney-chip">Trivia</span>
        <span class="tourney-chip">Open 24/7</span>
      </div>

      <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:12px;">
        <div style="background:#080d18;border:1px solid #1e293b;border-radius:12px;padding:10px;">
          <div style="font-size:9px;font-weight:800;color:var(--muted);">ENTRY</div>
          <div style="font-size:18px;font-weight:900;color:var(--green);margin-top:2px;">Free</div>
        </div>
        <div style="background:#080d18;border:1px solid #1e293b;border-radius:12px;padding:10px;">
          <div style="font-size:9px;font-weight:800;color:var(--muted);">PLAYERS</div>
          <div style="font-size:18px;font-weight:900;color:var(--text);margin-top:2px;"><span id="tModalSeatCount" style="font-size:13px;color:var(--accent);">Be the first!</span></div>
        </div>
      </div>

      <label>YOUR NAME</label>
      <input id="tRegName" placeholder="Enter your name" maxlength="24">
      <label>4-DIGIT PIN</label>
      <input id="tRegPin" type="password" inputmode="numeric" pattern="[0-9]*" maxlength="4" placeholder="••••" style="letter-spacing:6px;font-weight:900;">
      <div style="font-size:11px;color:var(--muted);margin-top:6px;">Only used to find your pass again. No account, no phone number.</div>

      <button class="btn btn-gold" type="button" style="margin-top:14px;" onclick="submitTourneyRegistration()">Claim free pass</button>
      <div style="text-align:center;margin-top:12px;">
        <button type="button" style="background:none;border:none;color:var(--accent);font-size:12px;font-weight:800;cursor:pointer;" onclick="switchTourneyModalStep('find')">Already registered? Find my pass</button>
      </div>
    </div>

    <!-- STEP 2: GET YOUR PASS CODE ("YOU'RE IN") -->
    <div id="tStepIssued" class="hidden">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
        <h2 id="tIssuedGreeting" style="color:var(--gold);font-size:24px;margin:0;">You're in!</h2>
        <span style="background:rgba(34,197,94,0.14);border:1px solid rgba(34,197,94,0.45);color:var(--green);font-size:10px;font-weight:900;padding:4px 9px;border-radius:999px;">SEAT RESERVED</span>
      </div>
      <div style="font-size:10px;font-weight:800;letter-spacing:1.2px;color:var(--muted);margin-bottom:6px;">YOUR PERSONAL ENTRY PASS CODE</div>
      <div style="background:#070b14;border:1.5px dashed rgba(250,204,21,0.5);border-radius:14px;padding:16px;text-align:center;">
        <div id="tIssuedPassCode" style="font-size:32px;font-weight:900;color:var(--gold);letter-spacing:4px;">SAGE-0000</div>
      </div>
      <button class="btn btn-dark" type="button" style="margin-top:10px;" onclick="navigator.clipboard && navigator.clipboard.writeText(document.getElementById('tIssuedPassCode').textContent); alert('Pass code copied!');">Copy pass code</button>
      <div style="font-size:11px;color:var(--muted);margin-top:10px;text-align:center;">Copy it or screenshot it. You'll enter it on event day (Open 24/7).</div>
      <div style="display:flex;gap:8px;margin-top:14px;">
        <button class="btn btn-gold btn-sm" type="button" style="flex:1;" onclick="document.getElementById('tourneyRegModal').classList.add('hidden')">Done</button>
        <button class="btn btn-dark btn-sm" type="button" onclick="switchTourneyModalStep('claim')">Back</button>
      </div>
    </div>

    <!-- STEP 3: LOST IT? FIND MY PASS -->
    <div id="tStepFind" class="hidden">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:6px;">
        <div>
          <div style="font-size:10px;font-weight:900;letter-spacing:1.2px;color:var(--gold);">DAILY SHOWDOWN</div>
          <h2 style="color:var(--gold);font-size:24px;margin:2px 0 0;">Find my pass</h2>
        </div>
        <button class="pill" type="button" onclick="document.getElementById('tourneyRegModal').classList.add('hidden')">✕</button>
      </div>
      <p style="font-size:12px;color:var(--muted);margin:4px 0 12px;">Enter the name and PIN you picked when you claimed your seat.</p>

      <label>YOUR NAME</label>
      <input id="tLookupName" placeholder="Enter your name" maxlength="24">
      <label>4-DIGIT PIN</label>
      <input id="tLookupPin" type="password" inputmode="numeric" pattern="[0-9]*" maxlength="4" placeholder="••••" style="letter-spacing:6px;font-weight:900;">
      <div id="tLookupErrorMsg" class="hidden" style="font-size:12px;font-weight:800;color:#f87171;margin-top:6px;"></div>

      <button class="btn btn-gold" type="button" style="margin-top:14px;" onclick="lookupTourneyPass()">Show my pass</button>

      <div style="background:#080d18;border:1px dashed #26334d;border-radius:12px;padding:10px 12px;font-size:11px;color:var(--muted);margin-top:12px;">
        Forgot your PIN? Message the host on WhatsApp (+234 913 915 7890) and they'll reissue your pass.
      </div>
      <div style="text-align:center;margin-top:12px;">
        <button type="button" style="background:none;border:none;color:var(--accent);font-size:12px;font-weight:800;cursor:pointer;" onclick="switchTourneyModalStep('claim')">Back to claim a pass</button>
      </div>
    </div>

    <!-- UMPIRE HOST PANEL (PIN: 2026) -->
    <div style="border-top:1px solid #1e293b;margin-top:16px;padding-top:12px;">
      <div class="row">
        <input id="tHostPinInput" type="password" placeholder="Umpire Host PIN" maxlength="8">
        <button class="btn btn-dark btn-sm" type="button" onclick="unlockHostRoster()">🎙 Host Panel</button>
      </div>
      <div id="tHostRosterPanel" class="hidden" style="margin-top:10px;">
        <button class="btn btn-gold" type="button" style="margin-bottom:10px;" onclick="launchSpecialEventRoom()">🚀 Launch 21-Seat Special Event Room (Umpire + 20)</button>
        <div id="tHostRosterList" style="max-height:180px;overflow-y:auto;font-size:12px;"></div>
      </div>
    </div>
  </div>
</div>
<!-- SPECIAL EVENT JOIN PROMPT (PASS CODE OR LIVE SPECTATOR) -->
<div id="specialJoinModal" class="modal-bg hidden" onclick="if(event.target===this)this.classList.add('hidden')">
  <div class="modal-box" style="border:1.5px solid var(--accent);">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
      <h2 style="color:var(--accent);margin:0;">🏟️ Special Event Arena</h2>
      <button class="pill" type="button" onclick="document.getElementById('specialJoinModal').classList.add('hidden')">✕</button>
    </div>
    <p style="font-size:12px;color:#cbd5e1;">Have one of the <b>20 Competitor Pass Codes</b>? Enter it below to play—or tap <b>Watch Live as Spectator</b> to cheer and chat between rounds!</p>
    <label>Personal Pass Code (Competitors Only)</label>
    <input id="specialPassInput" placeholder="e.g. SAGE-4821" style="text-transform:uppercase;letter-spacing:2px;font-weight:800;">
    <button class="btn btn-gold" type="button" onclick="confirmSpecialJoin(false)">⚔️ Enter as Competitor</button>
    <button class="btn btn-dark" type="button" onclick="confirmSpecialJoin(true)">👀 Watch Live as Spectator (No Pass Needed)</button>
  </div>
</div>
<!-- TOURNAMENT-SPECIFIC RULES MODAL -->
<div id="tourneyRulesModal" class="modal-bg hidden" onclick="if(event.target===this)this.classList.add('hidden')">
  <div class="modal-box" style="border:1.5px solid var(--gold);">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
      <h2 id="tRulesTitle" style="color:var(--gold);margin:0;">📜 Tournament Rules</h2>
      <button class="pill" type="button" onclick="document.getElementById('tourneyRulesModal').classList.add('hidden')">✕</button>
    </div>
    <div id="tRulesBody" style="font-size:13px;color:#e2e8f0;line-height:1.6;"></div>
  </div>
</div>
<!-- LIVE TOURNAMENT SPECTATOR MODAL (NO ANSWERS / NO CORRECTIONS SHOWN) -->
<div id="liveWatchModal" class="modal-bg hidden" onclick="if(event.target===this)closeLiveWatchModal()">
  <div class="modal-box" style="border:1.5px solid var(--accent);max-width:520px;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
      <h2 id="liveWatchTitle" style="color:var(--accent);margin:0;">👀 Live Tournament Broadcast</h2>
      <button class="pill" type="button" onclick="closeLiveWatchModal()">✕</button>
    </div>

    <!-- ACTIVE PLAYERS PICKER -->
    <div id="livePlayerPickerWrap" style="margin-bottom:12px;">
      <div style="font-size:11px;font-weight:800;color:var(--muted);margin-bottom:6px;text-transform:uppercase;">SELECT AN ACTIVE PLAYER TO WATCH:</div>
      <div id="livePlayerChips" style="display:flex;gap:6px;flex-wrap:wrap;"></div>
    </div>

    <!-- SPOILER-FREE LIVE FEED -->
    <div id="liveFeedStage" style="background:#080d18;border:1px solid #1e293b;border-radius:16px;padding:16px;text-align:center;">
      <div id="liveFeedEmpty" style="color:var(--muted);font-size:13px;padding:16px 0;">No players are currently playing this tournament live. Be the first to tap <b>⚔️ Play</b>!</div>

      <div id="liveFeedActive" class="hidden">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
          <span class="badge" id="liveFeedRound">ROUND 1 OF 6</span>
          <span class="badge" style="color:var(--green);">● LIVE FEED</span>
        </div>

        <div style="display:flex;justify-content:space-around;align-items:center;margin:12px 0;">
          <div>
            <img id="liveFeedAv" class="bot-hud-av" alt="Player">
            <div id="liveFeedPlayerName" style="font-size:14px;font-weight:900;color:var(--gold);margin-top:4px;">Player</div>
            <div id="liveFeedPlayerPts" style="font-size:24px;font-weight:900;color:var(--green);">0 pts</div>
          </div>
          <div style="font-size:12px;font-weight:900;color:var(--muted);">VS</div>
          <div>
            <div style="font-size:28px;">🤖</div>
            <div style="font-size:13px;font-weight:800;color:var(--accent);margin-top:4px;">Sage Bot</div>
            <div id="liveFeedBotPts" style="font-size:24px;font-weight:900;color:var(--accent);">0 pts</div>
          </div>
        </div>

        <div style="background:#101726;border:1px solid #26334d;border-radius:12px;padding:12px;margin:10px 0;">
          <div style="font-size:10px;font-weight:800;color:var(--muted);letter-spacing:1px;margin-bottom:4px;">CURRENT QUESTION</div>
          <div id="liveFeedQuestion" style="font-size:15px;font-weight:800;color:var(--text);">Waiting for question...</div>
        </div>

        <div id="liveFeedStatusBanner" style="padding:10px;border-radius:10px;font-size:13px;font-weight:900;background:#1e293b;color:var(--gold);">
          ⏳ Player is answering...
        </div>
        <div style="font-size:11px;color:var(--muted);margin-top:8px;">🔒 Answers and Sage Bot corrections are hidden during live broadcasts.</div>
      </div>
    </div>
  </div>
</div>
<!-- 3-STEP GUIDED ONBOARDING WIZARD (FIRST VISIT + HEADER "GUIDE" BUTTON) -->
<div id="onboardingOverlay" class="ob-overlay hidden">
  <div class="ob-shell">
    <!-- STEP 1 OF 3: CHOOSE YOUR FIRST GAME -->
    <div id="obStep2">
      <div class="ob-progress-top">
        <button class="ob-back-circle" type="button" title="Close Guide" onclick="finishOnboarding()">←</button>
        <div class="ob-step-meta">
          <div class="ob-step-label">Step 1 of 2</div>
          <div class="ob-bars">
            <div class="ob-bar active"></div>
            <div class="ob-bar"></div>
          </div>
        </div>
      </div>

      <h1 class="ob-h1" style="margin-top:10px;">What do you want to do first?</h1>
      <p class="ob-sub">Pick one. You can try the rest anytime.</p>

      <div style="display:flex;flex-direction:column;gap:10px;margin-top:10px;">
        <button type="button" class="ob-choice-card featured" onclick="goOnboardingStep3('bot')">
          <div class="ob-icon-sq ob-icon-gold">🤖</div>
          <div>
            <div style="font-size:15px;font-weight:900;color:var(--text);">Play the Sage Bot <span class="ob-pill-tag">EASIEST</span></div>
            <div style="font-size:12px;color:var(--muted);margin-top:2px;">One tap. Duel the bot on your own.</div>
          </div>
        </button>

        <button type="button" class="ob-choice-card" onclick="goOnboardingStep3('friends')">
          <div class="ob-icon-sq ob-icon-indigo">👥</div>
          <div>
            <div style="font-size:15px;font-weight:900;color:var(--text);">Play with friends</div>
            <div style="font-size:12px;color:var(--muted);margin-top:2px;">Create a room or join one with a code.</div>
          </div>
        </button>

        <button type="button" class="ob-choice-card" onclick="goOnboardingStep3('tourney')">
          <div class="ob-icon-sq ob-icon-indigo">🏆</div>
          <div>
            <div style="font-size:15px;font-weight:900;color:var(--text);">Enter a tournament</div>
            <div style="font-size:12px;color:var(--muted);margin-top:2px;">Compete for the weekly crown. Free to enter.</div>
          </div>
        </button>

        <button type="button" class="ob-choice-card" onclick="goOnboardingStep3('packs')">
          <div class="ob-icon-sq ob-icon-indigo">📚</div>
          <div>
            <div style="font-size:15px;font-weight:900;color:var(--text);">Get question packs</div>
            <div style="font-size:12px;color:var(--muted);margin-top:2px;">Make your own or add new ones.</div>
          </div>
        </button>
      </div>

      <button type="button" class="ob-skip-link" onclick="finishOnboarding()">Skip, I know how to play</button>
    </div>

    <!-- STEP 3A: PLAY THE SAGE BOT -->
    <div id="obStep3Bot" class="hidden">
      <div class="ob-progress-top">
        <button class="ob-back-circle" type="button" onclick="backToOnboardingStep2()">←</button>
        <div class="ob-step-meta">
          <div class="ob-step-label">Step 2 of 2</div>
          <div class="ob-bars">
            <div class="ob-bar active"></div>
            <div class="ob-bar active"></div>
          </div>
        </div>
      </div>

      <h1 class="ob-h1" style="margin-top:8px;">Pick your opponent</h1>
      <div style="background:#111625;border:1px solid #1e293b;border-radius:16px;padding:12px 14px;display:flex;align-items:center;gap:12px;margin:10px 0;">
        <div class="ob-icon-sq ob-icon-gold">🤖</div>
        <div>
          <div style="font-size:15px;font-weight:900;color:var(--text);">Sage Bot</div>
          <div style="font-size:12px;color:var(--muted);">Draws from 300+ built-in questions</div>
        </div>
      </div>

      <label>Difficulty</label>
      <div class="ob-seg-grid">
        <button type="button" id="obDiffRookie" class="ob-pill-btn active" onclick="setObBotDiff('rookie')">Rookie</button>
        <button type="button" id="obDiffPro" class="ob-pill-btn" onclick="setObBotDiff('pro')">Pro</button>
        <button type="button" id="obDiffGrandmaster" class="ob-pill-btn" onclick="setObBotDiff('grandmaster')">Grandmaster</button>
      </div>
      <div id="obDiffHint" style="font-size:12px;color:var(--muted);margin:6px 0 10px;">Rookie is gentle. A good pick for your first game.</div>

      <label>Game type</label>
      <div class="ob-seg-grid-2">
        <button type="button" id="obCatTrivia" class="ob-pill-btn active" onclick="setObBotCat('trivia')">Trivia</button>
        <button type="button" id="obCatSpell" class="ob-pill-btn" onclick="setObBotCat('spelling')">Spelling Bee</button>
      </div>

      <button type="button" class="customize-drawer-toggle" style="margin-top:12px;" onclick="document.getElementById('obMoreBotOpts').classList.toggle('hidden')">
        <span>More options: pack, rounds</span><span>▾</span>
      </button>
      <div id="obMoreBotOpts" class="customize-drawer-body hidden">
        <label style="margin-top:0;">Your Name (Optional)</label>
        <input id="obSoloNameInp" placeholder="Leave blank for YOU" maxlength="24" oninput="syncPlayerName(this.value)">
        <label>Rounds</label>
        <select id="obRoundsSel" onchange="document.getElementById('botRoundsSelect').value=this.value">
          <option value="4">4 rounds</option>
          <option value="6" selected>6 rounds</option>
          <option value="10">10 rounds</option>
        </select>
      </div>

      <button type="button" class="primary-start-cta" style="margin-top:16px;" onclick="launchFromOnboardingBot()">Start duel</button>
      <div style="font-size:11px;color:var(--muted);text-align:center;margin-top:8px;">Watch for the boss round, Pilitus, after round 6.</div>
    </div>

    <!-- STEP 3B: PLAY WITH FRIENDS -->
    <div id="obStep3Friends" class="hidden">
      <div class="ob-progress-top">
        <button class="ob-back-circle" type="button" onclick="backToOnboardingStep2()">←</button>
        <div class="ob-step-meta">
          <div class="ob-step-label">Step 2 of 2</div>
          <div class="ob-bars">
            <div class="ob-bar active"></div>
            <div class="ob-bar active"></div>
          </div>
        </div>
      </div>

      <h1 class="ob-h1" style="margin-top:8px;">Play with friends</h1>
      <div class="ob-seg-grid-2" style="margin:12px 0;">
        <button type="button" id="obMpTabCreate" class="ob-pill-btn active" onclick="setObMpTab('create')">Create a room</button>
        <button type="button" id="obMpTabJoin" class="ob-pill-btn" onclick="setObMpTab('join')">Join a room</button>
      </div>

      <div id="obMpCreatePane">
        <label>Who runs the game?</label>
        <div style="display:flex;flex-direction:column;gap:8px;margin-bottom:10px;">
          <button type="button" id="obFmtStandard" class="ob-radio-box active" onclick="setObMpFmt('standard')">
            <span class="ob-radio-dot"></span>
            <div>
              <div style="font-size:14px;font-weight:800;color:var(--text);">Head to head</div>
              <div style="font-size:12px;color:var(--muted);">Two players, one duel.</div>
            </div>
          </button>
          <button type="button" id="obFmtUmpire" class="ob-radio-box" onclick="setObMpFmt('umpire')">
            <span class="ob-radio-dot"></span>
            <div>
              <div style="font-size:14px;font-weight:800;color:var(--text);">Umpire</div>
              <div style="font-size:12px;color:var(--muted);">One person sets the rounds. Everyone answers the same question. Up to 10 players.</div>
            </div>
          </button>
        </div>

        <label>Game type</label>
        <div class="ob-seg-grid-2">
          <button type="button" id="obMpCatTrivia" class="ob-pill-btn active" onclick="setObMpCat('trivia')">Trivia</button>
          <button type="button" id="obMpCatSpell" class="ob-pill-btn" onclick="setObMpCat('spelling')">Spelling Bee</button>
        </div>

        <button type="button" class="primary-start-cta" style="margin-top:16px;" onclick="finishOnboarding(); createRoomWizard();">Create room</button>
      </div>

      <div style="border-top:1px solid #1e293b;margin-top:16px;padding-top:12px;">
        <label style="margin-top:0;">Already have a code?</label>
        <div class="row">
          <input id="obJoinCodeInp" placeholder="Enter room code" maxlength="4" style="text-transform:uppercase;letter-spacing:3px;font-weight:900;">
          <button type="button" class="btn btn-dark btn-sm" style="border-color:var(--gold);color:var(--gold);padding:11px 18px;" onclick="document.getElementById('joinCodeInput').value=document.getElementById('obJoinCodeInp').value; finishOnboarding(); joinRoomFromHome();">Join</button>
        </div>
      </div>
    </div>

    <!-- STEP 3C: ENTER A TOURNAMENT -->
    <div id="obStep3Tourney" class="hidden">
      <div class="ob-progress-top">
        <button class="ob-back-circle" type="button" onclick="backToOnboardingStep2()">←</button>
        <div class="ob-step-meta">
          <div class="ob-step-label">Step 2 of 2</div>
          <div class="ob-bars">
            <div class="ob-bar active"></div>
            <div class="ob-bar active"></div>
          </div>
        </div>
      </div>

      <h1 class="ob-h1" style="margin-top:8px;">Enter a tournament</h1>
          <div style="background:#111625;border:1.5px solid var(--gold);border-radius:18px;padding:16px;margin-top:10px;">
        <div style="font-size:18px;font-weight:900;color:var(--text);">👑 Daily Showdown</div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin:8px 0 12px;">
          <span class="tourney-chip">Free to enter</span>
          <span class="tourney-chip">20 seats</span>
          <span class="tourney-chip">Open 24/7</span>
        </div>

        <div style="display:flex;flex-direction:column;gap:8px;font-size:13px;color:#e2e8f0;margin-bottom:14px;">
          <div><span style="display:inline-flex;width:22px;height:22px;border-radius:50%;background:#4f46e5;color:#fff;font-size:11px;font-weight:900;align-items:center;justify-content:center;margin-right:8px;">1</span>Claim your free pass</div>
          <div><span style="display:inline-flex;width:22px;height:22px;border-radius:50%;background:#4f46e5;color:#fff;font-size:11px;font-weight:900;align-items:center;justify-content:center;margin-right:8px;">2</span>Save your pass code. You enter with it.</div>
          <div><span style="display:inline-flex;width:22px;height:22px;border-radius:50%;background:#4f46e5;color:#fff;font-size:11px;font-weight:900;align-items:center;justify-content:center;margin-right:8px;">3</span>Enter anytime the arena is live</div>
        </div>

        <button type="button" class="primary-start-cta" style="margin-top:0;" onclick="finishOnboarding(); enterFreeTournament('Daily Showdown', 'Open 24/7', true);">Claim free pass</button>
      </div>
      <div style="font-size:12px;font-weight:800;color:var(--muted);margin:14px 0 8px;">Daily events with the Sage Bot Umpire</div>
      <div style="display:flex;flex-direction:column;gap:8px;">
        <div style="background:#111625;border:1px solid #1e293b;border-radius:12px;padding:11px 14px;display:flex;justify-content:space-between;align-items:center;">
          <span style="font-size:13px;font-weight:800;color:var(--text);">Spelling Bee Sprint</span>
          <button type="button" style="background:none;border:none;color:var(--gold);font-size:12px;font-weight:800;cursor:pointer;" onclick="finishOnboarding(); toggleCreatorBar();">View</button>
        </div>
        <div style="background:#111625;border:1px solid #1e293b;border-radius:12px;padding:11px 14px;display:flex;justify-content:space-between;align-items:center;">
          <span style="font-size:13px;font-weight:800;color:var(--text);">Naija Culture Night</span>
          <button type="button" style="background:none;border:none;color:var(--gold);font-size:12px;font-weight:800;cursor:pointer;" onclick="finishOnboarding(); toggleCreatorBar();">View</button>
        </div>
        <div style="background:#111625;border:1px solid #1e293b;border-radius:12px;padding:11px 14px;display:flex;justify-content:space-between;align-items:center;">
          <span style="font-size:13px;font-weight:800;color:var(--text);">Football Frenzy</span>
          <button type="button" style="background:none;border:none;color:var(--gold);font-size:12px;font-weight:800;cursor:pointer;" onclick="finishOnboarding(); toggleCreatorBar();">View</button>
        </div>
      </div>

      <div style="font-size:11px;color:var(--muted);text-align:center;margin-top:12px;">Sponsor cash prizes are planned as the community grows.</div>
    </div>

    <!-- STEP 3D: QUESTION PACKS -->
    <div id="obStep3Packs" class="hidden">
      <div class="ob-progress-top">
        <button class="ob-back-circle" type="button" onclick="backToOnboardingStep2()">←</button>
        <div class="ob-step-meta">
          <div class="ob-step-label">Step 2 of 2</div>
          <div class="ob-bars">
            <div class="ob-bar active"></div>
            <div class="ob-bar active"></div>
          </div>
        </div>
      </div>

      <h1 class="ob-h1" style="margin-top:8px;">Question packs</h1>
      <p class="ob-sub">Packs are the questions your games run on. Add your own.</p>

      <div style="display:flex;flex-direction:column;gap:10px;margin-top:10px;">
        <button type="button" class="ob-choice-card featured" onclick="finishOnboarding(); openQBModal();">
          <div class="ob-icon-sq ob-icon-gold">+</div>
          <div>
            <div style="font-size:15px;font-weight:900;color:var(--text);">Make your own</div>
            <div style="font-size:12px;color:var(--muted);margin-top:2px;">Type questions and save them as a pack.</div>
          </div>
        </button>

        <button type="button" class="ob-choice-card" onclick="finishOnboarding(); openQBModal();">
          <div class="ob-icon-sq ob-icon-indigo">⬆️</div>
          <div>
            <div style="font-size:15px;font-weight:900;color:var(--text);">Import a file</div>
            <div style="font-size:12px;color:var(--muted);margin-top:2px;">Bring questions in from CSV or Excel.</div>
          </div>
        </button>

        <button type="button" class="ob-choice-card" onclick="finishOnboarding(); openQBModal();">
          <div class="ob-icon-sq ob-icon-indigo">📄</div>
          <div>
            <div style="font-size:15px;font-weight:900;color:var(--text);">Make from your notes</div>
            <div style="font-size:12px;color:var(--muted);margin-top:2px;">Upload a Word or PDF file and get questions from it.</div>
          </div>
        </button>
      </div>

      <div style="border-top:1px solid #1e293b;margin-top:14px;padding-top:12px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <span style="font-size:13px;font-weight:800;color:var(--text);">Pro Packs</span>
          <button type="button" style="background:none;border:none;color:var(--gold);font-size:12px;font-weight:800;cursor:pointer;" onclick="finishOnboarding(); toggleCreatorBar();">Browse the store</button>
        </div>
        <label style="margin-top:0;">Have an unlock code?</label>
        <div class="row">
          <input id="obPackCodeInp" placeholder="Enter unlock code">
          <button type="button" class="btn btn-dark btn-sm" style="border-color:var(--gold);color:var(--gold);padding:11px 16px;" onclick="document.getElementById('packCodeInput').value=document.getElementById('obPackCodeInp').value; finishOnboarding(); openQBModal(); redeemPack();">Unlock</button>
        </div>
      </div>
    </div>
  </div>
</div>
<!-- MOBILE FIXED BOTTOM NAV BAR -->
<nav class="mobile-bottom-nav">
  <button class="m-nav-item active" type="button" onclick="window.scrollTo({top:0,behavior:'smooth'})">
    <span class="m-nav-icon">🎮</span>
    <span>Play</span>
  </button>
  <button class="m-nav-item" type="button" onclick="openQBModal()">
    <span class="m-nav-icon">📚</span>
    <span>Packs</span>
  </button>
  <button class="m-nav-item" type="button" onclick="toggleCreatorBar()">
    <span class="m-nav-icon">🏆</span>
    <span>Tournaments</span>
  </button>
  <button class="m-nav-item" type="button" onclick="openHowToPlay()">
    <span class="m-nav-icon">❓</span>
    <span>How to play</span>
  </button>
</nav>
</body>
</html>
"""
def _build_valid_png(size=192):
    import struct, zlib
    w = h = size
    raw = bytearray()
    cx = cy = size / 2.0
    r_outer = size * 0.44
    r_inner = size * 0.34
    for y in range(h):
        raw.append(0)
        for x in range(w):
            dx, dy = x - cx, y - cy
            d2 = dx * dx + dy * dy
            if r_inner * r_inner <= d2 <= r_outer * r_outer:
                raw.extend((250, 204, 21, 255))   # Gold ring
            elif d2 < r_inner * r_inner:
                raw.extend((15, 23, 42, 255))     # Dark navy core
            else:
                raw.extend((7, 11, 20, 255))      # Background
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) + chunk(b'IDAT', zlib.compress(bytes(raw), 6)) + chunk(b'IEND', b'')

@app.route('/icon-<int:size>.png')
def pwa_dynamic_icon(size):
    size = 512 if size >= 512 else 192
    folder, actual = find_asset_file('double_sage_icon.png')
    if folder and actual:
        try:
            from PIL import Image
            img = Image.open(os.path.join(folder, actual)).convert('RGBA').resize((size, size))
            buf = io.BytesIO()
            img.save(buf, format='PNG')
            return Response(buf.getvalue(), mimetype='image/png')
        except Exception:
            pass
    return Response(_build_valid_png(size), mimetype='image/png')
@app.route('/favicon.svg')
@app.route('/favicon.ico')
def pwa_favicon():
    svg = """<svg xmlns="http://w3.org" viewBox="0 0 64 64">
  <rect width="64" height="64" rx="16" fill="#070b14"/>
  <circle cx="32" cy="32" r="26" fill="#0f172a" stroke="#facc15" stroke-width="3.5"/>
  <path d="M20 23l5 6 7-9 7 9 5-6-2 15H22z" fill="#facc15"/>
  <text x="32" y="51" font-family="Arial,sans-serif" font-weight="900" font-size="13" fill="#38bdf8" text-anchor="middle">DS</text>
</svg>"""
    return Response(svg, mimetype='image/svg+xml')

@app.route('/manifest.json')
def pwa_manifest():
    manifest = {
        "id": "/",
        "name": "Double Sage — Trivia & Spelling Bee",
        "short_name": "Double Sage",
        "description": "Free real-time multiplayer trivia and spelling bee battles. Two minds. One crown.",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#070b14",
        "theme_color": "#070b14",
        "icons": [
            {
                "src": "/icon-192.png",
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "any maskable"
            },
            {
                "src": "/icon-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any maskable"
            }
        ]
    }
    return Response(json.dumps(manifest), mimetype='application/manifest+json')

@app.route('/sw.js')
def pwa_service_worker():
    sw_code = """
self.addEventListener('install', function(e) { self.skipWaiting(); });
self.addEventListener('activate', function(e) { e.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', function(e) {
  if (e.request.method !== 'GET') return;
  e.respondWith(fetch(e.request).catch(function() { return caches.match(e.request); }));
});
"""
    return Response(sw_code, mimetype='application/javascript')

@app.route('/robots.txt')
def robots_txt():
    body = "User-agent: *\nAllow: /\nSitemap: https://double-sage.onrender.com"
    return Response(body, mimetype='text/plain')

@app.route('/sitemap.xml')
def sitemap_xml():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://sitemaps.org">
  <url>
    <loc>https://double-sage.onrender.com</loc>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>
</urlset>"""
    return Response(xml, mimetype='application/xml')
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 10000))
    app.run(host='0.0.0.0', port=port)
