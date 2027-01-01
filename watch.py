"""Public Bilibili video retrieval for the native video tool. Python stdlib only."""
import argparse
import errno
import threading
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
SCRATCH = Path('/workspace/scratch')
TEMP = Path('/tmp')
WORKSPACE_ENV = 'CODEX_FLORA_CCA_WORKSPACE_CWD'
GIB = 1024 ** 3
STOP = 3 * GIB // 2
RESERVE = 64 * 1024 ** 2
WARN = 3 * GIB
SPACE_ERRORS = {errno.ENOSPC, errno.EDQUOT}
HISTORY_HINT = ('请回到曾用 Bili Watch 看视频的历史会话，逐个在不再需要缓存的会话中发送'
                '「清理视频缓存」。这只清理对应工作区，不会清理其他工作区。若仍不足，请检查其他云端文件。')


class Failure(Exception):
    def __init__(self, code, **details):
        super().__init__(code)
        self.details = details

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

def workspace():
    # Only accept a single observed scratch root, never its parent or a project.
    raw = os.environ.get(WORKSPACE_ENV)
    cwd = Path.cwd()
    candidate = Path(raw) if raw else cwd
    if SCRATCH not in candidate.parents:
        return None
    parts = candidate.relative_to(SCRATCH).parts
    if not parts or '..' in parts or (raw and len(parts) != 1):
        return None
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,127}', parts[0]):
        return None
    base = SCRATCH / parts[0]
    if SCRATCH in cwd.parents and cwd != base and base not in cwd.parents:
        raise Failure('WORKSPACE_MISMATCH')
    if base.resolve() != base:
        raise Failure('UNSAFE_CACHE')
    return base


def private_dir(path, create):
    if create:
        try:
            path.mkdir(mode=0o700, exist_ok=True)
        except FileExistsError:
            raise Failure('UNSAFE_CACHE')
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & 0o077):
        raise Failure('UNSAFE_CACHE')
    return path


def cache_location(create, temp_id):
    # Without a stable workspace identity, keep the temporary slot scoped to
    # a random handle returned to this chat. Never reopen v0.1.2's shared slot.
    if temp_id is not None:
        if not re.fullmatch('[0-9a-f]{32}', temp_id):
            raise Failure('INVALID_TEMP_ID')
    else:
        base = workspace()
        if base:
            try:
                parent = private_dir(base / '.bili-watch', create)
                root = private_dir(parent / 'cache', create)
                if not create or os.access(root, os.W_OK):
                    return root, {}
            except OSError as e:
                if not create or e.errno not in (errno.ENOENT, errno.EACCES, errno.EROFS):
                    raise
        if not create:
            raise Failure('NO_WORKSPACE')
        temp_id = secrets.token_hex(16)
    try:
        root = private_dir(TEMP / f'bili-watch-{os.getuid()}-{temp_id}', create)
    except OSError as e:
        if e.errno in SPACE_ERRORS:
            raise no_space(temporary=True) from e
        raise
    return root, {'temporary': True, 'temp_id': temp_id}


@contextmanager
def locked_cache(create=True, temp_id=None):
    import fcntl
    root, metadata = cache_location(create, temp_id)
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise Failure('UNSAFE_CACHE')
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield root, metadata
    finally:
        os.close(fd)


def space_message(temporary):
    if temporary:
        return '当前使用临时磁盘。请检查临时空间，或在可写的云端工作区重试。'
    return HISTORY_HINT


def no_space(free=None, temporary=False):
    if free is not None:
        msg = '当前磁盘可用空间低于 1.5 GiB，已暂停新下载。'
    else:
        msg = '下载或写入时磁盘空间不足或配额受限，本次未完成。'
    return Failure('INSUFFICIENT_SPACE', free_bytes=free, temporary=temporary,
                   message=msg + space_message(temporary))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def read_slot(root):
    try:
        index = root / 'current.json'
        info = index.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 16384:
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


def clean(token, temp_id=None):
    try:
        with locked_cache(False, temp_id) as (root, metadata):
            current = read_slot(root).get('token')
            if token != 'current' and token != current:
                raise Failure('NOT_OWNED')
            prune(root)
            (root / 'current.json').unlink(missing_ok=True)
            return {'cleaned': True, **metadata}
    except FileNotFoundError:
        if token != 'current':
            raise Failure('NOT_OWNED')
        return {'cleaned': False, 'empty': True}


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


def monitor_output(stream, full):
    # Drain both streams without saving URLs/logs, including split messages.
    tail = b''
    for block in iter(lambda: stream.read1(8192), b''):
        data = tail + block.lower()
        if any(marker in data for marker in (b'no space left', b'disk quota exceeded',
                b'enospc', b'edquot', '磁盘空间不足'.encode())):
            full.set()
        tail = data[-48:]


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
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    full=threading.Event()
    reader=threading.Thread(target=monitor_output,args=(proc.stdout,full),daemon=True)
    reader.start()
    deadline=time.monotonic()+480
    try:
        while proc.poll() is None:
            if full.is_set() or shutil.disk_usage(folder).free < RESERVE:
                raise OSError(errno.ENOSPC, 'No space left')
            if time.monotonic()>deadline:
                raise Failure('DOWNLOAD_TIMEOUT')
            try:
                if sum(p.lstat().st_size for p in folder.rglob('*'))>MAX*3:
                    raise Failure('WORKSPACE_LIMIT')
            except FileNotFoundError:
                pass
            time.sleep(.4)
        reader.join(timeout=1)
        if full.is_set():
            raise OSError(errno.ENOSPC, 'No space left')
        if proc.returncode:
            if shutil.disk_usage(folder).free < RESERVE:
                raise OSError(errno.ENOSPC, 'No space left')
            raise Failure('DOWNLOAD_FAILED')
    finally:
        if proc.poll() is None:
            try:
                os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        reader.join(timeout=1)
        if not reader.is_alive():
            proc.stdout.close()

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

def fetch(value, page, temp_id=None):
    bvid,page=parse(value,page)
    if platform.system()!='Linux' or platform.machine()!='x86_64':
        raise Failure('NEED_LINUX_X64')
    metadata = {}
    try:
        with locked_cache(temp_id=temp_id) as (root, metadata):
            state = read_slot(root)
            hit = lookup(root, state, bvid, page)
            free = None
            if hit:
                result = finish(root, hit)
            else:
                free = shutil.disk_usage(root).free
                if free < STOP:
                    raise no_space(free, bool(metadata))
                result = replace_slot(root, bvid, page)
            result.update(metadata)
            # Never turn a committed replacement into a failure on a stats error.
            try:
                free = shutil.disk_usage(root).free
            except OSError:
                pass
            result['free_bytes'] = free
            if free is not None and free < WARN:
                result['space_warning'] = 'LOW_SPACE'
                result['message'] = '当前磁盘可用空间低于 3 GiB。' + space_message(bool(metadata))
            return result
    except OSError as exc:
        if exc.errno in SPACE_ERRORS:
            raise no_space(temporary=bool(metadata) or temp_id is not None) from exc
        raise


def replace_slot(root, bvid, page):
    if not all(shutil.which(x) for x in ('ffmpeg','ffprobe')):
        raise Failure('MISSING_FFMPEG_OR_FFPROBE')
    if not os.access(BIN,os.X_OK) or hashlib.sha256(BIN.read_bytes()).hexdigest()!=SHA:
        raise Failure('INVALID_DOWNLOADER')
    token=secrets.token_hex(16)
    target = root / (token + '.mp4')
    folder = Path(tempfile.mkdtemp(dir=root, prefix='stage-'))
    try:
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
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    # Once committed, finish() removes the stage and any superseded media.
    # A cleanup failure is a warning, not a failed replacement.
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
    parser.add_argument('--temp-id')
    args=parser.parse_args()
    try:
        print(json.dumps(clean(args.clean,args.temp_id) if args.clean is not None else fetch(args.video,args.page,args.temp_id),ensure_ascii=False))
    except Exception as e:
        code=str(e) if isinstance(e,Failure) else type(e).__name__
        if isinstance(e,HTTPError): code='HTTP_'+str(e.code)
        if isinstance(e,subprocess.SubprocessError): code='DECODE_'+code
        print(json.dumps({'error':code, **getattr(e,'details',{})},ensure_ascii=False))
        sys.exit(1)
