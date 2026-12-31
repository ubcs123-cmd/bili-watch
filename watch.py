"""Public Bilibili video retrieval for the native video tool. Python stdlib only."""
import argparse
from contextlib import contextmanager
import tempfile
import stat
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

BIN = Path(__file__).resolve().parents[1] / 'bin' / 'BBDown-linux-x64'
SHA = '16c9c99a780e3bc01c13eb1e1a9be23afb6146f4a3f03025998e9a22eb97a20f'
MAX = 512_000_000
BV = r'BV[A-Za-z0-9]{10}'
ROOT = Path('/tmp')
class Failure(Exception):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def resolve_short(code):
    try:
        with build_opener(NoRedirect).open('https://b23.tv/'+code, timeout=12):
            raise Failure('SHORT_LINK')
    except HTTPError as e:
        with e:
            if e.code in (301,302,303,307,308):
                return e.headers.get('Location','')
            raise Failure('SHORT_LINK')

def parse(value, page=None):
    if len(value)>2048 or re.search(r'[\s\\]',value):
        raise Failure('INVALID_INPUT')
    p = None
    if re.fullmatch(BV,value):
        bvid = value
    else:
        u = urlsplit(value)
        if u.scheme=='https' and u.netloc=='b23.tv' and re.fullmatch('/[A-Za-z0-9]+/?',u.path):
            u = urlsplit(resolve_short(u.path.strip('/')))
        match = re.fullmatch('/video/('+BV+')/?',u.path)
        if u.scheme!='https' or u.netloc not in ('bilibili.com','www.bilibili.com','m.bilibili.com') or not match:
            raise Failure('INVALID_LINK')
        bvid = match[1]
        parts = parse_qs(u.query,keep_blank_values=True).get('p',[])
        if parts:
            if len(parts)!=1 or not re.fullmatch('[1-9][0-9]{0,8}',parts[0]):
                raise Failure('INVALID_PAGE')
            p=int(parts[0])
    if page is not None and (page<1 or page>999999999 or p and p!=page):
        raise Failure('INVALID_PAGE')
    return bvid, p or page or 1

@contextmanager
def locked_cache():
    # One slot per OS user in this execution environment.
    import fcntl
    root = ROOT / f'bili-watch-cache-{os.getuid()}'
    root.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise Failure('UNSAFE_CACHE')
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield root
    finally:
        os.close(fd)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def read_slot(root):
    try:
        index = root / 'current.json'
        if index.is_symlink():
            raise Failure('UNSAFE_CACHE')
        state = json.loads(index.read_text())
        if isinstance(state, dict) and isinstance(state.get('token'), str) and re.fullmatch('[0-9a-f]{32}', state['token']):
            return state
    except (FileNotFoundError, ValueError):
        pass
    return {}


def prune(root, keep=None):
    # Remove only artifacts with our exact naming scheme, including abandoned stages.
    for item in root.iterdir():
        if re.fullmatch('[0-9a-f]{32}[.]mp4', item.name) and item.stem != keep:
            item.unlink()
        elif re.fullmatch('stage-[a-z0-9_]{8}', item.name) and not item.is_symlink():
            shutil.rmtree(item)


def clean(token):
    with locked_cache() as root:
        current = read_slot(root).get('token')
        if token != 'current' and token != current:
            raise Failure('NOT_OWNED')
        prune(root)
        (root / 'current.json').unlink(missing_ok=True)
        return {'cleaned': True}


def lookup(root, state, bvid, page):
    if state.get('bvid') != bvid or state.get('page') != page:
        return None
    path = root / (state['token'] + '.mp4')
    try:
        info = path.lstat()
        if (stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and 12 <= info.st_size <= MAX and info.st_size == state.get('bytes')
                and digest(path) == state.get('sha256')):
            return dict(state, path=str(path), cached=True)
    except FileNotFoundError:
        pass
    return None


def download(folder, bvid, page, ffmpeg):
    pattern='<bvid>_<cid>_<pageNumber>'
    args=[str(BIN), bvid,'--get','av','--pages',str(page),'--mux','mpeg4',
          '--ffmpeg-path',ffmpeg,'--work-dir',str(folder),'--max-retry','0',
          '--no-force-http','--encoding-priority','avc,hevc,av1,m4a',
          '--file-pattern',pattern,'--multi-file-pattern',pattern]
    env={k:v for k,v in os.environ.items() if k.lower() in
         ('https_proxy','http_proxy','no_proxy','ssl_cert_file','ssl_cert_dir','lang','path')}
    env.update(HOME=str(folder),TMPDIR=str(folder),XDG_CONFIG_HOME=str(folder))
    proc=subprocess.Popen(args,cwd=folder,env=env,start_new_session=True,stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    deadline=time.monotonic()+480
    try:
        while proc.poll() is None:
            if time.monotonic()>deadline:
                raise Failure('DOWNLOAD_TIMEOUT')
            try:
                if sum(p.lstat().st_size for p in folder.rglob('*'))>MAX*3:
                    raise Failure('WORKSPACE_LIMIT')
            except FileNotFoundError:
                pass
            time.sleep(.4)
        if proc.returncode:
            raise Failure('DOWNLOAD_FAILED')
    finally:
        if proc.poll() is None:
            try:
                os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()

def validate(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink!=1:
        raise Failure('MEDIA_MISSING')
    size=path.stat().st_size
    if not 12<=size<=MAX:
        raise Failure('MEDIA_SIZE')
    args=['-v','error','-protocol_whitelist','file','-f','mov']
    info=json.loads(subprocess.check_output(['ffprobe',*args,'-show_entries',
        'stream=codec_type:format=duration','-of','json',str(path)],timeout=25,stderr=subprocess.DEVNULL))
    if not {'video','audio'} <= {s['codec_type'] for s in info['streams']}:
        raise Failure('MISSING_TRACK')
    duration=float(info['format']['duration'])
    if not 0<duration<float('inf'):
        raise Failure('DURATION_MISMATCH')
    subprocess.run(['ffmpeg','-nostdin','-xerror',*args,'-i',str(path),'-map','0:v:0',
        '-map','0:a:0','-f','null','-'],check=True,timeout=300,stderr=subprocess.DEVNULL)
    return size,duration

def fetch(value,page):
    bvid,page=parse(value,page)
    if platform.system()!='Linux' or platform.machine()!='x86_64':
        raise Failure('NEED_LINUX_X64')
    with locked_cache() as root:
        state = read_slot(root)
        hit = lookup(root, state, bvid, page)
        if hit:
            return finish(root, hit)
        return replace_slot(root, bvid, page)


def replace_slot(root, bvid, page):
    if not all(shutil.which(x) for x in ('ffmpeg','ffprobe')):
        raise Failure('MISSING_FFMPEG_OR_FFPROBE')
    if not os.access(BIN,os.X_OK) or hashlib.sha256(BIN.read_bytes()).hexdigest()!=SHA:
        raise Failure('INVALID_DOWNLOADER')
    token=secrets.token_hex(16)
    target = root / (token + '.mp4')
    with tempfile.TemporaryDirectory(dir=root, prefix='stage-') as stage:
        folder = Path(stage)
        download(folder,bvid,page,shutil.which('ffmpeg'))
        files=list(folder.glob('*.mp4'))
        if len(files)!=1:
            raise Failure('MEDIA_MISSING')
        path=files[0]
        match=re.fullmatch(bvid+r'_([0-9]+)_0*'+str(page)+r'\.mp4',path.name)
        if not match:
            raise Failure('PAGE_MISMATCH')
        size,duration=validate(path)
        state = dict(token=token, bvid=bvid, page=page, cid=int(match[1]),
                     duration=duration, bytes=size, sha256=digest(path))
        pending = folder / 'next.json'
        pending.write_text(json.dumps(state))
        os.replace(path, target)
        try:
            # Atomic commit. Until this succeeds, the old index and MP4 stay valid.
            os.replace(pending, root / 'current.json')
        except OSError:
            target.unlink()
            raise
    result = dict(state, path=str(target), cached=False)
    return finish(root, result)


def finish(root, result):
    try:
        prune(root, result['token'])
    except OSError:
        result['warning'] = 'CLEANUP_INCOMPLETE'
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    choice=parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('video',nargs='?')
    choice.add_argument('--clean', nargs='?', const='current')
    parser.add_argument('--page',type=int)
    args=parser.parse_args()
    try:
        print(json.dumps(clean(args.clean) if args.clean is not None else fetch(args.video,args.page),ensure_ascii=False))
    except Exception as e:
        code=str(e) if isinstance(e,Failure) else type(e).__name__
        if isinstance(e,HTTPError): code='HTTP_'+str(e.code)
        if isinstance(e,subprocess.SubprocessError): code='DECODE_'+code
        print(json.dumps({'error':code}))
        sys.exit(1)
