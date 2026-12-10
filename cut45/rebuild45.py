"""Reconstruct the approved runtime and native CAD payload using a verified base."""
from pathlib import Path
import hashlib, json, struct, sys, zipfile, zlib
work=Path(sys.argv[1]) if len(sys.argv)>1 else Path.cwd()
assets=Path(__file__).parent
manifest=json.loads((assets/'candidate45.json').read_text())
d=(work/'CADDesigner2D-1.3.39.exe').read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(d)==manifest['base_sha256']
cookie=struct.Struct('!8sIIII64s')
entry=struct.Struct('!iIIIBc')
q=len(d)-cookie.size
magic,span,to,tl,pv,dll=cookie.unpack_from(d,q)
base=len(d)-span;at=base+to;rows=[]
while at<q:
    n,off,sz,raw,cmp,ty=entry.unpack_from(d,at)
    key=d[at+entry.size:at+n];at+=n
    rows.append([n,off,sz,raw,cmp,ty,key])
assert at==q and pv==312 and magic==b'MEI\x0c\x0b\x0a\x0b\x0e'
todo=dict(manifest['entries'])
out=bytearray(d[:base]);done=set()
for row in sorted(rows,key=lambda r:r[1]):
    n,off,sz,raw,cmp,ty,key=row
    tag=key.rstrip(b'\0').decode()
    data=d[base+off:base+off+sz]
    if tag in todo:
        patch=todo.pop(tag)
        data=(assets/patch['file']).read_bytes()
        assert cmp==1 and sha(data)==patch['sha256']
        raw=len(zlib.decompress(data));done.add(tag)
    row[1:4]=len(out)-base,len(data),raw
    out.extend(data)
assert not todo and len(done)==2
idx=len(out)-base
table=b''.join(entry.pack(*row[:-1])+row[-1] for row in rows)
out.extend(table)
out.extend(cookie.pack(magic,idx+len(table)+cookie.size,idx,len(table),pv,dll))
got=sha(out)
if manifest.get('exe_sha256'):assert got==manifest['exe_sha256']
exe=work/'CADDesigner2D-1.3.45.exe';exe.write_bytes(out)
asset=work/'Cut_Designer_Kombi_1.3.45.zip'
with zipfile.ZipFile(asset,'w',zipfile.ZIP_STORED) as f:
    info=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,10,12,0,0))
    info.create_system=0;info.external_attr=0x20
    f.writestr(info,out)
with zipfile.ZipFile(asset) as f:
    assert f.namelist()==["CADDesigner2D.exe"] and f.testzip() is None
got_zip=sha(asset.read_bytes())
if manifest.get('zip_sha256'):assert got_zip==manifest['zip_sha256']
print(got,got_zip)
