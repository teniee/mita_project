"""gen.py job.json            makes one clip with Google's video model and writes takes/<name>.mp4, .json (what was asked, what it cost)
A job: {"name", "prompt", "seconds", "resolution", "task"?, "images"?: [paths], "audio"?: [paths], "video"?: path, "previous"?: interaction id, "seed"?}
The key is added by the network proxy, this file never sees it. LIMIT is the most that may be spent in all without asking the owner."""
import base64, json, mimetypes, os, sys, time, urllib.error, urllib.request
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); URL = 'https://generativelanguage.googleapis.com/v1beta/interactions'; LIMIT = 10.0
RATE = {'360p': .023, '720p': .07, '1080p': .104, '4k': .209}   # dollars a second of video, Google's price list, December 2026
LEDGER = H + '/takes/ledger.jsonl'
def spent(): return sum(json.loads(l)['dollars'] for l in open(LEDGER)) if os.path.exists(LEDGER) else 0.
def part(p, kind): return {'type': kind, 'mime_type': {'.wav': 'audio/wav', '.mp3': 'audio/mp3'}.get(os.path.splitext(p)[1]) or mimetypes.guess_type(p)[0], 'data': base64.b64encode(open(p, 'rb').read()).decode()}
def call(url, body=None, wait=900):
    r = urllib.request.Request(url, None if body is None else json.dumps(body).encode(), {'Content-Type': 'application/json'})
    try: return json.load(urllib.request.urlopen(r, timeout=wait))
    except urllib.error.HTTPError as e: raise SystemExit(f'HTTP {e.code}: ' + e.read().decode(errors='replace')[:1500])
def videos(x):   # every video block of the answer, wherever it sits
    if isinstance(x, dict):
        if x.get('type') == 'video' and (x.get('data') or x.get('uri')): yield x
        for k, v in x.items():
            if k != 'input': yield from videos(v)
    elif isinstance(x, list):
        for v in x: yield from videos(v)
if __name__ == '__main__':
    j = json.load(open(sys.argv[1])); out = f"{H}/takes/{j['name']}"; assert not os.path.exists(out + '.mp4'), 'this take exists'; os.makedirs(H + '/takes', exist_ok=True)
    price = RATE[j['resolution']] * j['seconds']; have = spent(); print(f"spent {have:.2f} $, this take about {price:.2f} $"); assert have + price <= LIMIT, 'this would go over the limit that was agreed with the owner'
    inp = [{'type': 'text', 'text': j['prompt']}] + [part(p, 'image') for p in j.get('images', [])] + [part(p, 'audio') for p in j.get('audio', [])] + ([part(j['video'], 'video')] if j.get('video') else [])
    body = {'model': j.get('model', 'gemini-omni-1.2-flash'), 'input': inp, 'store': True, 'response_format': {'type': 'video', 'aspect_ratio': '9:16', 'resolution': j['resolution'], 'duration': f"{j['seconds']}s", 'delivery': 'inline'}, 'generation_config': {}}
    if j.get('task'): body['generation_config']['video_config'] = {'task': j['task']}
    if 'seed' in j: body['generation_config']['seed'] = j['seed']
    if j.get('previous'): body['previous_interaction_id'] = j['previous']
    if not body['generation_config']: del body['generation_config']
    t = time.time(); r = call(URL, body)
    while r.get('status') in ('in_progress', 'queued', 'running'): time.sleep(8); r = call(f"{URL}/{r['id']}")
    v = list(videos(r)); note = {**j, 'id': r.get('id'), 'status': r.get('status'), 'usage': r.get('usage'), 'took': round(time.time() - t)}
    if v:
        d = base64.b64decode(v[-1]['data']) if v[-1].get('data') else urllib.request.urlopen(v[-1]['uri'], timeout=600).read(); open(out + '.mp4', 'wb').write(d)
        open(LEDGER, 'a').write(json.dumps({'name': j['name'], 'dollars': price, 'usage': r.get('usage')}) + '\n')
    json.dump(note, open(out + '.json', 'w'), indent=1); print(out, r.get('status'), len(v), 'video', note['took'], 's', json.dumps(r.get('usage'))[:400])
    if not v: print(json.dumps(r)[:2500])
