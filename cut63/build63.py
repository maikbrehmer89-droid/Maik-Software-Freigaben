"""Repack only two modules of the published 1.3.62 application."""
from pathlib import Path
import hashlib,marshal,struct,types,sys,zipfile,zlib,dis
P=Path(__file__).parent
inp,out=map(Path,sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sys.version_info[:2]==(3,12)
assert sha(inp.read_bytes())=='9aa8868dbd6bae011ed2fb3961391cff96ce584890d55528e21adb8e0b42b49f'
with zipfile.ZipFile(inp) as z:data=z.read('CADDesigner2D.exe')
assert sha(data)=='02cc060b82a20f02a6398cacbcf9050764b898adf0fc2700028477331671ffcd'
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
base,rows,magic,pv,dll=unpack(data)
before=parts(rows)
boot=b'M_M_Automotive_DXF_LCC_v9_10_133'
key_bin=b'mm_original_main.bin'
root=marshal.loads(before[boot])
assert before[boot].count(b'1.3.62')==2
root=marshal.loads(before[boot].replace(b'1.3.62',b'1.3.63'))
old=get(root,'_combined_wrap_contour_packing')
assert not old.co_freevars
src=(P/'pockets63.py').read_text(encoding='utf-8').replace('__ORIGINAL_WRAPPER__',repr(marshal.dumps(old)))
new=get(compile(src,'pockets63.py','exec'),old.co_name)
assert new.co_argcount==old.co_argcount
root=replace(root,{old.co_name:new})
updates={boot:marshal.dumps(root)}
if (P/'drag63.py').exists():
    inner=marshal.loads(before[key_bin])
    cls=get(inner,'App')
    old_drag=get(cls,'_manual_position_valid')
    assert sha(old_drag.co_code)=='248ef2639b0eff35d17ee1e09d0dfad33c4e00370bc1aa50f5ff62e2e65adce2'
    drag=get(get(compile((P/'drag63.py').read_text(encoding='utf-8'),'drag63.py','exec'),'App'),old_drag.co_name)
    assert old_drag.co_argcount==drag.co_argcount and not drag.co_freevars
    init=get(cls,'__init__')
    assert sha(init.co_code)=='9a14ac61cbcc9a54549923e138c6ea68d29fd808ce4148abb23fde6985877dd0'
    ops=list(dis.get_instructions(init));marker=next(i for i,s in enumerate(ops) if s.opname=='STORE_ATTR' and s.argval=='gl_drag_enabled')
    load=ops[marker-5];false=next(i for i,x in enumerate(init.co_consts) if x is False)
    assert load.opname=='LOAD_CONST' and load.argval is True and load.offset==25780 and load.arg<256 and false<256
    code=bytearray(init.co_code);assert code[load.offset+1]==load.arg;code[load.offset+1]=false
    cls=replace(cls,{old_drag.co_name:drag,init.co_name:init.replace(co_code=bytes(code))})
    updates[key_bin]=marshal.dumps(replace(inner,{cls.co_name:cls}))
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
exe=out/'CADDesigner2D-1.3.63.exe';exe.write_bytes(payload)
asset=out/'Cut_Designer_Kombi_1.3.63.zip'
with zipfile.ZipFile(asset,'w',zipfile.ZIP_STORED) as f:
    info=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,11,8,55,0))
    info.create_system=0;info.external_attr=0x20;f.writestr(info,payload)
with zipfile.ZipFile(asset) as f:assert f.testzip() is None and f.namelist()==['CADDesigner2D.exe']
import json
(out/'candidate.json').write_text(json.dumps(dict(version='1.3.63',base_sha256=sha(data),
    exe_sha256=sha(payload),zip_sha256=sha(asset.read_bytes())),indent=2)+'\n')
print((out/'candidate.json').read_text())
