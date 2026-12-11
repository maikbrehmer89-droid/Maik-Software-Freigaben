"""Repack only screen branding in the verified 1.3.64 application."""
from pathlib import Path
import hashlib,marshal,struct,types,sys,zipfile,zlib,dis
P=Path(__file__).parent
inp,out=map(Path,sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sys.version_info[:2]==(3,12)
assert sha(inp.read_bytes())=='8faa34a53c6348cfc38f9576ca0ad0c17417515abbe3468d85c6dac807617ed8'
with zipfile.ZipFile(inp) as z:data=z.read('CADDesigner2D.exe')
assert sha(data)=='dbee0ad501b3a092fb92256e90ed555dbcf9202907c0cf1a852cfaa4b21ca305'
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
        rows.append((key,r,payload));p+=r[0]
    assert p==end
    return base,rows,magic,pv,dll
def parts(rows):return {k.rstrip(b'\0'):(zlib.decompress(b) if r[4] else b) for k,r,b in rows}
def get(code,name):
    return next(c for c in code.co_consts if isinstance(c,types.CodeType) and c.co_name==name)
def replace(code,m):
    return code.replace(co_consts=tuple(m.get(c.co_name,c) if isinstance(c,types.CodeType) else c for c in code.co_consts))
import base64
base,rows,magic,pv,dll=unpack(data)
base,rows,magic,pv,dll=unpack(data)
before=parts(rows)
boot=b'M_M_Automotive_DXF_LCC_v9_10_133'
key_bin=b'mm_original_main.bin'
root=marshal.loads(before[boot])
assert before[boot].count(b'1.3.64')==2
root=marshal.loads(before[boot].replace(b'1.3.64',b'1.3.65'))
def with_assets(method,names):
    import base64
    key=lambda raw:struct.unpack_from(">II",raw,16)
    replacements={}
    for name in names:
        payload=(P/(name+'.png.b64')).read_text().strip()
        raw=base64.b64decode(payload,validate=True)
        assert raw[:8]==b'\x89PNG\r\n\x1a\n' and raw[25]==6
        replacements[key(raw)]=payload
    hits=set()
    const=[]
    for s in method.co_consts:
        if isinstance(s,str) and s.startswith('iVBORw0KGgo'):
            old=base64.b64decode(s,validate=True)
            size=key(old)
            if size in replacements:
                hits.add(size);s=replacements[size]
        const.append(s)
    assert hits==replacements.keys()
    return method.replace(co_consts=tuple(const))
shell=get(root,'_CombinedShell')
main=marshal.loads(before[key_bin])
app=get(main,'App')
root=replace(root,{shell.co_name:replace(shell,{'_draw_header':with_assets(get(shell,'_draw_header'),['logo_header','logo_header_small'])})})
main=replace(main,{app.co_name:replace(app,{'draw_watermark':with_assets(get(app,'draw_watermark'),['logo_canvas'])})})
updates={boot:marshal.dumps(root),key_bin:marshal.dumps(main)}
payload=bytearray(data[:base]);tbl=[]
for k,r,b in sorted(rows,key=lambda x:x[1][1]):
    n,_,_,raw,cmp,ty=r
    if (member:=k.rstrip(b'\0')) in updates:
        raw=len(updates[member])
        b=zlib.compress(updates[member],9) if cmp else updates[member]
    tbl.append(row.pack(n,len(payload)-base,len(b),raw,cmp,ty)+k);payload.extend(b)
tbl=b''.join(tbl);off=len(payload)-base
payload.extend(tbl);payload.extend(cookie.pack(magic,off+len(tbl)+cookie.size,off,len(tbl),pv,dll))
payload=bytes(payload);new_base,new_rows,*_=unpack(payload);after=parts(new_rows)
assert payload[:new_base]==data[:base] and before.keys()==after.keys()
assert {k for k in before if before[k]!=after[k]}==set(updates)
exe=out/'CADDesigner2D-1.3.65.exe';exe.write_bytes(payload)
asset=out/'Cut_Designer_Kombi_1.3.65.zip'
with zipfile.ZipFile(asset,'w',zipfile.ZIP_STORED) as f:
    info=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,11,11,36,0))
    info.create_system=0;info.external_attr=0x20;f.writestr(info,payload)
with zipfile.ZipFile(asset) as f:assert f.testzip() is None and f.namelist()==['CADDesigner2D.exe']
import json
(out/'candidate.json').write_text(json.dumps(dict(version='1.3.65',base_sha256=sha(data),
    exe_sha256=sha(payload),zip_sha256=sha(asset.read_bytes())),indent=2)+'\n')
print((out/'candidate.json').read_text())
