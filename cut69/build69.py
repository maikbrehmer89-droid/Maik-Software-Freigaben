"""Build the minimal CAD Designer Kombi 1.3.69 candidate from released 1.3.67."""
from pathlib import Path
import struct,hashlib,sys,zlib,zipfile,json,marshal,types

ROW=struct.Struct('!iIIIBc')
COOKIE=struct.Struct('!8sIIII64s')
ZIP_SHA="94f374ccd74fff987d5e123bf4e7ba30fe227b0ef775c597a18b6659eddf1fbb"
HOST_SHA="7957eb7df67733f8edd06c40311329e4716574154db129eec98e93a37f5f45b2"
KEY=b'CADDesignerEmbedded.exe'
HOST_VERSION=b'M_M_Automotive_DXF_LCC_v9_10_133'
def sha(x):return hashlib.sha256(x).hexdigest()
def unpack(data):
    end=len(data)-COOKIE.size
    magic,span,to,tl,pv,dll=COOKIE.unpack_from(data,end)
    base=len(data)-span
    assert pv==312 and magic==b"MEI\x0c\x0b\x0a\x0b\x0e" and base+to+tl==end
    p=base+to;rows=[]
    while p<end:
        r=ROW.unpack_from(data,p)
        key=data[p+ROW.size:p+r[0]]
        payload=data[base+r[1]:base+r[1]+r[2]]
        rows.append((key,r,payload));p+=r[0]
    assert p==end
    return base,rows,magic,pv,dll
def parts(rows):return {k.rstrip(b"\0"):(zlib.decompress(b) if r[4] else b) for k,r,b in rows}

orig,out=map(Path,sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
assert sys.version_info[:2]==(3,12)
assert sha(orig.read_bytes())==ZIP_SHA
with zipfile.ZipFile(orig) as z:d=z.read('CADDesigner2D.exe')
assert sha(d)==HOST_SHA
base,rows,magic,pv,dll=unpack(d)
before=parts(rows)
native=before[KEY]
assert hashlib.sha256(native).hexdigest()=="3e9772964009d352d64853e19f254f9990776b285bfa392d44489e1340309033"
assert before[HOST_VERSION].count(b"1.3.68")==2
root=marshal.loads(before[HOST_VERSION].replace(b"1.3.68",b"1.3.69"))
def get(c,n):
    return next(x for x in c.co_consts if isinstance(x,types.CodeType) and x.co_name==n)
def sub(c,prev,nxt):
    assert sum(x is prev for x in c.co_consts)==1
    return c.replace(co_consts=tuple(nxt if x is prev else x for x in c.co_consts))
shell=get(root,"_CombinedShell")
wrapper=get(shell,"_wire_program_numbers")
bad,=[x for x in wrapper.co_consts if isinstance(x,str) and 'def install(shell)' in x]
panel=Path(__file__).with_name('slot_inline.py').read_text(encoding="utf-8")
compile(panel,'slot_panel.py','exec')
corrected=sub(wrapper,bad,panel)
candidate=sub(root,shell,sub(shell,wrapper,corrected))
from native69 import make
patched=make(native)
updates={HOST_VERSION:marshal.dumps(candidate),KEY:patched}
payload=bytearray(d[:base]);tbl=[]
for k,r,b in sorted(rows,key=lambda x:x[1][1]):
    n,_,_,raw,cmp,ty=r
    if (name:=k.rstrip(b'\0')) in updates:
        change=updates[name]
        raw=len(change);b=zlib.compress(change,9) if cmp else change
    tbl.append(ROW.pack(n,len(payload)-base,len(b),raw,cmp,ty)+k);payload.extend(b)
tbl=b''.join(tbl);at=len(payload)-base
payload.extend(tbl);payload.extend(COOKIE.pack(magic,at+len(tbl)+COOKIE.size,at,len(tbl),pv,dll))
payload=bytes(payload)
new_base,new_rows,*_=unpack(payload)
after=parts(new_rows)
assert payload[:new_base]==d[:base] and before.keys()==after.keys()
assert {k for k in before if before[k]!=after[k]}==updates.keys()
assert all(after[k]==v for k,v in updates.items())
exe=out/'CADDesigner2D-1.3.69.exe'
with exe.open('xb') as f:f.write(payload)
asset=out/'Cut_Designer_Kombi_1.3.69.zip'
with zipfile.ZipFile(asset,'x',zipfile.ZIP_STORED) as f:
    item=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,14,12,0,0))
    item.create_system=0;item.external_attr=0x20
    f.writestr(item,payload)
with zipfile.ZipFile(asset) as f:
    assert f.testzip() is None and f.namelist()==['CADDesigner2D.exe']
    assert sha(f.read('CADDesigner2D.exe'))==sha(payload)
manifest=dict(version='1.3.69',base_sha256=sha(d),exe_sha256=sha(payload),
              zip_sha256=sha(asset.read_bytes()),editor_sha256=sha(patched))
(out/'candidate.json').write_text(json.dumps(manifest),encoding='ascii')
assert before[KEY]==native and after[KEY]==patched
print('Integrated CAD Designer 1.3.69 candidate (unpublished)',manifest)
