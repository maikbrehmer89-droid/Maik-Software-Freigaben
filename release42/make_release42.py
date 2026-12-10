from pathlib import Path
import hashlib,struct,zipfile,sys
run=Path(sys.argv[1]) if len(sys.argv)>1 else Path.cwd()
base_path=run/"CADDesigner2D-1.3.39.exe"
old_hash="7dd72dba67c01beb0013e9bd0559170d6fe05c46cf07ca548b0f228f8c665100"
new_hash="334956503be0af1837a0922546d6cc21621e2c40f9e8890ce49b2169c00b4004"
base=base_path.read_bytes()
assert hashlib.sha256(base).hexdigest()==old_hash
cookie=struct.Struct('!8sIIII64s')
entry=struct.Struct('!iIIIBc')
q=len(base)-cookie.size
magic,span,to,tl,pv,dll=cookie.unpack_from(base,q)
root=len(base)-span;cursor=root+to
while cursor<q:
 n,off,sz,raw,cmp,ty=entry.unpack_from(base,cursor)
 key=base[cursor+entry.size:cursor+n].rstrip(b'\0')
 cursor+=n
 if key==b'M_M_Automotive_DXF_LCC_v9_10_133':break
else:raise RuntimeError('missing runtime')
patch=(Path(__file__).parent/"patch-1.3.42.bin").read_bytes()
assert len(patch)>tl+cookie.size
chunk=patch[:-tl-cookie.size];tail=patch[-tl-cookie.size:]
edited=base[:root+off]+chunk+base[root+off+sz:root+to]+tail
assert hashlib.sha256(edited).hexdigest()==new_hash
exe=run/"CADDesigner2D-1.3.42.exe";exe.write_bytes(edited)
asset=run/"Cut_Designer_Kombi_1.3.42.zip"
with zipfile.ZipFile(asset,'w',zipfile.ZIP_STORED) as out:
 info=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,10,9,0,0))
 info.create_system=0
 info.external_attr=0x20
 out.writestr(info,edited)
with zipfile.ZipFile(asset) as f:
 assert f.namelist()==["CADDesigner2D.exe"] and f.testzip() is None
print(hashlib.sha256(asset.read_bytes()).hexdigest())
