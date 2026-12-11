"""Package a large rectangular jobs on released 1.3.57."""
import hashlib, json, marshal, struct, sys, zipfile, zlib
from pathlib import Path
assert sys.version_info[:2] == (3,12)
zipin, out = map(Path, sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(zipin.read_bytes())=='7d1aa15db2d949303c33bac0ec51085a35adda5ed841da528415772d9b7ae25f'
with zipfile.ZipFile(zipin) as z:
    data=z.read('CADDesigner2D.exe')
assert sha(data)=='12831e3055efa0e8a9b17de3f1c3dd7edc7bfb56635de938abda02aa955dead6'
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
assert runtime.count(b'1.3.57')==2
root=marshal.loads(runtime.replace(b'1.3.57',b'1.3.58'))
import types
names={"_CombinedProgramNumbers":{"set_start","next_candidate","reserve"},
       "_CombinedShell":{"_wire_program_numbers","_next_program_text","_set_active_program","set_program_number","_lock_print_program_number"}}
def codes(cls):
    return {c.co_name:c for c in cls.co_consts if isinstance(c,types.CodeType)}
fixed=compile(Path(__file__).with_name('numbers58.py').read_text(encoding='utf-8'),root.co_filename,'exec')
old,patch=codes(root),codes(fixed)
assert set(patch)==set(names)
patched={}
for cls, methods in names.items():
    orig,new=codes(old[cls]),codes(patch[cls])
    assert set(new)==methods
    for name in methods:
        x,y=orig[name],new[name]
        assert x.co_varnames[:x.co_argcount+x.co_kwonlyargcount]==y.co_varnames[:y.co_argcount+y.co_kwonlyargcount] and x.co_freevars==y.co_freevars
    patched[cls]=old[cls].replace(co_consts=tuple(new.get(c.co_name,c) if isinstance(c,types.CodeType) else c for c in old[cls].co_consts))
final=root.replace(co_consts=tuple(patched.get(c.co_name,c) if isinstance(c,types.CodeType) else c for c in root.co_consts))
updates={boot:marshal.dumps(final)}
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
exe=out/'CADDesigner2D-1.3.58.exe'
exe.write_bytes(payload)
asset=out/'Cut_Designer_Kombi_1.3.58.zip'
with zipfile.ZipFile(asset,'w',zipfile.ZIP_STORED) as f:
    info=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,10,14,0,0))
    info.create_system=0
    info.external_attr=0x20
    f.writestr(info,bytes(payload))
with zipfile.ZipFile(asset) as f:
    assert f.testzip() is None and f.namelist()==['CADDesigner2D.exe'] and sha(f.read('CADDesigner2D.exe'))==sha(payload)
(out/'candidate.json').write_text(json.dumps(dict(version='1.3.58',base_sha256=sha(data),
    exe_sha256=sha(payload),zip_sha256=sha(asset.read_bytes())),indent=2)+'\n')
print((out/'candidate.json').read_text())



