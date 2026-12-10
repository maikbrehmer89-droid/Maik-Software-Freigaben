"""Package a explicit sheet numbering on released 1.3.53."""
import hashlib, json, marshal, struct, sys, zipfile, zlib
from pathlib import Path
assert sys.version_info[:2] == (3,12)
zipin, out = map(Path, sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(zipin.read_bytes())=='98d6765c426613724a73cebd7fa2210a950d56ace6cbb193a03035915b935d34'
with zipfile.ZipFile(zipin) as z:
    data=z.read('CADDesigner2D.exe')
assert sha(data)=='bd97cf49c6830743cf363ec9a231d47c2026691b6319eac4f6e27f63139fc7d0'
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
assert runtime.count(b'1.3.53')==2
boot_updated=runtime.replace(b'1.3.53',b'1.3.54')
marshal.loads(boot_updated)
import types
names=('_format_plate_demand_line','_print_svg_for_plate','_preview_page_on_canvas','_native_print_page')
key_bin=b'mm_original_main.bin'
root=marshal.loads(before[key_bin])
def app(m):
    matches=[c for c in m.co_consts if isinstance(c,types.CodeType) and c.co_name=='App']
    assert len(matches)==1
    return matches[0]
def methods(m):
    return {c.co_name:c for c in app(m).co_consts if isinstance(c,types.CodeType) and c.co_name in names}
import base64
patch=marshal.loads(zlib.decompress(base64.b64decode(Path(__file__).with_name('methods54.b64').read_bytes())))
assert isinstance(patch,dict) and set(patch)==set(names)
assert all(isinstance(obj,types.CodeType) and obj.co_name==n for n,obj in patch.items())
cls=app(root)
# Keep source positions of all replaced methods within the original class
# so the packaged loader's top-level trace location is not affected.
replaced=cls.replace(co_consts=tuple(patch.get(c.co_name,c) if isinstance(c,types.CodeType) else c for c in cls.co_consts))
new=root.replace(co_consts=tuple(replaced if c is cls else c for c in root.co_consts))
updates={boot:boot_updated,key_bin:marshal.dumps(new)}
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
exe=out/'CADDesigner2D-1.3.54.exe'
exe.write_bytes(payload)
asset=out/'Cut_Designer_Kombi_1.3.54.zip'
with zipfile.ZipFile(asset,'w',zipfile.ZIP_STORED) as f:
    info=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,10,14,0,0))
    info.create_system=0
    info.external_attr=0x20
    f.writestr(info,bytes(payload))
with zipfile.ZipFile(asset) as f:
    assert f.testzip() is None and f.namelist()==['CADDesigner2D.exe'] and sha(f.read('CADDesigner2D.exe'))==sha(payload)
(out/'candidate.json').write_text(json.dumps(dict(version='1.3.54',base_sha256=sha(data),
    exe_sha256=sha(payload),zip_sha256=sha(asset.read_bytes())),indent=2)+'\n')
print((out/'candidate.json').read_text())



