"""Build the additive 1.3.67 package from the exact published 1.3.66."""
from pathlib import Path
import hashlib,marshal,struct,types,sys,zipfile,zlib,json
sha=lambda b:hashlib.sha256(b).hexdigest()
original,out=map(Path,sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
assert sys.version_info[:2]==(3,12)
assert sha(original.read_bytes())=="837f6acb1dcdaebded1a33dc5a5a57a2a2fdbe5554afba1a7e24957a5a349100"
with zipfile.ZipFile(original) as f:d=f.read("CADDesigner2D.exe")
assert sha(d)=="9d92ab3dbbdb4fe32e1e073e7cc0bc7e3b75c58f910bf03e57ec794f0718e3f9"
row=struct.Struct("!iIIIBc")
cookie=struct.Struct("!8sIIII64s")
def unpack(data):
    end=len(data)-cookie.size
    magic,span,to,tl,pv,dll=cookie.unpack_from(data,end)
    base=len(data)-span
    assert pv==312 and magic==b"MEI\x0c\x0b\x0a\x0b\x0e" and base+to+tl==end
    p=base+to;rows=[]
    while p<end:
        r=row.unpack_from(data,p)
        key=data[p+row.size:p+r[0]]
        payload=data[base+r[1]:base+r[1]+r[2]]
        rows.append((key,r,payload));p+=r[0]
    assert p==end
    return base,rows,magic,pv,dll
def parts(rows):return {k.rstrip(b"\0"):(zlib.decompress(b) if r[4] else b) for k,r,b in rows}
def get(code,name):
    return next(c for c in code.co_consts if isinstance(c,types.CodeType) and c.co_name==name)
def replace(code,old,new):
    assert sum(c is old for c in code.co_consts)==1
    return code.replace(co_consts=tuple(new if c is old else c for c in code.co_consts))
base,rows,magic,pv,dll=unpack(d)
before=parts(rows)
key=b"M_M_Automotive_DXF_LCC_v9_10_133"
native=b"CADDesignerEmbedded.exe"
assert sha(before[native])=="fbbd99971863b76e85502dd674a7bd1bcbc361100547d844f50cb5be53b68013"
assert before[key].count(b"1.3.66")==2
root=marshal.loads(before[key].replace(b"1.3.66",b"1.3.67"));shell=get(root,"_CombinedShell");old=get(shell,"_wire_program_numbers")
assert old.co_argcount==1 and not old.co_freevars
source=Path(__file__).with_name("slot_panel.py").read_text()
wrapper=f'''def _wire_program_numbers(self):
    import types,marshal,os
    types.FunctionType(marshal.loads({marshal.dumps(old)!r}),globals())(self)
    scope={{"__name__":"cad_slot_panel"}}
    exec(compile({source!r},"cad_slot_panel.py","exec"),scope)
    scope["install"](self)
    if os.environ.get("CAD_SLOT_QA")=="1":
        self.root.title(self.root.title()+" | Langloch-Test")
'''
f=get(compile(wrapper,old.co_filename,"exec"),old.co_name)
newroot=replace(root,shell,replace(shell,old,f))
payload=bytearray(d[:base]);tbl=[]
for k,r,b in sorted(rows,key=lambda x:x[1][1]):
    n,_,_,raw,cmp,ty=r
    if k.rstrip(b"\0")==key:
        code=marshal.dumps(newroot);raw=len(code)
        b=zlib.compress(code,9) if cmp else code
    tbl.append(row.pack(n,len(payload)-base,len(b),raw,cmp,ty)+k);payload.extend(b)
tbl=b"".join(tbl);off=len(payload)-base
payload.extend(tbl);payload.extend(cookie.pack(magic,off+len(tbl)+cookie.size,off,len(tbl),pv,dll))
payload=bytes(payload)
newbase,newrows,*_=unpack(payload)
after=parts(newrows)
assert payload[:newbase]==d[:base] and before.keys()==after.keys()
assert {k for k in before if before[k]!=after[k]}=={key}
assert before[native]==after[native]
exe=out/"CADDesigner2D-1.3.67.exe"
with exe.open("xb") as f:f.write(payload)
asset=out/"Cut_Designer_Kombi_1.3.67.zip"
with zipfile.ZipFile(asset,"x",zipfile.ZIP_STORED) as f:
    item=zipfile.ZipInfo("CADDesigner2D.exe",(2026,12,12,13,0,0))
    item.create_system=0;item.external_attr=0x20
    f.writestr(item,payload)
with zipfile.ZipFile(asset) as f:
    assert f.testzip() is None and f.namelist()==["CADDesigner2D.exe"]
    assert sha(f.read("CADDesigner2D.exe"))==sha(payload)
manifest=dict(version="1.3.67",base_sha256=sha(d),exe_sha256=sha(payload),zip_sha256=sha(asset.read_bytes()))
(out/"candidate.json").write_text(json.dumps(manifest),encoding="ascii")
print(manifest,"native byte-for-byte unchanged",sha(after[native]))
