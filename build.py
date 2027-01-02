"""Build the ChatGPT upload archive from this directory with Python 3."""
import hashlib
import shutil
import urllib.request
import zipfile
from pathlib import Path

root = Path('bili-watch')
skill = root / 'skills/bili-watch'
binary = skill / 'bin/BBDown-linux-x64'
expected = '16c9c99a780e3bc01c13eb1e1a9be23afb6146f4a3f03025998e9a22eb97a20f'
url = 'https://github.com/KaiHuaDou/BBDownNext/releases/download/v2.3.4/BBDown-linux-x64'
if binary.exists():
    data = binary.read_bytes()
else:
    with urllib.request.urlopen(url, timeout=90) as response:
        data = response.read()
if hashlib.sha256(data).hexdigest() != expected:
    raise ValueError('Unexpected BBDownNext checksum')
binary.parent.mkdir(parents=True, exist_ok=True)
binary.write_bytes(data)
binary.chmod(0o755)
files = {'assets/icon.png': root/'assets/icon.png',
         'plugin.json': root/'plugin.json', 'watch.py': skill/'scripts/watch.py',
         'SKILL.md': skill/'SKILL.md', 'LICENSE-BBDownNext': skill/'bin/LICENSE'}
with zipfile.ZipFile('bili-watch-0.1.4.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
    for source, target in files.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        archive.write(target, target.relative_to(root))
    info = zipfile.ZipInfo(binary.relative_to(root).as_posix())
    info.create_system = 3
    info.external_attr = 0o100755 << 16
    archive.writestr(info, data, zipfile.ZIP_DEFLATED)
