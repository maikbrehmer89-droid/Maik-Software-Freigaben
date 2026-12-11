"""Bundle the tested native editor with the exact published 1.3.61 runtime."""
import types, hashlib, json, marshal, struct, sys, zipfile, zlib
from pathlib import Path
import base64
import zstandard
assert sys.version_info[:2] == (3,12)
zipin, out = map(Path, sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(zipin.read_bytes())=='9d62527b74a06453bf4e88920e7d7bbca2f130607822c4b896e39c7a6993bb9f'
with zipfile.ZipFile(zipin) as z:
    data=z.read('CADDesigner2D.exe')
assert sha(data)=='68e86800ee6049a85c64361d95ec6656a056822390f98e6f52e4d3c9dcab006a'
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
assert runtime.count(b'1.3.61')==2
names={
    'Cut Designer 1.3.61 + M&M Automotive':'CAD Designer 1.3.62 + M&M Automotive',
    'Cut Designer ':'CAD Designer ',
    'LCC → im Cut Designer öffnen':'LCC → im CAD Designer öffnen',
    'LCC im Cut Designer öffnen':'LCC im CAD Designer öffnen',
    'LCC im Cut Designer':'LCC im CAD Designer',
    '1.3.61':'1.3.62',
}
touched=set()
def rename(code):
    const=[]
    for c in code.co_consts:
        if isinstance(c, types.CodeType):c=rename(c)
        elif isinstance(c,str) and c in names:touched.add(c);c=names[c]
        const.append(c)
    return code.replace(co_consts=tuple(const))
root=rename(marshal.loads(runtime))
assert touched==set(names)
assert 'Cut Designer' not in names  # Preserve the existing archive path.

native=b'CADDesignerEmbedded.exe'
assert sha(before[native])=='13a36188d60cd2aa3f6f36e05619cd77a7f02d76f4d69d7c8a8d22813fafd348'
dictionary=zstandard.ZstdCompressionDict(before[native],dict_type=zstandard.DICT_TYPE_RAWCONTENT)
patch=base64.b64decode(b''.join(p.read_bytes() for p in sorted(Path(__file__).parent.glob('editor-delta.part*'))),validate=True)
repair=zstandard.ZstdDecompressor(dict_data=dictionary,max_window_size=2048).decompress(patch)
assert sha(repair)=='f4240692c17c27fed2c0b61a0cb518949620fd5c8232b275833c42d602cda73b'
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
exe=out/'CADDesigner2D-1.3.62.exe'
exe.write_bytes(payload)
asset=out/'Cut_Designer_Kombi_1.3.62.zip'
with zipfile.ZipFile(asset,'w',zipfile.ZIP_STORED) as f:
    info=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,10,14,0,0))
    info.create_system=0
    info.external_attr=0x20
    f.writestr(info,bytes(payload))
with zipfile.ZipFile(asset) as f:
    assert f.testzip() is None and f.namelist()==['CADDesigner2D.exe'] and sha(f.read('CADDesigner2D.exe'))==sha(payload)
(out/'candidate.json').write_text(json.dumps(dict(version='1.3.62',base_sha256=sha(data),
    exe_sha256=sha(payload),zip_sha256=sha(asset.read_bytes())),indent=2)+'\n')
print((out/'candidate.json').read_text())



