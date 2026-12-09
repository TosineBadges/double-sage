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
        if not fname.lower().endswith('.docx'):
            return jsonify({'ok': False, 'error': 'Only .docx Word files are supported.'}), 400

        raw_bytes = f.read()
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
    old_pid = str(data.get('old_player_id') or '').strip()
    if old_pid:
        room['players'] = [p for p in room['players'] if p['id'] != old_pid]

    pid = 'p_' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    room['players'].append({
        'id': pid, 'name': name, 'avatar': str(data.get('avatar') or 'white_woman'), 'score': 0, 'total_time': 0.0, 'is_umpire': False
    })
    if not any(p['id'] == room['host_id'] for p in room['players']):
        room['host_id'] = pid
    room['updated_at'] = time.time()
    return jsonify({'ok': True, 'room': room, 'player_id': pid})

@app.route('/api/leave', methods=['POST'])
def leave_room():
    data = request.get_json(silent=True) or {}
    code = str(data.get('code') or '').strip().upper()
    pid = str(data.get('player_id') or '').strip()
    room = ROOMS.get(code)
    if not room:
        return jsonify({'ok': True})
    room['players'] = [p for p in room['players'] if p['id'] != pid]
    if not room['players']:
        ROOMS.pop(code, None)
    else:
        if room['host_id'] == pid:
            room['host_id'] = room['players'][0]['id']
        if room['asker_index'] >= len(room['players']):
            room['asker_index'] = 0
        room['updated_at'] = time.time()
    return jsonify({'ok': True})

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
<meta name="description" content="Play Double Sage online! Create live multiplayer trivia and spelling bee rooms with friends, battle Sage Bot, or import custom question packs">
<meta property="og:title" content="Double Sage — Live Multiplayer Trivia & Spelling Arena">
<meta property="og:description" content="Play Double Sage online! Create live multiplayer trivia and spelling bee rooms with friends, battle Sage Bot, or import custom question packs">
<meta property="og:type" content="website">
<meta name="twitter:card" content="summary_large_image">
<script src="https://jsdelivr.net" defer></script>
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
  <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;justify-content:space-between;">
    <button id="btnToggleMusic" class="pill" type="button" onclick="toggleAudioChannel('music')">🎵 Music: ON</button>
    <button id="btnToggleSfx" class="pill" type="button" onclick="toggleAudioChannel('sfx')">🔔 Game Sounds: ON</button>
    <button id="btnToggleVoice" class="pill" type="button" onclick="toggleAudioChannel('voice')">🗣️ Voice: ON</button>
  </div>
  <div style="display:flex;align-items:center;gap:8px;margin-top:8px;">
    <span style="font-size:12px;color:var(--muted);white-space:nowrap;">🔊 Volume</span>
    <input id="masterVolumeSlider" type="range" min="0" max="100" value="70" oninput="setMasterVolume(this.value)" style="margin:0;padding:0;accent-color:var(--gold);">
    <span id="masterVolumeLabel" style="font-size:12px;font-weight:800;color:var(--gold);min-width:34px;text-align:right;">70%</span>
  </div>
  <div style="display:flex;gap:6px;align-items:center;margin-top:8px;">
    <label class="pill" style="margin:0;display:inline-block;">
      📂 Load Song
      <input type="file" id="songUploadInput" accept="audio/*" style="display:none" onchange="handleSongUpload(this)">
    </label>
    <button class="pill hidden" id="resetThemeBtn" type="button" style="border-color:#38bdf8;color:#38bdf8;" onclick="resetDefaultTheme()">🔄 Default</button>
  </div>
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

    <!-- 1. AVATAR PICKER ALWAYS VISIBLE AT THE ONSET -->
    <div class="card" style="padding:12px;">
      <label style="margin-top:0;">1. Choose Your Sage Avatar</label>
      <div class="avatar-picker" style="margin-bottom:0;">
        <button type="button" class="avatar-opt selected" data-av="white_man" onclick="pickSageAvatar('white_man')"><img data-av-img="white_man" alt="White Man"><span>White Man</span></button>
        <button type="button" class="avatar-opt" data-av="white_woman" onclick="pickSageAvatar('white_woman')"><img data-av-img="white_woman" alt="White Lady"><span>White Lady</span></button>
        <button type="button" class="avatar-opt" data-av="black_man" onclick="pickSageAvatar('black_man')"><img data-av-img="black_man" alt="Black Man"><span>Black Man</span></button>
        <button type="button" class="avatar-opt" data-av="black_woman" onclick="pickSageAvatar('black_woman')"><img data-av-img="black_woman" alt="Black Lady"><span>Black Lady</span></button>
      </div>
    </div>

    <!-- 2. MAIN ARENA CHOICE -->
    <div class="hero-actions">
      <button id="btnArenaSolo" class="hero-btn hero-btn-solo" type="button" onclick="selectMainArena('solo')">
        <span>🤖 Quick Play vs. Sage Bot</span>
        <small>Instant Solo Duel</small>
      </button>
      <button id="btnArenaMulti" class="hero-btn hero-btn-multi" type="button" onclick="selectMainArena('multi')">
        <span>⚔️ Create / Join Room</span>
        <small>Play With Friends (2–10)</small>
      </button>
    </div>

    <!-- SOLO ARENA WIZARD -->
    <div id="soloWizardCard" class="card" style="border:1px solid var(--accent);">
      <h2 style="color:var(--accent);">🤖 Solo Duel vs. Sage Bot</h2>
      <label>Your Name (Optional — shown on Victory Card)</label>
      <input id="soloNameInput" placeholder="Enter your name or leave blank for YOU" maxlength="24" oninput="syncPlayerName(this.value)">
      <label>Step 1: Choose Category</label>
      <div class="tab-bar">
        <button id="soloCatTrivia" class="tab-btn active" type="button" onclick="setSoloCategory('trivia')">🧠 Trivia Mode</button>
        <button id="soloCatSpell" class="tab-btn" type="button" onclick="setSoloCategory('spelling')">🐝 Spelling Bee Mode</button>
      </div>
      <div class="row">
        <div>
          <label>Question / Word Pack</label>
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
          </select>
        </div>
      </div>
      <button class="btn btn-primary" type="button" onclick="startBotMatch()">🚀 Start Solo Duel Now</button>
    </div>

    <!-- MULTIPLAYER ARENA WIZARD -->
    <div id="multiWizardCard" class="card hidden" style="border:1px solid var(--gold);">
      <div class="tab-bar">
        <button id="tabBtnCreate" class="tab-btn active" type="button" onclick="setMultiAction('create')">🎮 Create Room</button>
        <button id="tabBtnJoin" class="tab-btn" type="button" onclick="setMultiAction('join')">🔗 Join Room</button>
      </div>

      <!-- CREATE ROOM FLOW -->
      <div id="tabPanelCreate">
        <label>Your Name</label>
        <input id="hostNameInput" placeholder="Enter your name" maxlength="24" oninput="syncPlayerName(this.value)">


        <label>Step 1: Choose Category</label>
        <div class="tab-bar">
          <button id="mpCatTrivia" class="tab-btn active" type="button" onclick="setMpCategory('trivia')">🧠 Trivia Mode</button>
          <button id="mpCatSpell" class="tab-btn" type="button" onclick="setMpCategory('spelling')">🐝 Spelling Bee Mode</button>
        </div>

        <label>Step 2: Choose Room Format</label>
        <div class="tab-bar">
          <button id="mpFmtStandard" class="tab-btn active" type="button" onclick="setMpFormat('standard')">⚔️ Standard (1v1)</button>
          <button id="mpFmtUmpire" class="tab-btn" type="button" onclick="setMpFormat('umpire')">🎙 Umpire (Up to 10)</button>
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
            </select>
          </div>
          <div>
            <label>Time / Round (s)</label>
            <input id="timerInput" type="number" value="30" min="10" max="120">
          </div>
        </div>
        <button class="btn btn-primary" type="button" onclick="createRoomWizard()">🚀 Create Room</button>
      </div>

      <!-- JOIN ROOM FLOW -->
      <div id="tabPanelJoin" class="hidden">
        <div class="row">
          <div>
            <label>Your Name</label>
            <input id="joinNameInput" placeholder="Enter your name" maxlength="24" oninput="syncPlayerName(this.value)">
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
      <button class="pill" type="button" style="margin-bottom:8px;" onclick="if(window.lastRoomData && (window.lastRoomData.mode||'').indexOf('spelling')!==-1){speakSpellingWord(window.lastRoomData.question, window.lastRoomData.answer);}else{speakSageQuestion(document.getElementById('activeQuestionText').textContent.replace('❓ ', ''));}">🔊 Hear Word / Question Again</button>
      <div class="hint-box" id="activeHintText"></div>
      <div id="guesserInputBox">
        <label>Your Answer</label>
        <div class="row">
          <input id="playerGuessInput" placeholder="Type or tap 🎤 to speak..." autocomplete="off">
          <button id="mpMicBtn" class="btn btn-dark" type="button" title="Speak Answer" onclick="startVoiceAnswer('mp')" style="max-width:52px;padding:10px;">🎤</button>
        </div>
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
      <div id="pilitusBossHud" class="hidden" style="background:#1c1917;border:1px solid #ef4444;border-radius:10px;padding:8px 10px;margin-bottom:8px;">
        <div style="display:flex;justify-content:space-between;font-size:12px;font-weight:900;color:#f87171;margin-bottom:4px;">
          <span>👹 BOSS PILITUS (12s BLITZ)</span>
          <span id="pilitusHpText">100% HP</span>
        </div>
        <div style="background:#0f172a;height:10px;border-radius:6px;overflow:hidden;border:1px solid #450a0a;margin-bottom:8px;">
          <div id="pilitusHpFill" style="width:100%;height:100%;background:linear-gradient(90deg,#dc2626,#facc15);transition:width 0.35s;"></div>
        </div>
        <canvas id="pilitusTableCanvas" width="380" height="145" style="width:100%;max-width:380px;background:#090d16;border:1px solid #450a0a;border-radius:8px;display:block;margin:0 auto;"></canvas>
      </div>
    <div style="font-size:18px;font-weight:800;margin-bottom:8px;" id="botQuestionText"></div>
      <button class="pill" type="button" style="margin-bottom:8px;" onclick="replayBotAudio()">🔊 Hear Word / Question Again</button>
      <div class="hint-box" id="botHintText"></div>
      <label>Your Answer</label>
      <div class="row">
        <input id="botUserGuessInput" placeholder="Type or tap 🎤 to speak..." autocomplete="off">
        <button id="botMicBtn" class="btn btn-dark" type="button" title="Speak Answer" onclick="startVoiceAnswer('bot')" style="max-width:52px;padding:10px;">🎤</button>
      </div>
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
      <select id="newPackTypeSelect" style="max-width:125px;">
        <option value="trivia" selected>🧠 Trivia</option>
        <option value="spelling">🐝 Spelling</option>
      </select>
      <button class="btn btn-primary btn-sm" type="button" onclick="createNewPack()">➕ New Pack</button>
      <button class="btn btn-dark btn-sm" type="button" title="Rename Pack" onclick="renameActivePack()">✏️ Rename</button>
      <button class="btn btn-dark btn-sm" type="button" title="Download Pack as CSV" onclick="exportActivePackCsv()">📥 Export CSV</button>
      <button class="btn btn-red btn-sm" type="button" title="Delete Pack" onclick="deleteActivePack()">🗑</button>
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
      <button class="btn btn-dark btn-sm" type="button" onclick="downloadSampleCsv('spelling')">📥 Spelling CSV</button>
      <button class="btn btn-dark btn-sm" type="button" onclick="downloadSampleCsv('trivia')">📥 Trivia CSV</button>
    </div>
    <div style="font-size:11px;color:var(--muted);margin-top:4px;">💡 Tip: Select <b>🐝 Spelling</b> when creating a new pack so it automatically appears under Spelling Bee Mode!</div>

    <div style="margin-top:8px;padding:10px;border:1px dashed var(--accent);border-radius:10px;background:#0b1120;">
      <div style="font-size:12px;font-weight:800;color:var(--accent);margin-bottom:6px;">🧠 Sage AI Study Studio — Turn Word Notes into a Quiz</div>
      <label id="docAiUploadLabel" class="btn btn-primary btn-sm" style="display:block;text-align:center;cursor:pointer;margin:0;">
        📄 Upload MS Word (.docx) Study Material
        <input type="file" id="qbDocxImport" accept=".docx" style="display:none" onchange="importWordStudyDoc(this)">
      </label>
      <div id="docAiStatus" style="font-size:11px;color:var(--muted);margin-top:5px;">Upload lecture notes or a passage (.docx) and Sage Bot will formulate 15 Q&amp;As automatically.</div>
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
<!-- IDLE MYSTERY QB BOX -->
<button id="idleQbBoxBtn" type="button" onclick="openPilitusArena()" class="hidden" style="position:fixed;bottom:18px;right:18px;z-index:999;background:linear-gradient(135deg,#facc15,#ea580c);color:#0f172a;border:3px solid #fff;border-radius:16px;padding:12px 16px;font-weight:900;font-size:14px;box-shadow:0 0 25px rgba(250,204,21,0.85);cursor:pointer;animation:pulseBoss 1.2s infinite;">
  🎁 Mystery QB Box!
</button>
<style>
  @keyframes pulseBoss { 0%,100% { transform: scale(1); } 50% { transform: scale(1.08); } }
</style>
<!-- PILITUS 2-DOOR WALKABLE ARENA MODAL -->
<div id="pilitusArenaModal" class="hidden" style="position:fixed;inset:0;z-index:1000;background:rgba(2,6,23,0.94);display:flex;align-items:center;justify-content:center;padding:12px;">
  <div class="card" style="max-width:440px;width:100%;border:2px solid var(--gold);text-align:center;background:#0f172a;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
      <span style="font-weight:900;color:var(--gold);font-size:14px;">🏛️ HOUSE OF PILITUS</span>
      <button class="pill" type="button" onclick="closePilitusArena()">✕ Exit</button>
    </div>
    <div style="font-size:12px;color:#cbd5e1;margin-bottom:8px;">Hold D-Pad (or WASD / Arrows) to walk through a glowing door &amp; face <b>PILITUS</b>!</div>
    <canvas id="pilitusCanvas" width="380" height="230" style="width:100%;max-width:380px;background:#020617;border:2px solid #334155;border-radius:12px;display:block;margin:0 auto;"></canvas>
    <div style="display:grid;grid-template-columns:repeat(3,64px);gap:6px;justify-content:center;margin-top:10px;user-select:none;">
      <div></div>
      <button class="btn btn-dark btn-sm" type="button" onpointerdown="setArenaDir('up',true)" onpointerup="setArenaDir('up',false)" onpointerleave="setArenaDir('up',false)" onpointercancel="setArenaDir('up',false)">⬆️</button>
      <div></div>
      <button class="btn btn-dark btn-sm" type="button" onpointerdown="setArenaDir('left',true)" onpointerup="setArenaDir('left',false)" onpointerleave="setArenaDir('left',false)" onpointercancel="setArenaDir('left',false)">⬅️</button>
      <button class="btn btn-dark btn-sm" type="button" onpointerdown="setArenaDir('down',true)" onpointerup="setArenaDir('down',false)" onpointerleave="setArenaDir('down',false)" onpointercancel="setArenaDir('down',false)">⬇️</button>
      <button class="btn btn-dark btn-sm" type="button" onpointerdown="setArenaDir('right',true)" onpointerup="setArenaDir('right',false)" onpointerleave="setArenaDir('right',false)" onpointercancel="setArenaDir('right',false)">➡️</button>
    </div>
  </div>
</div>
<script src="/game.js?v=65" defer></script>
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
      if (res.ok) enterRoom(res.room, res.player_id);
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
</script>
</body>
</html>
"""

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 10000))
    app.run(host='0.0.0.0', port=port)



