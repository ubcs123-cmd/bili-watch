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
with tempfile.TemporaryDirectory() as tmp:
    w.ROOT=Path(tmp)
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
with zipfile.ZipFile('bili-watch-0.1.2.zip') as z:
    assert not z.testzip()
    p='skills/bili-watch/bin/BBDown-linux-x64'
    assert hashlib.sha256(z.read(p)).hexdigest()==w.SHA and z.getinfo(p).external_attr>>16&0o111
print('passed')
