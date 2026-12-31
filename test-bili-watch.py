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
with tempfile.TemporaryDirectory() as tmp:
    w.ROOT=Path(tmp)
    token='a'*32
    d=w.location(token)
    d.mkdir()
    for x in [token,'../tmp']:
        try:w.clean(x)
        except w.Failure:continue
        raise AssertionError(x)
    (d/'.owner').write_text(token)
    assert w.clean(token) and not d.exists()
    w.platform.system=lambda:'Linux'
    w.platform.machine=lambda:'x86_64'
    w.shutil.which=lambda x:x
    w.download=lambda *a:None
    try:w.fetch(b,None)
    except w.Failure as e:assert str(e)=='MEDIA_MISSING'
    else:raise AssertionError
    assert not list(w.ROOT.iterdir())
    w.download=lambda folder,*a:(folder/(b+'_123_002.mp4')).touch()
    try:w.fetch(b,1)
    except w.Failure as e:assert str(e)=='PAGE_MISMATCH'
    else:raise AssertionError
    w.validate=lambda path:(200,10)
    result=w.fetch(b,2)
    assert result['cid']==123 and w.clean(result['token'])
    assert not list(w.ROOT.iterdir())
with zipfile.ZipFile('bili-watch-0.1.1.zip') as z:
    assert not z.testzip()
    p='skills/bili-watch/bin/BBDown-linux-x64'
    assert hashlib.sha256(z.read(p)).hexdigest()==w.SHA and z.getinfo(p).external_attr>>16&0o111
print('passed')
