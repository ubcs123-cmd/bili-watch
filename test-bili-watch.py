import sys, tempfile, hashlib, zipfile
from pathlib import Path
sys.path.insert(0,'bili-watch/skills/bili-watch/scripts')
import watch as w
b='BV1ZECMz5Err'
url='https://www.bilibili.com/video/'+b
assert w.parse(b)==(b,1)
assert w.parse(url+'/?p=2&ref=xx')==(b,2)
assert w.parse(url,3)==(b,3)
w.resolve_short=lambda code:url+'?p=4'
assert w.parse('https://b23.tv/abc123')==(b,4)
w.resolve_short=lambda code:'https://example.com/'
for x in [url+'?p=1&p=2',url+'?p=0','https://b23.tv/abc123',b+';echo',url+'?p=-1','https://evil.com/video/'+b]:
    try:w.parse(x)
    except w.Failure:continue
    raise AssertionError(x)
from unittest.mock import patch
hint='CODEX_FLORA_CCA_WORKSPACE_CWD'
with tempfile.TemporaryDirectory() as tmp, patch.object(Path,'cwd') as cwd, patch.dict(w.os.environ):
    base=Path(tmp).resolve()
    w.SCRATCH=base/'scratch'
    w.TEMP=base/'temp'
    w.TEMP.mkdir()
    A=w.SCRATCH/'A'
    B=w.SCRATCH/'B'
    A.mkdir(parents=True)
    B.mkdir()
    cwd.return_value=A
    from types import SimpleNamespace
    import errno
    def space(free): return SimpleNamespace(free=free)
    def expect(code, fn, *args):
        try:fn(*args)
        except w.Failure as e:
            assert str(e)==code, str(e)
            return e.details
        raise AssertionError(code)
    w.shutil.disk_usage=lambda p:space(w.WARN)
    assert w.clean('current')['empty'] and not list(A.iterdir())
    real_download=w.download
    w.platform.system=lambda:'Linux'
    w.platform.machine=lambda:'x86_64'
    w.shutil.which=lambda x:x
    calls=[]
    def download(folder,bvid,page,ffmpeg):
        calls.append((bvid,page))
        (folder/f'{bvid}_123_{page:03}.mp4').write_bytes(bytes([page])*200)
    w.download=download
    w.validate=lambda path:(path.stat().st_size,10)
    a=w.fetch(b,None)
    old=Path(a['path'])
    assert old.parent==A/'.bili-watch/cache' and 'space_warning' not in a
    assert old.exists() and not a['cached'] and a['cid']==123
    assert w.fetch(url+'?p=1&ref=x',None)['cached'] and len(calls)==1
    def fail(code):
        raise w.Failure(code)
    for fn,exc,code in [('download',lambda *a:None,'MEDIA_MISSING'),
                        ('download',lambda *a:fail('DOWNLOAD_FAILED'),'DOWNLOAD_FAILED'),
                        ('download',lambda d,*a:download(d,b,1,None),'PAGE_MISMATCH'),
                        ('validate',lambda p:fail('MISSING_TRACK'),'MISSING_TRACK')]:
        with patch.object(w,fn,exc):
            try:w.fetch(b,2)
            except w.Failure as e:assert str(e)==code
            else:raise AssertionError
        assert w.fetch(b,1)['cached'] and old.is_file()
    replace=w.os.replace
    def no_commit(src,dst):
        if dst.name=='current.json':raise OSError('commit')
        replace(src,dst)
    with patch.object(w.os,'replace',no_commit):
        try:w.fetch(b,2)
        except OSError as e:assert str(e)=='commit'
        else:raise AssertionError
    assert list(old.parent.glob('*.mp4'))==[old] and w.fetch(b,1)['cached']
    assert not list(old.parent.glob('stage-*'))
    second=w.fetch(b,2)
    assert not old.exists() and not second['cached']
    for bad in (a['token'],'../tmp'):
        try:w.clean(bad)
        except w.Failure:pass
        else:raise AssertionError
    assert w.fetch(b,2)['cached']
    new=w.fetch('BV1uJ411k7wy',2)
    assert not Path(second['path']).exists()
    Path(new['path']).write_bytes(b'x'*200)
    assert not w.fetch('BV1uJ411k7wy',2)['cached']
    assert w.clean('current') and not list(old.parent.iterdir())
    assert not w.fetch(b,1)['cached']
    assert w.clean('current')
    # Two chats see the same stale hint X. After a restart, both see A.
    X=w.SCRATCH/'X'
    X.mkdir()
    w.os.environ[hint]=str(X)
    av=Path(w.fetch(b,1)['path'])
    cwd.return_value=B
    bv=Path(w.fetch(b,2)['path'])
    assert av.is_file() and bv.parent==B/'.bili-watch/cache'
    assert av.parent==A/'.bili-watch/cache' and not list(X.iterdir())
    count=len(calls)
    w.os.environ[hint]=str(A)
    for current,part,video in [(A,1,av),(B,2,bv)]:
        cwd.return_value=current
        hit=w.fetch(b,part)
        assert hit['cached'] and Path(hit['path'])==video and len(calls)==count
    (bv.parent/'unrelated.txt').write_text('keep')
    assert w.clean('current')['cleaned'] and av.is_file() and not bv.exists()
    assert (bv.parent/'unrelated.txt').is_file()
    cwd.return_value=A
    assert w.fetch(b,1)['cached']
    with patch.object(w.shutil,'disk_usage',return_value=space(w.STOP-1)):
        count=len(calls)
        info=expect('INSUFFICIENT_SPACE',w.fetch,b,2)
        assert '历史会话' in info['message'] and info['free_bytes']==w.STOP-1
        cached=w.fetch(b,1)
        assert cached['cached'] and cached['space_warning']=='LOW_SPACE'
        assert len(calls)==count and av.is_file()
    for n in (w.STOP, w.WARN-1):
        with patch.object(w.shutil,'disk_usage',return_value=space(n)):
            got=w.fetch(b,2 if n==w.STOP else 1)
            assert not got['cached'] and got['space_warning']=='LOW_SPACE'
            assert '历史会话' in got['message']
    with patch.object(w.shutil,'disk_usage',side_effect=[space(w.WARN),space(w.WARN-1)]):
        assert w.fetch(b,2)['space_warning']=='LOW_SPACE'
    av=Path(w.fetch(b,1)['path'])
    for num in (errno.ENOSPC, errno.EDQUOT):
        for obj,attr in [(w,'download'),(w.os,'replace')]:
            with patch.object(obj,attr,side_effect=OSError(num,'full')):
                info=expect('INSUFFICIENT_SPACE',w.fetch,b,2)
                assert '历史会话' in info['message']
            assert av.is_file() and w.fetch(b,1)['cached']
            assert not list(av.parent.glob('stage-*'))
    def full_on_commit(src,dst):
        if dst.name=='current.json':
            raise OSError(errno.ENOSPC,'full')
        replace(src,dst)
    with patch.object(w.os,'replace',side_effect=full_on_commit):
        expect('INSUFFICIENT_SPACE',w.fetch,b,2)
    assert list(av.parent.glob('*.mp4'))==[av] and w.fetch(b,1)['cached']
    with patch.object(w,'prune',side_effect=OSError('busy')), patch.object(w.shutil,'disk_usage',return_value=space(w.STOP)):
        result=w.fetch(b,1)
        assert result['space_warning']=='LOW_SPACE' and result['warning']=='CLEANUP_INCOMPLETE'
    with patch.object(w.shutil,'disk_usage',side_effect=AssertionError):
        assert w.clean('current')['cleaned']

    # A nested task uses the same scratch root. Never follow a hint outside it.
    del w.os.environ[hint]
    cwd.return_value=A/'nested'
    assert w.workspace()==A
    w.os.environ[hint]=str(B)
    assert w.workspace()==A
    for invalid in [w.SCRATCH,A/'..'/'B',base,w.SCRATCH/'.invalid']:
        cwd.return_value=invalid
        assert w.workspace() is None
        expect('NO_WORKSPACE',w.clean,'current')
    cwd.return_value=A
    with patch.object(w.os,'access',side_effect=lambda p,mode: mode!=w.os.W_OK):
        temp=w.fetch(b,1)
        assert temp['temporary']
    legacy=w.TEMP/f'bili-watch-cache-{w.os.getuid()}'
    legacy.mkdir()
    keep=legacy/('a'*32+'.mp4')
    keep.write_bytes(b'old')
    cwd.return_value=base
    other=w.fetch(b,2)
    assert temp['temp_id']!=other['temp_id']
    assert w.fetch(b,1,temp['temp_id'])['cached']
    expect('NO_WORKSPACE',w.clean,'current')
    expect('INVALID_TEMP_ID',w.clean,'current','../tmp')
    w.clean('current',temp['temp_id'])
    assert not Path(temp['path']).exists() and Path(other['path']).exists() and keep.exists()
    w.clean('current',other['temp_id'])
    cwd.return_value=A
    av.parent.rmdir()
    av.parent.symlink_to(bv.parent)
    expect('UNSAFE_CACHE',w.clean,'current')
    expect('UNSAFE_CACHE',w.fetch,b,1)
    assert (bv.parent/'unrelated.txt').exists()
    # Exercise actual subprocess output handling, with no network.
    fake=base/'fake'
    fake.write_text('#!/bin/sh\necho "Disk quota exceeded" >&2\nexit 1\n')
    fake.chmod(0o700)
    with patch.object(w,'BIN',fake):
        try:real_download(base,b,1,'ffmpeg')
        except OSError as exc:assert exc.errno==errno.ENOSPC
        else:raise AssertionError
    fake.write_text('#!/bin/sh\nexec sleep 5\n')
    with patch.object(w,'BIN',fake), patch.object(w.shutil,'disk_usage',return_value=space(w.RESERVE-1)):
        try:real_download(base,b,1,'ffmpeg')
        except OSError as exc:assert exc.errno==errno.ENOSPC
        else:raise AssertionError
with zipfile.ZipFile('bili-watch-0.1.4.zip') as z:
    assert not z.testzip()
    manifest=w.json.loads(z.read('plugin.json'))
    assert manifest['version']=='0.1.4'
    ui=manifest['extensions']['com.openai']['interface']
    assert ui['logo']==ui['composerIcon']=='./assets/icon.png'
    icon=z.read('assets/icon.png')
    assert icon==Path('assets/icon.png').read_bytes() and len(icon)<=5*1024**2
    assert icon.startswith(b'\x89PNG\r\n\x1a\n')
    assert 48<=int.from_bytes(icon[16:20],'big')<=4096 and icon[16:20]==icon[20:24]
    for src,dest in [('SKILL.md','SKILL.md'),('watch.py','scripts/watch.py')]:
        assert z.read('skills/bili-watch/'+dest)==Path(src).read_bytes()
    p='skills/bili-watch/bin/BBDown-linux-x64'
    assert hashlib.sha256(z.read(p)).hexdigest()==w.SHA and z.getinfo(p).external_attr>>16&0o111
print('passed')
