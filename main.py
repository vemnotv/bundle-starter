"""Fetches a signed bundle from a private Discord channel and runs it.

Settings: DISCORD_TOKEN (a bot that can read the channel), BUNDLE_CHANNEL (its id). The bundle is a zip in one or more
attachments named bundle.0, bundle.1 ... of one message that reads "CODE <hmac>": the HMAC-SHA256 of the zip, keyed with the token."""
import hashlib, hmac, io, json, os, runpy, sys, time, urllib.request, zipfile

TOKEN, ROOM, HOME = os.environ['DISCORD_TOKEN'], os.environ['BUNDLE_CHANNEL'], os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app')


def get(url, **headers):
    for turn in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'DiscordBot (https://discord.com, 1.0)', **headers}), timeout=60) as a: return a.read()
        except Exception as e:
            print('fetching:', type(e).__name__, getattr(e, 'code', ''), flush=True)
            if turn == 5: raise
            time.sleep(5 * (turn + 1))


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


if __name__ == '__main__':
    raw = bundle(); os.makedirs(HOME, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for n in z.namelist():
            if not os.path.realpath(os.path.join(HOME, n)).startswith(os.path.realpath(HOME) + os.sep): sys.exit('a path leads out of the bundle')
        z.extractall(HOME)
    print('bundle of', len(raw), 'bytes unpacked', flush=True)
    os.chdir(HOME); sys.argv = ['host.py']; sys.path.insert(0, HOME); runpy.run_path(os.path.join(HOME, 'host.py'), run_name='__main__')
