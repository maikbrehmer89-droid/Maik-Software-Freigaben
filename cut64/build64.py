"""Repack only two modules of the published 1.3.62 application."""
from pathlib import Path
import hashlib,marshal,struct,types,sys,zipfile,zlib,dis
P=Path(__file__).parent
inp,out=map(Path,sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sys.version_info[:2]==(3,12)
assert sha(inp.read_bytes())=='3fccea54b3eaa05b5c0e3094e275c2bf78b8b5948d02b0a895ab55b1f71cb1f8'
with zipfile.ZipFile(inp) as z:data=z.read('CADDesigner2D.exe')
assert sha(data)=='0baec378c8ef226f1d39900b03e7f8b2859ad9b24097bfee55475438733120de'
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
before=parts(rows)
boot=b'M_M_Automotive_DXF_LCC_v9_10_133'
key_bin=b'mm_original_main.bin'
root=marshal.loads(before[boot])
assert before[boot].count(b'1.3.63')==2
root=marshal.loads(before[boot].replace(b'1.3.63',b'1.3.64'))
shell=get(root,'_CombinedShell')
main=marshal.loads(before[key_bin])
app=get(main,'App')
old_header=get(shell,'_draw_header')
old_mark=get(app,'draw_watermark')
plain=(P/'branding64.py').read_text(encoding='utf-8')
plain=plain.replace('__OLD_HEADER__',repr(marshal.dumps(old_header)))
for name,key in [('logo_header.png','__HEADER__'),('logo_header_small.png','__SMALL__'),('logo_canvas.png','__CANVAS__')]:
    plain=plain.replace(key,repr((P/(name+'.b64')).read_text().strip()))
new=compile(plain,'branding64.py','exec')
header=get(get(new,'_CombinedShell'),old_header.co_name)
mark=get(get(new,'App'),old_mark.co_name)
assert not (old_header.co_freevars or old_mark.co_freevars or header.co_freevars or mark.co_freevars)
assert header.co_argcount==old_header.co_argcount and mark.co_argcount==old_mark.co_argcount
root=replace(root,{shell.co_name:replace(shell,{header.co_name:header})})
main=replace(main,{app.co_name:replace(app,{mark.co_name:mark})})
updates={boot:marshal.dumps(root),key_bin:marshal.dumps(main)}
if len(sys.argv)>3:
    native=Path(sys.argv[3]).read_bytes()
    assert native[:2]==b'MZ'
    updates[b'CADDesignerEmbedded.exe']=native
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
exe=out/'CADDesigner2D-1.3.64.exe';exe.write_bytes(payload)
asset=out/'Cut_Designer_Kombi_1.3.64.zip'
with zipfile.ZipFile(asset,'w',zipfile.ZIP_STORED) as f:
    info=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,11,10,54,0))
    info.create_system=0;info.external_attr=0x20;f.writestr(info,payload)
with zipfile.ZipFile(asset) as f:assert f.testzip() is None and f.namelist()==['CADDesigner2D.exe']
import json
(out/'candidate.json').write_text(json.dumps(dict(version='1.3.64',base_sha256=sha(data),
    exe_sha256=sha(payload),zip_sha256=sha(asset.read_bytes())),indent=2)+'\n')
print((out/'candidate.json').read_text())
