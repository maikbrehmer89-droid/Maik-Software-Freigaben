from pathlib import Path
import sys, hashlib, zipfile, json, zlib
root,out=map(Path,sys.argv[1:]); digest=lambda b:hashlib.sha256(b).hexdigest()
raw=(out/'base.zip').read_bytes()
assert digest(raw)=='d0b7921e3a14505f21ff626dceeac6efa4b53ca450e155a79bc1eb93d4a22dd9'
with zipfile.ZipFile(out/'base.zip') as z:
    assert z.namelist()==['CADDesigner2D.exe']
    baseline=z.read('CADDesigner2D.exe')
p=json.loads((root/'layout.json').read_text(encoding='ascii'))
assert digest(baseline)=='8a74be781d9f5dfaa1ae9637ef14080bc3e49cb94c8d1494621628b90045ba7d'==p['baseline_sha256']
literal=b''.join((root/f'package-{i}.bin').read_bytes() for i in range(5))
assert len(literal)==712562 and digest(literal)=='55fa5fe46dcf56d2413fa88a24ae65da9e5ba2a95b35317794de25f6238b7c7a'==p['literal_sha256']
l=zlib.decompress(literal)
assert len(l)==767257==p['literal_raw_size']
assert 1<=len(p['parts'])<=32
for k,a,n in p['parts']:
    assert k in (-1,0) and n>0 and a>=0 and a+n<=len(baseline if k==0 else l)
exe=b''.join((baseline if k==0 else l)[a:a+n] for k,a,n in p['parts'])
assert len(exe)==126026569==p['size']
assert exe.startswith(b'MZ') and digest(exe)=='f98f2cb934d1f6215a0c5a63931ec8c4cef6dd1dc3ff31ba2337d0f085aea6a3'==p['candidate_sha256']
with (out/'verified.exe').open('xb') as f:f.write(exe)
zi=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,20,0,0,0))
zi.create_system=3;zi.external_attr=(0o100644<<16);zi.compress_type=zipfile.ZIP_STORED
asset=out/'Cut_Designer_Kombi_1.3.75.zip'
with zipfile.ZipFile(asset,'x') as q:q.writestr(zi,exe)
assert digest(asset.read_bytes())=='2258c4df678a5fc67ca6652a5e1fd7a3d6d60d422ef708077a330132dced5b6c'
print('Exact, single-file update archive verified.')
