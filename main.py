"""Fetches a signed bundle from a private Discord channel and runs it.

Settings: DISCORD_TOKEN (a bot that can read the channel), BUNDLE_CHANNEL (its id); and, where the same service stands ready in a second region,
HOST_KEY, HOST_ME and HOST_OTHER: when this address is shut out for long, the other service is resumed and this one suspended. The bundle is a zip in one or more
attachments named bundle.0, bundle.1 ... of one message that reads "CODE <hmac>": the HMAC-SHA256 of the zip, keyed with the token."""
import hashlib, hmac, http.server, io, json, os, runpy, sys, threading, time, urllib.error, urllib.request, zipfile

TOKEN, ROOM, HOME = os.environ['DISCORD_TOKEN'], os.environ['BUNDLE_CHANNEL'], os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app')


START = time.time()


def move():
    key, me, other = (os.environ.get(k) for k in ('HOST_KEY', 'HOST_ME', 'HOST_OTHER'))
    if not (key and me and other) or time.time() - START < 600: return
    print('this address is shut out; the other region takes over', flush=True)
    for i, what in ((other, 'resume'), (me, 'suspend')):
        try: urllib.request.urlopen(urllib.request.Request('https://api.render.com/v1/services/%s/%s' % (i, what), data=b'', method='POST', headers={'Authorization': 'Bearer ' + key, 'User-Agent': 'bundle-starter'}), timeout=30).read()
        except Exception as e: print('could not', what, type(e).__name__, flush=True); return


def get(url, **headers):
    """a page; a host that shares its address with others is sometimes told to wait by the far side, and waits as long as it is told"""
    for turn in range(40):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'DiscordBot (https://discord.com, 1.0)', **headers}), timeout=60) as a: return a.read()
        except urllib.error.HTTPError as e:
            body = e.read()[:200].decode('utf-8', 'replace').replace('\n', ' '); wait = e.headers.get('Retry-After') or '30'
            print('told', e.code, '| wait', wait, '|', e.headers.get('Server'), e.headers.get('X-RateLimit-Scope'), '|', body[:120], flush=True)
            if e.code in (401, 403, 404): raise
            wait = float(wait) if wait.replace('.', '').isdigit() else 30
            if wait > 300: move()
            time.sleep(min(max(wait, 5), 300))
        except Exception as e: print('fetching:', type(e).__name__, flush=True); time.sleep(10)
    sys.exit('no way through')


def bundle():
    before = ''
    for _ in range(10):
        page = json.loads(get('https://discord.com/api/v10/channels/%s/messages?limit=100%s' % (ROOM, before), Authorization='Bot ' + TOKEN))
        for m in page:
            if not m['content'].startswith('CODE '): continue
            parts = sorted((a for a in m['attachments'] if a['filename'].startswith('bundle.')), key=lambda a: int(a['filename'].split('.')[1]))
            raw = b''.join(get(a['url']) for a in parts)
            if hmac.compare_digest(hmac.new(TOKEN.encode(), raw, hashlib.sha256).hexdigest(), m['content'].split()[1]): return raw
            print('a bundle with a wrong signature was left out', flush=True)
        if len(page) < 100: break
        before = '&before=' + page[-1]['id']
    sys.exit('no bundle found')


class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(s): s.send_response(200); s.send_header('Content-Length', '6'); s.end_headers(); s.wfile.write(b'waking')
    def do_HEAD(s): s.send_response(200); s.end_headers()
    def log_message(s, *a): pass


if __name__ == '__main__':
    door = http.server.ThreadingHTTPServer(('0.0.0.0', int(os.environ.get('PORT', 10000))), Page); threading.Thread(target=door.serve_forever, daemon=True).start()
    while os.environ.get('PROBE'):                                                       # only looks how this address is received
        try:
            with urllib.request.urlopen(urllib.request.Request('https://discord.com/api/v10/users/@me', headers={'User-Agent': 'DiscordBot (https://discord.com, 1.0)', 'Authorization': 'Bot ' + TOKEN}), timeout=30) as r: print('probe', r.status, 'left', r.headers.get('X-RateLimit-Remaining'), flush=True)
        except urllib.error.HTTPError as e: print('probe', e.code, 'wait', e.headers.get('Retry-After'), flush=True)
        except Exception as e: print('probe', type(e).__name__, flush=True)
        time.sleep(float(os.environ['PROBE']))
    raw = bundle(); door.shutdown(); door.server_close(); os.makedirs(HOME, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for n in z.namelist():
            if not os.path.realpath(os.path.join(HOME, n)).startswith(os.path.realpath(HOME) + os.sep): sys.exit('a path leads out of the bundle')
        z.extractall(HOME)
    print('bundle of', len(raw), 'bytes unpacked', flush=True)
    os.chdir(HOME); sys.argv = ['host.py']; sys.path.insert(0, HOME); runpy.run_path(os.path.join(HOME, 'host.py'), run_name='__main__')
