"""Package a large rectangular jobs on released 1.3.55."""
import hashlib, json, marshal, struct, sys, zipfile, zlib
from pathlib import Path
assert sys.version_info[:2] == (3,12)
zipin, out = map(Path, sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(zipin.read_bytes())=='bcfd724e17d71f1119ca3b24a3eb392dd2b8f989121aa1b876f51cc4c4a44a67'
with zipfile.ZipFile(zipin) as z:
    data=z.read('CADDesigner2D.exe')
assert sha(data)=='b40fb7a2f10faebc1fd434902954cc15382ac02c3136b980a5860f9d255f43e8'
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
assert runtime.count(b'1.3.55')==2
root=marshal.loads(runtime.replace(b'1.3.55',b'1.3.56'))
import types
names=('_combined_mixed_search','_combined_wrap_contour_packing')
fixed=compile(Path(__file__).with_name('mixed_fast.py').read_text(encoding='utf-8'),root.co_filename,'exec')
patch={c.co_name:c for c in fixed.co_consts if isinstance(c,types.CodeType)}
assert set(patch)==set(names)
original={c.co_name:c for c in root.co_consts if isinstance(c,types.CodeType) and c.co_name in names}
assert set(original)==set(names)
for name in names:
    assert original[name].co_varnames[:original[name].co_argcount+original[name].co_kwonlyargcount]==patch[name].co_varnames[:patch[name].co_argcount+patch[name].co_kwonlyargcount]
new=root.replace(co_consts=tuple(patch.get(c.co_name,c) if isinstance(c,types.CodeType) else c for c in root.co_consts))
key_bin=b'mm_original_main.bin'
inner=marshal.loads(before[key_bin])
cls=next(c for c in inner.co_consts if isinstance(c,types.CodeType) and c.co_name=='App')
method=next(c for c in cls.co_consts if isinstance(c,types.CodeType) and c.co_name=='_pack_maxrects')
assert sha(method.co_code)=='015d1883711eaa5a909d9c8363ed62ad56cfcda6b68348e811725c5f2e42999d'
src=compile(Path(__file__).with_name('maxrects56.py').read_text(encoding='utf-8'),method.co_filename,'exec')
patch_cls=next(c for c in src.co_consts if isinstance(c,types.CodeType) and c.co_name=='App')
patch_method=next(c for c in patch_cls.co_consts if isinstance(c,types.CodeType) and c.co_name=='_pack_maxrects')
assert method.co_argcount==patch_method.co_argcount and method.co_varnames[:method.co_argcount]==patch_method.co_varnames[:patch_method.co_argcount]
new_cls=cls.replace(co_consts=tuple(patch_method if c is method else c for c in cls.co_consts))
new_inner=inner.replace(co_consts=tuple(new_cls if c is cls else c for c in inner.co_consts))
updates={boot:marshal.dumps(new),key_bin:marshal.dumps(new_inner)}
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
exe=out/'CADDesigner2D-1.3.56.exe'
exe.write_bytes(payload)
asset=out/'Cut_Designer_Kombi_1.3.56.zip'
with zipfile.ZipFile(asset,'w',zipfile.ZIP_STORED) as f:
    info=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,10,14,0,0))
    info.create_system=0
    info.external_attr=0x20
    f.writestr(info,bytes(payload))
with zipfile.ZipFile(asset) as f:
    assert f.testzip() is None and f.namelist()==['CADDesigner2D.exe'] and sha(f.read('CADDesigner2D.exe'))==sha(payload)
(out/'candidate.json').write_text(json.dumps(dict(version='1.3.56',base_sha256=sha(data),
    exe_sha256=sha(payload),zip_sha256=sha(asset.read_bytes())),indent=2)+'\n')
print((out/'candidate.json').read_text())



