"""Bundle the tested native editor with the exact published 1.3.59 runtime."""
import hashlib, json, marshal, struct, sys, zipfile, zlib
from pathlib import Path
import base64
import zstandard
assert sys.version_info[:2] == (3,12)
zipin, out = map(Path, sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(zipin.read_bytes())=='5bf9fc11fc6063d7f618c925419505d3537504a00556eebf8d60315f47d1d436'
with zipfile.ZipFile(zipin) as z:
    data=z.read('CADDesigner2D.exe')
assert sha(data)=='ecf723b096a5f8c549b1c23e355a2145b684edafd5568fc4557125fedf11a716'
row=struct.Struct('!iIIIBc')
cookie=struct.Struct('!8sIIII64s')
def unpack(data):
    end=len(data)-cookie.size
    magic,span,to,tl,pv,dll=cookie.unpack_from(data,end)
    base=len(data)-span
    assert pv==312 and magic==b'MEI\x0c\x0b\x0a\x0b\x0e' and base+to+tl==end
    p=base+to;rows=[]
    while p<end:
        r=row.unpack_from(data,p)
        key=data[p+row.size:p+r[0]]
        payload=data[base+r[1]:base+r[1]+r[2]]
        rows.append((key,r,payload))
        p+=r[0]
    assert p==end
    return base,rows,magic,pv,dll
def parts(rows):
    return {k.rstrip(b'\0'):(zlib.decompress(b) if r[4] else b) for k,r,b in rows}
base,rows,magic,pv,dll=unpack(data)
before=parts(rows)
boot=b'M_M_Automotive_DXF_LCC_v9_10_133'
key=b'mm_integrated_updates\\mm_export_detour_bridge.py'
runtime=before[boot]
assert runtime.count(b'1.3.59')==2
root=marshal.loads(runtime.replace(b'1.3.59',b'1.3.60'))
native=b'CADDesignerEmbedded.exe'
assert sha(before[native])=='c12c73931808beeeef221fd80f1907b736a6ba98b05f099352380c7586acdc21'
dictionary=zstandard.ZstdCompressionDict(before[native],dict_type=zstandard.DICT_TYPE_RAWCONTENT)
patch=base64.b64decode(b''.join(p.read_bytes() for p in sorted(Path(__file__).parent.glob('editor-delta.part*'))),validate=True)
repair=zstandard.ZstdDecompressor(dict_data=dictionary,max_window_size=2048).decompress(patch)
assert sha(repair)=='bea3bfecf3f93525636797580a559593bb95ed4f18b1456483f6fa9c5accb368'
updates={boot:marshal.dumps(root),native:repair}
payload=bytearray(data[:base]);tbl=[]
for k,r,b in sorted(rows,key=lambda x:x[1][1]):
    n,_,_,raw,cmp,ty=r
    if (member:=k.rstrip(b'\0')) in updates:
        raw=len(updates[member])
        b=zlib.compress(updates[member],9) if cmp else updates[member]
    tbl.append(row.pack(n,len(payload)-base,len(b),raw,cmp,ty)+k)
    payload.extend(b)
tbl=b''.join(tbl);off=len(payload)-base
payload.extend(tbl)
payload.extend(cookie.pack(magic,off+len(tbl)+cookie.size,off,len(tbl),pv,dll))
payload=bytes(payload)
new_base,new_rows,*_=unpack(payload)
after=parts(new_rows)
assert payload[:new_base]==data[:base] and before.keys()==after.keys()
assert {k for k in before if before[k]!=after[k]}==set(updates)
exe=out/'CADDesigner2D-1.3.60.exe'
exe.write_bytes(payload)
asset=out/'Cut_Designer_Kombi_1.3.60.zip'
with zipfile.ZipFile(asset,'w',zipfile.ZIP_STORED) as f:
    info=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,10,14,0,0))
    info.create_system=0
    info.external_attr=0x20
    f.writestr(info,bytes(payload))
with zipfile.ZipFile(asset) as f:
    assert f.testzip() is None and f.namelist()==['CADDesigner2D.exe'] and sha(f.read('CADDesigner2D.exe'))==sha(payload)
(out/'candidate.json').write_text(json.dumps(dict(version='1.3.60',base_sha256=sha(data),
    exe_sha256=sha(payload),zip_sha256=sha(asset.read_bytes())),indent=2)+'\n')
print((out/'candidate.json').read_text())



