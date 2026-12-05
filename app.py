import os
import re
import time
import random
import string
import json
import urllib.request
import urllib.parse
from flask import Flask, request, jsonify, send_from_directory, render_template_string

app = Flask(__name__, static_folder='.', static_url_path='')

ROOMS = {}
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


def normalize(text):
    return re.sub(r'\s+', ' ', re.sub(r'[^\w\s]', '', str(text or '').strip().lower())).strip()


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
    target_lower = filename.lower()
    stem = os.path.splitext(target_lower)[0]
    valid_exts = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.mp3', '.wav', '.ogg', '.m4a', '.js', '.css'}

    for root_dir in ('.', 'static', 'media', 'images', 'assets', 'public'):
        if os.path.isfile(os.path.join(root_dir, filename)):
            return root_dir, filename

    for dirpath, _, filenames in os.walk('.'):
        if '/.' in dirpath or '\\.' in dirpath:
            continue
        for f in filenames:
            fl = f.lower()
            if fl == target_lower:
                return dirpath, f
            f_stem, f_ext = os.path.splitext(fl)
            if f_stem == stem and f_ext in valid_exts:
                return dirpath, f
    return None, None


@app.route('/api/rematch', methods=['POST'])
def rematch_room():
    data = request.get_json(silent=True) or {}
    code = str(data.get('code') or '').strip().upper()
    pid = str(data.get('player_id') or '').strip()
    room = ROOMS.get(code)
    if not room:
        return jsonify({'ok': False, 'error': 'Room not found'})
    if room['host_id'] != pid:
        return jsonify({'ok': False, 'error': 'Only the host can trigger a rematch'})
    for p in room['players']:
        p['score'] = 0
        p['total_time'] = 0.0
    room['current_round'] = 1
    room['phase'] = 'asking'
    room['question'] = ''
    room['answer'] = ''
    room['hint'] = ''
    room['submissions'] = {}
    room['contested'] = False
    room['contest_player_id'] = None
    room['asker_index'] = 0
    return jsonify({'ok': True, 'room': room})

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route('/<path:filename>')
def serve_files(filename):
    if filename.endswith('.py'):
        return jsonify({'error': 'Forbidden'}), 403
    folder, actual = find_asset_file(os.path.basename(filename))
    if folder and actual:
        return send_from_directory(folder, actual)
    return jsonify({'error': 'Not found'}), 404


@app.route('/media/<path:filename>')
def serve_media(filename):
    folder, actual = find_asset_file(os.path.basename(filename))
    if folder and actual:
        return send_from_directory(folder, actual)
    return jsonify({'error': 'Media not found'}), 404


@app.route('/health')
def health():
    cleanup_rooms()
    return jsonify({'status': 'ok', 'rooms': len(ROOMS)})


@app.route('/api/create', methods=['POST'])
def create_room():
    cleanup_rooms()
    data = request.get_json(silent=True) or {}
    name = str(data.get('name') or 'Host').strip()[:24]
    allowed_modes = ('standard', 'umpire', 'spelling_duel', 'spelling_umpire')
    mode = data.get('mode') if data.get('mode') in allowed_modes else 'standard'
    raw_rounds = max(2, min(30, int(data.get('rounds', 6))))
    rounds = raw_rounds if raw_rounds % 2 == 0 else raw_rounds + 1
    timer = max(10, min(120, int(data.get('timer', 30))))

    code = make_code()
    pid = 'p_' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    ROOMS[code] = {
        'code': code,
        'host_id': pid,
        'mode': mode,
        'total_rounds': rounds,
        'current_round': 1,
        'timer': timer,
        'phase': 'lobby',
        'players': [{
            'id': pid,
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
    return jsonify({'ok': True, 'room': ROOMS[code], 'player_id': pid})


@app.route('/api/join', methods=['POST'])
def join_room():
    cleanup_rooms()
    data = request.get_json(silent=True) or {}
    code = str(data.get('code') or '').strip().upper()
    name = str(data.get('name') or 'Player').strip()[:24]
    room = ROOMS.get(code)
    if not room:
        return jsonify({'ok': False, 'error': 'Room not found'}), 404
    competing = [p for p in room['players'] if not p.get('is_umpire')]
    if len(competing) >= 10:
        return jsonify({'ok': False, 'error': 'Room full (max 10 players)'}), 400
    pid = 'p_' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    room['players'].append({
        'id': pid, 'name': name, 'avatar': str(data.get('avatar') or 'white_woman'), 'score': 0, 'total_time': 0.0, 'is_umpire': False
    })
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': room, 'player_id': pid})


@app.route('/api/state/<code>')
def get_state(code):
    room = ROOMS.get(code.upper())
    if not room:
        return jsonify({'ok': False, 'error': 'Room expired or not found'}), 404
    return jsonify({'ok': True, 'room': room})


@app.route('/api/kick', methods=['POST'])
def kick():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    if not room or data.get('host_id') != room['host_id']:
        return jsonify({'ok': False}), 403
    room['players'] = [p for p in room['players'] if p['id'] != data.get('target_id')]
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': room})


@app.route('/api/start', methods=['POST'])
def start():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    if not room or data.get('player_id') != room['host_id']:
        return jsonify({'ok': False}), 403
    room['phase'] = 'asking'
    room['current_round'] = 1
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': room})


@app.route('/api/ask', methods=['POST'])
def ask():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    if not room:
        return jsonify({'ok': False}), 404
    q = str(data.get('question') or '').strip()
    a = str(data.get('answer') or '').strip()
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
    return jsonify({'ok': True, 'room': room})


@app.route('/api/guess', methods=['POST'])
def guess():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    if not room or room['phase'] != 'answering':
        return jsonify({'ok': False}), 400
    pid = data.get('player_id')
    ans = str(data.get('guess') or '').strip()
    elapsed = round(max(0.1, time.time() - room['question_sent_at']), 2)
    player = next((p for p in room['players'] if p['id'] == pid), None)
    if not player or player.get('is_umpire') or pid in room['submissions']:
        return jsonify({'ok': True, 'room': room})

    correct = (normalize(ans) == normalize(room['answer'])) and bool(ans)
    room['submissions'][pid] = {
        'name': player['name'], 'guess': ans, 'correct': correct, 'time': elapsed
    }

    if room['mode'] == 'umpire':
        if correct:
            player['score'] += 5
            player['total_time'] = round(player['total_time'] + elapsed, 2)
        competing = [p for p in room['players'] if not p.get('is_umpire')]
        if len(room['submissions']) >= len(competing):
            room['phase'] = 'review'
    else:
        setter = room['players'][room['setter_idx'] % len(room['players'])]
        if correct:
            player['score'] += 5
            player['total_time'] = round(player['total_time'] + elapsed, 2)
            room['last_awarded_to'] = player['id']
        else:
            setter['score'] += 5
            room['last_awarded_to'] = setter['id']
        room['phase'] = 'review'

    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': room})


@app.route('/api/timeout', methods=['POST'])
def timeout():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    if not room or room['phase'] != 'answering':
        return jsonify({'ok': True, 'room': room})
    if room['mode'] == 'standard':
        setter = room['players'][room['setter_idx'] % len(room['players'])]
        setter['score'] += 5
        room['last_awarded_to'] = setter['id']
    room['phase'] = 'review'
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': room})


@app.route('/api/contest', methods=['POST'])
def contest():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    if room and room['mode'] == 'standard':
        room['contest_pending'] = True
        room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': room})


@app.route('/api/resolve_contest', methods=['POST'])
def resolve_contest():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    if not room or not room.get('contest_pending'):
        return jsonify({'ok': False}), 400
    accept = bool(data.get('accept_guesser'))
    setter = room['players'][room['setter_idx'] % len(room['players'])]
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
    return jsonify({'ok': True, 'room': room})


@app.route('/api/next_round', methods=['POST'])
def next_round():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(str(data.get('code') or '').upper())
    if not room:
        return jsonify({'ok': False}), 404
    if room['current_round'] >= room['total_rounds']:
        room['phase'] = 'gameover'
    else:
        room['current_round'] += 1
        if room['mode'] == 'standard' and room['players']:
            room['setter_idx'] = (room['setter_idx'] + 1) % len(room['players'])
        room['question'] = ''
        room['answer'] = ''
        room['hint'] = ''
        room['submissions'] = {}
        room['contest_pending'] = False
        room['phase'] = 'asking'
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': room})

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
<title>Double Sage — Online Multiplayer Trivia & Word Game</title>
<meta name="description" content="Play Double Sage online! Create live multiplayer trivia rooms with friends, battle Sage Bot slo, or iport cstom question packs">
<script src="https://jsdelivr.net" defer></script>
<script src="/packs.js?v=6" defer></script>
<style>
  :root { --bg:#090d16; --card:#121826; --card2:#1a2234; --accent:#38bdf8; --gold:#facc15; --green:#22c55e; --red:#ef4444; --text:#f8fafc; --muted:#94a3b8; }
  * { box-sizing:border-box; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; }
  body { margin:0; background:var(--bg); color:var(--text); min-height:100vh; padding-bottom:40px; }
  header { background:#0f172a; border-bottom:1px solid #1e293b; padding:10px 14px; display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:8px; position:sticky; top:0; z-index:50; }
  .brand { font-weight:900; font-size:18px; color:var(--gold); letter-spacing:0.5px; }
  .controls { display:flex; flex-wrap:wrap; align-items:center; gap:6px; }
  .pill { background:#1e293b; color:#e2e8f0; border:1px solid #334155; padding:5px 10px; border-radius:999px; font-size:12px; cursor:pointer; font-weight:600; }
  .container { max-width:640px; margin:14px auto; padding:0 12px; }
  .card { background:var(--card); border:1px solid #1e293b; border-radius:16px; padding:16px; margin-bottom:14px; box-shadow:0 10px 25px rgba(0,0,0,0.35); }
  h2, h3 { margin:0 0 10px 0; }
  label { display:block; font-size:12px; color:var(--muted); margin:10px 0 4px; font-weight:600; }
  input, select, textarea { width:100%; background:#0b1120; border:1px solid #334155; color:var(--text); padding:10px 12px; border-radius:10px; font-size:15px; outline:none; }
  .btn { width:100%; padding:12px; border:none; border-radius:12px; font-size:15px; font-weight:800; cursor:pointer; margin-top:10px; }
  .btn-primary { background:linear-gradient(135deg,#0284c7,#38bdf8); color:#04101d; }
  .btn-gold { background:linear-gradient(135deg,#eab308,#facc15); color:#1a1200; }
  .btn-green { background:var(--green); color:#041f0e; }
  .btn-red { background:var(--red); color:#fff; }
  .btn-dark { background:#1e293b; color:#e2e8f0; border:1px solid #334155; }
  .btn-sm { width:auto; padding:7px 12px; font-size:12px; margin-top:0; border-radius:8px; }
  .row { display:flex; gap:8px; align-items:center; }
  .row > * { flex:1; }
  .badge { display:inline-block; background:#1e293b; color:var(--accent); padding:4px 10px; border-radius:999px; font-size:12px; font-weight:700; }
  .hint-box { background:#0f172a; border:1px dashed var(--gold); color:var(--gold); padding:10px 12px; border-radius:10px; font-weight:700; font-size:14px; margin:10px 0; }
  .player-item { display:flex; justify-content:space-between; align-items:center; background:var(--card2); padding:10px 12px; border-radius:10px; margin-bottom:8px; }
  .timer-bar { font-size:22px; font-weight:900; color:var(--gold); text-align:center; background:#0f172a; padding:8px; border-radius:10px; margin-bottom:10px; }
  .hidden { display:none !important; }
  #introOverlay { position:fixed; inset:0; background:#050811; z-index:99999; display:flex; flex-direction:column; align-items:center; justify-content:center; padding:20px; text-align:center; }
  #introSlideImg { max-width:92%; max-height:62vh; border-radius:18px; box-shadow:0 12px 40px rgba(56,189,248,0.35); object-fit:contain; pointer-events:none; }
  #introTitle { margin-top:14px; font-size:22px; font-weight:900; color:var(--gold); pointer-events:none; }
  #skipIntroBtn { position:fixed; top:16px; right:16px; z-index:2147483647; cursor:pointer; background:var(--gold); color:#000; border:none; padding:10px 18px; border-radius:999px; font-weight:900; font-size:14px; }
  .modal-bg { position:fixed; inset:0; background:rgba(0,0,0,0.8); z-index:10000; display:flex; align-items:center; justify-content:center; padding:16px; }
  .modal-box { background:var(--card); border:1px solid #334155; border-radius:16px; max-width:520px; width:100%; max-height:85vh; overflow-y:auto; padding:18px; }
  .victory-poster { background:radial-gradient(circle at top,#1e293b 0%,#090d16 85%); border:2px solid var(--gold); border-radius:18px; padding:20px 16px; text-align:center; box-shadow:0 0 30px rgba(250,204,21,0.25); margin-bottom:14px; }
  .victory-trophy { font-size:52px; line-height:1.1; margin-bottom:6px; }
  .victory-title { font-size:13px; font-weight:800; letter-spacing:2px; color:var(--accent); text-transform:uppercase; }
  .victory-winner { font-size:28px; font-weight:900; color:var(--gold); margin:6px 0; }
  .victory-score-pill { display:inline-block; background:rgba(34,197,94,0.15); border:1px solid var(--green); color:var(--green); font-weight:900; font-size:16px; padding:6px 16px; border-radius:999px; margin:6px 0 12px; }
  .victory-share-box { background:#0b1120; border:1px solid #334155; border-radius:12px; padding:10px; text-align:left; margin-top:10px; }
  .tab-bar { display: flex; gap: 6px; background: #0b1120; padding: 6px; border-radius: 14px; border: 1px solid #1e293b; margin-bottom: 12px; }
  .tab-btn { flex: 1; background: transparent; color: var(--muted); border: none; padding: 10px 6px; border-radius: 10px; font-size: 13px; font-weight: 800; cursor: pointer; transition: 0.15s; }
  .tab-btn.active { background: linear-gradient(135deg, #0284c7, #38bdf8); color: #04101d; box-shadow: 0 4px 12px rgba(56,189,248,0.25); }
  .hero-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 14px; }
  .hero-btn {
    padding: 16px 12px; border-radius: 16px; border: 2px solid transparent;
    font-size: 15px; font-weight: 900; cursor: pointer; text-align: center;
    display: flex; flex-direction: column; align-items: center; gap: 4px; transition: 0.15s;
  }
  .hero-btn-solo { background: linear-gradient(135deg, #0284c7, #38bdf8); color: #04101d; box-shadow: 0 8px 20px rgba(56,189,248,0.28); }
  .hero-btn-multi { background: linear-gradient(135deg, #eab308, #facc15); color: #1a1200; box-shadow: 0 8px 20px rgba(250,204,21,0.25); }
  .hero-btn small { font-size: 11px; font-weight: 700; opacity: 0.85; }
  .audio-popover { background: #0f172a; border-bottom: 1px solid #1e293b; padding: 10px 14px; display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 8px; }
  @keyframes clashLeft { 0% { opacity: 0; transform: translateX(-55px) scale(0.8); } 75% { opacity: 1; transform: translateX(4px) scale(1.03); } 100% { opacity: 1; transform: translateX(0) scale(1); } }
  @keyframes clashRight { 0% { opacity: 0; transform: translateX(55px) scale(0.8); } 75% { opacity: 1; transform: translateX(-4px) scale(1.03); } 100% { opacity: 1; transform: translateX(0) scale(1); } }
  @keyframes sparkPop { 0%, 40% { opacity: 0; transform: scale(0.3); } 75% { opacity: 1; transform: scale(1.25); } 100% { opacity: 1; transform: scale(1); } }
  @keyframes sageBar { 0% { width: 0%; } 100% { width: 100%; } }
  .splash-bg { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0.18; filter: blur(2px); pointer-events: none; }
  .splash-card { position: relative; z-index: 2; max-width: 370px; width: 100%; padding: 26px 20px; border-radius: 24px; background: rgba(15, 23, 42, 0.9); border: 2px solid var(--gold); backdrop-filter: blur(8px); }
  .double-emblem-row { display: flex; align-items: center; justify-content: center; gap: 10px; margin-bottom: 14px; }
  .sage-face-frame { width: 82px; height: 82px; border-radius: 50%; overflow: hidden; flex-shrink: 0; background: #0f172a; }
  .sage-face-frame img { width: 100%; height: 100%; object-fit: cover; transform: scale(2.15); }
  .sage-face-left { border: 3px solid var(--accent); box-shadow: 0 0 22px rgba(56,189,248,0.55); animation: clashLeft 0.9s cubic-bezier(0.22, 1, 0.36, 1) forwards; }
  .sage-face-left img { object-position: 22% 28%; }
  .sage-face-right { border: 3px solid var(--gold); box-shadow: 0 0 22px rgba(250,204,21,0.55); animation: clashRight 0.9s cubic-bezier(0.22, 1, 0.36, 1) forwards; }
  .sage-face-right img { object-position: 78% 28%; }
  .clash-bolt { font-size: 28px; animation: sparkPop 1s ease-out forwards; }
  .splash-progress { width: 100%; height: 5px; background: #1e293b; border-radius: 999px; overflow: hidden; margin: 14px 0 16px; }
  .splash-fill { height: 100%; background: linear-gradient(90deg, var(--accent), var(--gold)); animation: sageBar 2.8s linear forwards; }
  @keyframes sageWinBounce { 0%, 100% { transform: translateY(0) scale(1); } 50% { transform: translateY(-5px) scale(1.08); } }
  @keyframes sageLoseShake { 0%, 100% { transform: translateX(0); } 25% { transform: translateX(-3px) rotate(-3deg); } 75% { transform: translateX(3px) rotate(3deg); } }
  .avatar-picker { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin: 6px 0 12px; }
  .avatar-opt { background: #0b1120; border: 2px solid #334155; border-radius: 14px; padding: 8px 4px; text-align: center; cursor: pointer; transition: 0.15s; color: var(--muted); font-size: 11px; font-weight: 800; }
  .avatar-opt.selected { border-color: var(--gold); background: #1e293b; color: var(--gold); box-shadow: 0 0 14px rgba(250,204,21,0.35); }
  .avatar-opt img { width: 52px; height: 52px; border-radius: 50%; display: block; margin: 0 auto 4px; border: 2px solid var(--accent); background: #0f172a; }
  .mini-avatar { width: 32px; height: 32px; border-radius: 50%; vertical-align: middle; margin-right: 8px; border: 2px solid var(--accent); background: #0f172a; transition: 0.2s; }
  .av-winning { border-color: var(--gold) !important; box-shadow: 0 0 14px rgba(250,204,21,0.65); animation: sageWinBounce 1.1s infinite ease-in-out; }
  .av-losing { border-color: var(--red) !important; box-shadow: 0 0 10px rgba(239,68,68,0.45); animation: sageLoseShake 1.4s infinite ease-in-out; }
  .bot-hud-av { width: 44px; height: 44px; border-radius: 50%; border: 2px solid var(--accent); display: block; margin: 0 auto 4px; background: #0f172a; }
  .victory-avatar { width: 96px; height: 96px; border-radius: 50%; border: 3px solid var(--gold); box-shadow: 0 0 28px rgba(250,204,21,0.6); margin: 0 auto 8px; display: block; background: #0f172a; animation: sageWinBounce 1.2s infinite ease-in-out; }
</style>
</head>
<body>

<div id="introOverlay" onclick="closeIntroNow()">
  <img class="splash-bg" src="/double_sage_battle.jpg" alt="" onerror="this.style.display='none'">
  <div class="splash-card">
    <div class="double-emblem-row">
      <div class="sage-face-frame sage-face-left">
        <img src="/double_sage_battle.jpg" alt="Left Sage" onerror="this.parentElement.style.display='none'">
      </div>
      <div class="clash-bolt">⚔️</div>
      <div class="sage-face-frame sage-face-right">
        <img src="/double_sage_battle.jpg" alt="Right Sage" onerror="this.parentElement.style.display='none'">
      </div>
    </div>
    <div style="font-size:11px;font-weight:800;letter-spacing:2.5px;color:var(--accent);text-transform:uppercase;">TWO MINDS • ONE CROWN</div>
    <div style="font-size:28px;font-weight:900;color:var(--gold);margin:4px 0;">DOUBLE SAGE</div>
    <div style="font-size:13px;color:#cbd5e1;">Outsmart Rivals • Beat The Clock • Claim Victory</div>
    <div class="splash-progress"><div class="splash-fill"></div></div>
    <button type="button" class="btn btn-gold" style="margin-top:0;font-size:16px;letter-spacing:0.5px;" onclick="closeIntroNow()">⚔️ TAP TO ENTER ARENA</button>
  </div>
</div>
<script>
  (function() {
    window.closeIntroNow = function() {
      var ov = document.getElementById('introOverlay');
      if (ov && ov.style.display !== 'none') {
        ov.style.display = 'none';
        if (window.startThemeAudio) {
          window.startThemeAudio();
        } else {
          var bg = document.getElementById('bgMusic');
          if (bg) bg.play().catch(function() {});
        }
      }
    };
    setTimeout(window.closeIntroNow, 2800);
  })();
</script>

<audio id="bgMusic" src="/theme.mp3" loop preload="metadata"></audio>
<header>
  <div class="brand">⚔️ DOUBLE SAGE</div>
  <div class="controls">
    <button class="pill" type="button" title="My Question Banks" onclick="openQBModal()">📚 QBs</button>
    <button class="pill" id="musicQuickIcon" type="button" title="Audio & Music Settings" onclick="toggleAudioBar()">🎵 Audio</button>
    <button class="pill" type="button" title="Creator Hub & Tournaments" onclick="toggleCreatorBar()">🏆 Hub</button>
    <button class="pill" type="button" title="How to Play" onclick="openHowToPlay()">❓ Rules</button>
  </div>
</header>

<div id="audioDrawer" class="audio-popover hidden">
  <button class="pill" id="musicToggleBtn" type="button" onclick="toggleMusic()">🎵 Music: ON</button>
  <button class="pill" id="voiceToggleBtn" type="button" onclick="toggleBotVoice()">🗣️ Voice: ON</button>
  <label class="pill" style="margin:0;display:inline-block;">
    📂 Load Song
    <input type="file" id="songUploadInput" accept="audio/*" style="display:none" onchange="handleSongUpload(this)">
  </label>
  <button class="pill hidden" id="resetThemeBtn" type="button" style="border-color:#38bdf8;color:#38bdf8;" onclick="resetDefaultTheme()">🔄 Default</button>
  <input type="range" id="volSlider" min="0" max="1" step="0.05" value="0.8" style="width:85px;padding:0;" oninput="setMasterVol(this.value)">
</div>
<div class="container">
  <div id="homeView">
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

    <div class="hero-actions">
      <button class="hero-btn hero-btn-solo" type="button" onclick="document.getElementById('tabPanelSolo').classList.remove('hidden');document.getElementById('multiArenaWrapper').classList.add('hidden');">
        <span>🤖 Quick Play vs. Sage Bot</span>
        <small>Instant Solo Duel</small>
      </button>
      <button class="hero-btn hero-btn-multi" type="button" onclick="var s=document.getElementById('tabPanelSolo'),m=document.getElementById('multiArenaWrapper');if(s)s.classList.add('hidden');if(m)m.classList.remove('hidden');">
        <span>⚔️ Create / Join Room</span>
        <small>Play With Friends (2–10)</small>
      </button>
    </div>





    <div id="tabPanelSolo" class="card" style="border:1px solid var(--accent);">
      <h2 style="color:var(--accent);">🤖 Solo Duel Settings</h2>
      <label>Choose Your Sage Avatar</label>
      <div class="avatar-picker">
        <button type="button" class="avatar-opt selected" data-av="white_man" onclick="pickSageAvatar('white_man')"><img data-av-img="white_man" alt="White Man"><span>White Man</span></button>
        <button type="button" class="avatar-opt" data-av="white_woman" onclick="pickSageAvatar('white_woman')"><img data-av-img="white_woman" alt="White Lady"><span>White Lady</span></button>
        <button type="button" class="avatar-opt" data-av="black_man" onclick="pickSageAvatar('black_man')"><img data-av-img="black_man" alt="Black Man"><span>Black Man</span></button>
        <button type="button" class="avatar-opt" data-av="black_woman" onclick="pickSageAvatar('black_woman')"><img data-av-img="black_woman" alt="Black Lady"><span>Black Lady</span></button>
      </div>
       
 <div class="avatar-picker" data-avatar-picker="solo"></div>
      <div class="row">
        <div>
          <label>Question Pack</label>
          <select id="botPackSelect"></select>
        </div>
        <div>
          <label>Bot Level</label>
          <select id="botDiffSelect">
            <option value="rookie">Rookie</option>
            <option value="pro" selected>Pro</option>
            <option value="grandmaster">Grandmaster</option>
          </select>
        </div>
      <div class="row">
        <div>
          <label>Play Style</label>
          <select id="botStyleSelect" onchange="refreshModePackFilters()">
            <option value="trivia" selected>🧠 Trivia</option>
            <option value="spelling">🐝 Spelling Bee</option>
          </select>
        </div>
        <div>
          <label>Question Pack</label>
          <select id="botPackSelect"></select>
        </div>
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
            <option value="2">2</option>
            <option value="4">4</option>
            <option value="6" selected>6</option>
            <option value="8">8</option>
            <option value="10">10</option>
            <option value="12">12</option>
            <option value="14">14</option>
            <option value="16">16</option>
            <option value="18">18</option>
            <option value="20">20</option>
            <option value="22">22</option>
            <option value="24">24</option>
            <option value="26">26</option>
            <option value="28">28</option>
            <option value="30">30</option>
          </select>
        </div>
      </div>
      <button class="btn btn-primary" type="button" onclick="startBotMatch()">🚀 Start Solo Duel Now</button>
    </div>

    <div id="multiArenaWrapper" class="hidden">
      <div class="tab-bar">
        <button id="tabBtnCreate" class="tab-btn active" type="button" onclick="this.classList.add('active');document.getElementById('tabBtnJoin').classList.remove('active');document.getElementById('tabPanelCreate').classList.remove('hidden');document.getElementById('tabPanelJoin').classList.add('hidden');">🎮 Create Room</button>
        <button id="tabBtnJoin" class="tab-btn" type="button" onclick="this.classList.add('active');document.getElementById('tabBtnCreate').classList.remove('active');document.getElementById('tabPanelJoin').classList.remove('hidden');document.getElementById('tabPanelCreate').classList.add('hidden');">🔗 Join Room</button>
      </div>

      

      <div id="tabPanelCreate" class="card">
        <h2>🎮 Create Online Room</h2>
        <label>Your Name</label>
      <input id="hostNameInput" placeholder="Enter your name" maxlength="24">
      <label>Choose Your Sage Avatar</label>
      <div class="avatar-picker">
        <button type="button" class="avatar-opt selected" data-av="white_man" onclick="pickSageAvatar('white_man')"><img data-av-img="white_man" alt="White Man"><span>White Man</span></button>
        <button type="button" class="avatar-opt" data-av="white_woman" onclick="pickSageAvatar('white_woman')"><img data-av-img="white_woman" alt="White Lady"><span>White Lady</span></button>
        <button type="button" class="avatar-opt" data-av="black_man" onclick="pickSageAvatar('black_man')"><img data-av-img="black_man" alt="Black Man"><span>Black Man</span></button>
        <button type="button" class="avatar-opt" data-av="black_woman" onclick="pickSageAvatar('black_woman')"><img data-av-img="black_woman" alt="Black Lady"><span>Black Lady</span></button>
      </div>
            <div class="row">
        <div>
          <label>Mode</label>
          <select id="gameModeSelect" onchange="refreshModePackFilters()">
            <option value="standard">Standard (1v1 Duel)</option>
            <option value="umpire">Umpire (Up to 10)</option>
            <option value="spelling_duel">🐝 Spelling Bee (1v1 Voice)</option>
            <option value="spelling_umpire">🐝 Spelling Bee (Umpire Up to 10)</option>
          </select>
        </div>
        <div>
          <label>Category / Question Pack</label>
          <select id="createPackSelect"></select>
        </div>
      </div>
      <div class="row">
        <div>
          <label>Rounds</label>
          <select id="roundsInput">
            <option value="2">2</option>
            <option value="4">4</option>
            <option value="6" selected>6</option>
            <option value="8">8</option>
            <option value="10">10</option>
            <option value="12">12</option>
            <option value="14">14</option>
            <option value="16">16</option>
            <option value="18">18</option>
            <option value="20">20</option>
            <option value="22">22</option>
            <option value="24">24</option>
            <option value="26">26</option>
            <option value="28">28</option>
            <option value="30">30</option>
          </select>
        </div>
        <div>
          <label>Timer (s)</label>
          <input id="timerInput" type="number" value="30" min="10" max="120">
        </div>
      </div>
        <button class="btn btn-primary" type="button" onclick="createRoom()">🚀 Create Room</button>
      </div>

      <div id="tabPanelJoin" class="card hidden">
        <h2>🔗 Join Existing Room</h2>
         <label>Choose Your Sage Avatar</label>
      <div class="avatar-picker">
        <button type="button" class="avatar-opt selected" data-av="white_man" onclick="pickSageAvatar('white_man')"><img data-av-img="white_man" alt="White Man"><span>White Man</span></button>
        <button type="button" class="avatar-opt" data-av="white_woman" onclick="pickSageAvatar('white_woman')"><img data-av-img="white_woman" alt="White Lady"><span>White Lady</span></button>
        <button type="button" class="avatar-opt" data-av="black_man" onclick="pickSageAvatar('black_man')"><img data-av-img="black_man" alt="Black Man"><span>Black Man</span></button>
        <button type="button" class="avatar-opt" data-av="black_woman" onclick="pickSageAvatar('black_woman')"><img data-av-img="black_woman" alt="Black Lady"><span>Black Lady</span></button>
      </div>

 <div class="avatar-picker" data-avatar-picker="join"></div>
        <div class="row">
          <div>
            <label>Your Name</label>
            <input id="joinNameInput" placeholder="Enter your name" maxlength="24">
          </div>
          <div>
            <label>Room Code</label>
            <input id="joinCodeInput" placeholder="ABCD" maxlength="4" style="text-transform:uppercase;">
          </div>
        </div>
        <button class="btn btn-gold" type="button" onclick="joinRoom()">⚡ Join Room</button>
      </div>
    </div>

    <div id="creatorHubCard" class="card hidden" style="border:1px solid var(--gold);">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <h3 style="margin:0;color:var(--gold);">🏆 Tournaments & Creator Hub</h3>
        <button class="pill" type="button" onclick="toggleCreatorBar()">✕</button>
      </div>
      <p style="font-size:13px;color:var(--muted);margin:8px 0 10px;">Buy official Pro QB Packs, enter paid weekend tournaments, or support Double Sage.</p>
      <div id="creatorLinkDisplay" style="margin-bottom:8px;"></div>
      <div class="row">
        <input id="creatorUrlInput" placeholder="Paste Paystack / Selar / Flutterwave URL">
        <button class="btn btn-dark btn-sm" type="button" onclick="saveCreatorUrl()">Save Link</button>
      </div>
    </div>
  </div>  
  <div id="roomView" class="hidden">
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
        <div>
          <span class="badge" id="roomCodeBadge" style="font-size:15px;color:var(--gold);border:1px solid var(--gold);">ROOM: ----</span>
          <span class="badge" id="roomModeBadge">MODE</span>
        </div>
        <div style="display:flex;gap:6px;">
          <button class="btn btn-dark btn-sm" type="button" onclick="copyInviteLink()">🔗 Invite</button>
          <button class="btn btn-red btn-sm" type="button" onclick="confirmLeaveRoom()">🏠 Home</button>
        </div>
      </div>
      <div id="roundBadge" style="margin-top:8px;font-weight:800;color:var(--accent);">Round 1/6</div>
      <div id="scoreboardArea" style="margin-top:8px;"></div>
    </div>

    <div id="lobbyPhase" class="card hidden">
      <h3>⏳ Waiting in Lobby...</h3>
      <p style="font-size:13px;color:var(--muted);">Share the room code or invite link with friends (up to 10 players in Umpire Mode).</p>
      <button id="startMatchBtn" class="btn btn-green hidden" type="button" onclick="startMatch()">🔥 Start Match Now</button>
    </div>

    <div id="askingPhase" class="card hidden">
      <div id="askerControls" class="hidden">
        <h3 id="askerTitle" style="color:var(--gold);">✍️ Your Turn to Set a Question</h3>
        <div class="row">
          <div>
            <label>Pack</label>
            <select id="livePackSelect" onchange="syncLivePack()"></select>
          </div>
          <div>
            <label>Pick Specific</label>
            <select id="qbQuickSelect" onchange="pickFromQB()"></select>
          </div>
        </div>
        <button class="btn btn-dark btn-sm" type="button" style="margin:6px 0;" onclick="autoPickNextQuestion(false)">🎲 Auto-Pick Next Question</button>
        <div id="liveAiStatus" style="font-size:12px;color:var(--accent);margin-bottom:6px;"></div>
        <label>Question</label>
        <input id="liveQuestionInput" placeholder="Enter question or auto-pick above">
        <label>Secret Answer</label>
        <div class="row">
          <input id="liveAnswerInput" placeholder="Enter exact answer">
          <button class="btn btn-dark btn-sm" type="button" onclick="suggestAnswer('liveQuestionInput','liveAnswerInput','liveAiStatus')">✨ AI Suggest</button>
        </div>
        <button class="btn btn-green" type="button" onclick="sendQuestion()">🚀 Send Question to Players</button>
      </div>
      <div id="waitingAskerBox" class="hidden" style="text-align:center;padding:16px 0;">
        <div style="font-size:16px;font-weight:800;color:var(--accent);">⏳ Asker is preparing the question...</div>
        <div style="font-size:13px;color:var(--muted);margin-top:4px;">Get ready to answer fast!</div>
      </div>
    </div>

    <div id="answeringPhase" class="card hidden">
      <div class="timer-bar" id="countdownDisplay">⏱ 30s</div>
      <div class="q-box" id="activeQuestionText"></div>
      <button class="pill" type="button" style="margin-bottom:8px;" onclick="speakSageQuestion(document.getElementById('activeQuestionText').textContent.replace('❓ ', ''))">🔊 Read Question Again</button>
      <div class="hint-box" id="activeHintText"></div>
      <div id="guesserInputBox">
        <label>Your Answer</label>
        <input id="playerGuessInput" placeholder="Type your answer quickly...">
        <button class="btn btn-green" type="button" onclick="submitGuess()">✅ Submit Answer</button>
      </div>
      <div id="submittedWaitBox" class="hidden" style="text-align:center;padding:12px 0;"></div>
    </div>

    <div id="reviewPhase" class="card hidden">
      <h3>📊 Round Results</h3>
      <div style="background:#0b1120;padding:10px;border-radius:10px;margin-bottom:10px;">
        <span style="color:var(--muted);font-size:12px;">Correct Answer:</span><br>
        <b id="revealAnswerText" style="color:var(--green);font-size:18px;"></b>
      </div>
      <div id="submissionsList"></div>
      <div id="contestArea" class="hidden" style="margin-top:10px;">
        <button id="contestBtn" class="btn btn-dark btn-sm" type="button" onclick="contestRuling()">⚖️ Contest Answer (Request Setter Approval)</button>
        <div id="setterApprovalBox" class="hidden" style="background:#1e1b0d;border:1px solid var(--gold);padding:10px;border-radius:10px;margin-top:8px;">
          <div style="color:var(--gold);font-weight:800;margin-bottom:6px;">⚖️ Player contested the ruling! Accept their answer?</div>
          <div class="row">
            <button class="btn btn-green btn-sm" type="button" onclick="resolveContest(true)">✅ Accept (+5 pts)</button>
            <button class="btn btn-red btn-sm" type="button" onclick="resolveContest(false)">❌ Reject</button>
          </div>
        </div>
      </div>
      <button id="nextRoundBtn" class="btn btn-primary hidden" type="button" onclick="nextRound()">➡️ Next Round</button>
    </div>

    <div id="gameoverPhase" class="card hidden">
      <div id="mpVictoryPoster" class="victory-poster"></div>
      <h3 style="margin-top:14px;">🏅 Final Standings</h3>
      <div id="finalPodium"></div>
      <button id="mpRematchBtn" class="btn btn-green hidden" type="button" onclick="triggerMultiplayerRematch()">🔄 Play Rematch (Same Room)</button>
      <button class="btn btn-gold" type="button" onclick="finishAndGoHome()">🏠 Return to Home</button>
    </div>

    
  </div>
   
  <div id="botView" class="hidden">
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span class="badge" id="botRoundBadge">Round 1/5</span>
        <span class="badge" id="botDiffBadge" style="color:var(--gold);">🤖 PRO BOT</span>
        <button class="pill" type="button" style="border-color:var(--red);color:#fca5a5;" onclick="exitBotMatch()">🏠 Home</button>
      </div>
      <div style="display:flex;justify-content:space-around;text-align:center;margin-top:8px;">
        <div>
          <img id="botUserAvImg" class="bot-hud-av" alt="You">
          <div style="font-size:12px;color:var(--muted);">YOU</div>
          <div id="botPlayerScore" style="font-size:20px;font-weight:900;color:var(--green);">0 pts</div>
        </div>
        <div>
          <img id="botAiAvImg" class="bot-hud-av" alt="Sage Bot">
          <div style="font-size:12px;color:var(--muted);">SAGE BOT</div>
          <div id="botAiScore" style="font-size:20px;font-weight:900;color:var(--gold);">0 pts</div>
        </div>
      </div>
    </div>
    <div id="botAnsweringBox" class="card hidden">
      <div class="timer-bar" id="botTimerBar">⏱ 30s</div>
      <div style="font-size:18px;font-weight:800;margin-bottom:8px;" id="botQuestionText"></div>
      <button class="pill" type="button" style="margin-bottom:8px;" onclick="speakSageQuestion(botState && botState.currentQ)">🔊 Read Question Again</button>
      <div class="hint-box" id="botHintText"></div>
      <label>Your Answer</label>
      <input id="botUserGuessInput" placeholder="Type your answer before time runs out...">
      <button class="btn btn-green" type="button" onclick="submitBotUserGuess()">✅ Submit Answer</button>
    </div>

    <div id="botAskingBox" class="card hidden">
      <h3>✍️ Your Turn to Challenge Sage Bot!</h3>
      <div class="row" style="margin-bottom:6px;">
        <button class="btn btn-gold btn-sm" type="button" onclick="botAutoFillQuestion()">🎲 Auto-Pick From Pack</button>
      </div>
      <label>Question for Sage Bot</label>
      <input id="botCustomQInput" placeholder="Type a question or tap Auto-Pick">
      <label>Secret Answer</label>
      <div class="row">
        <input id="botCustomAInput" placeholder="Type secret answer">
        <button class="btn btn-gold btn-sm" type="button" onclick="suggestAnswer('botCustomQInput','botCustomAInput','botAiSuggestStatus')">✨ Suggest</button>
      </div>
      <div id="botAiSuggestStatus" style="font-size:12px;color:var(--accent);margin-top:4px;"></div>
      <button class="btn btn-primary" type="button" onclick="sendQuestionToBot()">📤 Challenge Sage Bot</button>
    </div>

    <div id="botThinkingBox" class="card hidden" style="text-align:center;">
      <h3 style="color:var(--gold);">🤖 Sage Bot is thinking...</h3>
      <p id="botThinkingHint" style="color:var(--muted);font-size:13px;"></p>
    </div>

    <div id="botReviewBox" class="card hidden">
      <h3>📊 Round Summary</h3>
      <div id="botResultBanner" style="font-size:16px;font-weight:800;margin-bottom:8px;"></div>
      <div style="background:#0f172a;padding:10px;border-radius:10px;margin-bottom:10px;">
        <div style="font-size:12px;color:var(--muted);">Secret Answer:</div>
        <div style="font-size:18px;font-weight:900;color:var(--green);" id="botRevealAnswer"></div>
      </div>
      <button id="botContestBtn" class="btn btn-red hidden" type="button" onclick="contestBotRuling()">⚖️ Contest Ruling (My Answer Was Right!)</button>
      <button class="btn btn-primary" type="button" onclick="nextBotRound()">➡️ Next Round</button>
    </div>
    <div id="botGameoverBox" class="hidden">
      <div id="botVictoryPoster" class="victory-poster"></div>
      <button class="btn btn-green" type="button" onclick="startBotMatch()">🔄 Play Rematch vs. Sage Bot</button>
      <button class="btn btn-gold" type="button" onclick="exitBotMatch()">🏠 Return to Home</button>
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
  <div class="modal-box">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
      <h2 style="color:var(--accent);margin:0;">📚 My QBs — Pro Pack Studio</h2>
      <button class="pill" type="button" onclick="document.getElementById('qbModal').classList.add('hidden')">✕</button>
    </div>

    <label>Active Question Pack</label>
    <div class="row">
      <select id="activePackSelect" onchange="switchActivePack(this.value)"></select>
      <button class="btn btn-primary btn-sm" type="button" onclick="createNewPack()">➕ New Pack</button>
      <button class="btn btn-red btn-sm" type="button" onclick="deleteActivePack()">🗑</button>
    </div>

    <label>Add Question to Current Pack</label>
    <input id="qbQInput" placeholder="Enter question">
    <div class="row" style="margin-top:6px;">
      <input id="qbAInput" placeholder="Enter answer">
      <button class="btn btn-gold btn-sm" type="button" onclick="suggestAnswer('qbQInput','qbAInput','qbAiStatus')">✨ Suggest</button>
    </div>
    <div id="qbAiStatus" style="font-size:12px;color:var(--accent);margin-top:4px;"></div>
    <button class="btn btn-primary btn-sm" type="button" style="margin-top:8px;" onclick="addQBItem()">➕ Save Question</button>

    <label>📊 Import Excel (.xlsx) or CSV (.csv) into Current Pack</label>
    <div class="row" style="margin-top:4px;">
      <label class="btn btn-primary btn-sm" style="text-align:center;margin:0;cursor:pointer;">
        📂 Upload Excel / CSV
        <input type="file" id="qbFileImport" accept=".csv,.xlsx,.xls" style="display:none" onchange="importQBSpreadsheet(this)">
      </label>
      <button class="btn btn-dark btn-sm" type="button" onclick="downloadSampleCSV()">📄 Sample CSV</button>
    </div>
    <div id="importStatusMsg" style="font-size:12px;color:var(--green);margin-top:4px;"></div>

    <label>🎟️ Unlock Pro QB Pack (NAIJA2026, FOOTYPRO, PARTYVIP, or DSPACK:...)</label>
    <div class="row">
      <input id="packCodeInput" placeholder="Paste pack code here">
      <button class="btn btn-green btn-sm" type="button" onclick="redeemPack()">Unlock</button>
    </div>

    <div id="exportSectionBox" style="margin-top:10px;background:#0b1120;padding:10px;border-radius:10px;border:1px solid #1e293b;">
      <label style="margin-top:0;display:flex;align-items:center;gap:6px;cursor:pointer;">
        <input type="checkbox" id="lockPackCheckbox" style="width:auto;">
        <span>🔒 Lock Pack from Buyer Re-Export (Commercial Protection)</span>
      </label>
      <button class="btn btn-gold btn-sm" type="button" style="margin-top:6px;" onclick="exportSellablePack()">📤 Export Sellable DSPACK Code</button>
      <textarea id="exportedPackBox" class="hidden" rows="2" style="margin-top:6px;font-size:11px;" readonly></textarea>
    </div>
    <div id="lockedPackNotice" class="hidden" style="margin-top:10px;font-size:12px;color:var(--gold);background:#1e293b;padding:8px 10px;border-radius:8px;">
      🔒 Commercial Pro Pack — Licensed for gameplay (Re-export disabled by creator).
    </div>

    <div class="row" style="margin-top:12px;">
      <input id="qbSearchInput" placeholder="🔍 Search questions in this pack..." oninput="renderQB()">
      <button class="btn btn-dark btn-sm" type="button" onclick="clearCurrentPack()">🧹 Clear Pack</button>
    </div>

    <div id="qbListContainer" style="margin-top:10px;"></div>
  </div>
</div>

<script src="/game.js?v=27" defer></script>
<script>
  (function() {
    var SAFE_PACKS = {
      naija: { name: '🇳🇬 Naija Culture & Entertainment', code: 'NAIJA2026', items: [
        { q: 'Which Nigerian artist won the inaugural Grammy for Best African Music Performance in 2024?', a: 'Tyla' },
        { q: 'What is the capital city of Nigeria?', a: 'Abuja' },
        { q: 'Which Nigerian movie became the first Nollywood film to gross over 1 billion naira?', a: 'A Tribe Called Judah' },
        { q: 'Which city is known as the Centre of Excellence in Nigeria?', a: 'Lagos' },
        { q: 'Who is the Nigerian Afrobeats star behind the album Made in Lagos?', a: 'Wizkid' },
        { q: 'Which Nigerian sprinter set the women\'s 100m hurdles world record of 12.12 seconds?', a: 'Tobi Amusan' },
        { q: 'What is the name of Nigeria\'s film industry?', a: 'Nollywood' },
        { q: 'Which Nigerian author wrote Things Fall Apart?', a: 'Chinua Achebe' }
      ]},
      football: { name: '⚽ Football & Sports Pro', code: 'FOOTYPRO', items: [
        { q: 'Which country won the 2022 FIFA World Cup in Qatar?', a: 'Argentina' },
        { q: 'Who is the all-time top goalscorer in UEFA Champions League history?', a: 'Cristiano Ronaldo' },
        { q: 'Which Nigerian striker won the 2023 CAF African Footballer of the Year award?', a: 'Victor Osimhen' },
        { q: 'Which English club has won the most Premier League titles?', a: 'Manchester United' },
        { q: 'How many players are on the pitch for one football team during a standard match?', a: '11' },
        { q: 'Which country won the 2023 Africa Cup of Nations hosted in Ivory Coast?', a: 'Ivory Coast' },
        { q: 'Who holds the record for the most Ballon d\'Or awards won?', a: 'Lionel Messi' },
        { q: 'Which stadium is the home ground of Real Madrid?', a: 'Santiago Bernabeu' }
      ]},
      party: { name: '🎉 Party & General Knowledge VIP', code: 'PARTYVIP', items: [
        { q: 'What is the largest planet in our solar system?', a: 'Jupiter' },
        { q: 'How many continents are there on Earth?', a: '7' },
        { q: 'What is the chemical symbol for gold?', a: 'Au' },
        { q: 'Which ocean is the largest on Earth?', a: 'Pacific Ocean' },
        { q: 'How many days are in a leap year?', a: '366' },
        { q: 'What is the fastest land animal in the world?', a: 'Cheetah' },
        { q: 'Which gas do plants absorb from the atmosphere during photosynthesis?', a: 'Carbon dioxide' },
        { q: 'What is 50 percent of 250?', a: '125' }
      ]},
      spelling: { name: '🐝 Spelling Bee Pro (25 Words)', code: 'SPELLPRO', items: [
        { q: 'Accommodate — The hotel can accommodate two hundred guests.', a: 'Accommodate' },
        { q: 'Entrepreneur — A young Nigerian entrepreneur launched the tech hub.', a: 'Entrepreneur' },
        { q: 'Conscientious — She is a conscientious student who checks every detail.', a: 'Conscientious' },
        { q: 'Embarrassment — He blushed with embarrassment after forgetting the lyrics.', a: 'Embarrassment' },
        { q: 'Rhythm — The talking drum kept a steady rhythm all night.', a: 'Rhythm' },
        { q: 'Occurrence — Rain in December is a rare occurrence here.', a: 'Occurrence' },
        { q: 'Privilege — Representing the country is a great privilege.', a: 'Privilege' },
        { q: 'Maintenance — Regular generator maintenance prevents sudden breakdowns.', a: 'Maintenance' },
        { q: 'Questionnaire — Please complete this short customer questionnaire.', a: 'Questionnaire' },
        { q: 'Pronunciation — Good pronunciation makes spoken English easy to follow.', a: 'Pronunciation' },
        { q: 'Mischievous — The mischievous puppy hid my left slipper.', a: 'Mischievous' },
        { q: 'Pharaoh — The ancient Egyptian pharaoh built a massive pyramid.', a: 'Pharaoh' },
        { q: 'Camouflage — Soldiers wear green camouflage in the forest.', a: 'Camouflage' },
        { q: 'Surveillance — Security cameras provide twenty-four-hour surveillance.', a: 'Surveillance' },
        { q: 'Silhouette — We saw the dark silhouette of palm trees at sunset.', a: 'Silhouette' }
      ]}
    };

    window.PRO_PACKS = Object.assign({}, SAFE_PACKS, window.PRO_PACKS || {});

    window.fillSafeDropdown = function(sel, onlySpelling) {
      if (!sel) return;
      var prev = sel.value;
      sel.innerHTML = '';
      var all = Object.assign({}, SAFE_PACKS, window.PRO_PACKS || {});
      Object.keys(all).forEach(function(k) {
        var isSp = (k === 'spelling' || k.indexOf('spell') !== -1);
        if (onlySpelling && !isSp) return;
        if (!onlySpelling && isSp) return;
        var opt = document.createElement('option');
        opt.value = 'pro:' + k;
        opt.textContent = all[k].name + ' (' + all[k].items.length + ')';
        sel.appendChild(opt);
      });
      if (prev && sel.querySelector('option[value="' + prev + '"]')) sel.value = prev;
    };

    window.refreshModePackFilters = function() {
      var soloSt = (document.getElementById('botStyleSelect') || {}).value || 'trivia';
      window.fillSafeDropdown(document.getElementById('botPackSelect'), soloSt === 'spelling');
      var mpMd = (document.getElementById('gameModeSelect') || {}).value || 'standard';
      window.fillSafeDropdown(document.getElementById('createPackSelect'), mpMd.indexOf('spelling') !== -1);
    };

    window.addEventListener('load', function() {
      window.refreshModePackFilters();
    });
    window.refreshModePackFilters();
  })();
</script>

</body>
</html>
"""

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 10000))
    app.run(host='0.0.0.0', port=port)



