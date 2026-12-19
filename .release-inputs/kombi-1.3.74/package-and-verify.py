from pathlib import Path
import base64,gzip,hashlib,json,marshal,re,struct,types,zipfile,zlib,sys
D=Path(sys.argv[1]).resolve(); inputs=Path(__file__).parent
D.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
r=json.loads((inputs/'recipe.json').read_text())
raw=(D/'base73.zip').read_bytes()
assert sha(raw)=="fafbd67d447bd92423870d5df372f08c9024c69eee49b806891b14455e86bdca"
with zipfile.ZipFile(D/'base73.zip') as z:
    assert z.namelist()==["CADDesigner2D.exe"]
    base=z.read("CADDesigner2D.exe")
delta=b"".join(p.read_bytes() for p in sorted(inputs.glob("code.part*")))
assert sha(base)=="b88abe7a76d4baffb489b4416f659f34d27702b8a50238a62b67084803454f67"==r["base"]
assert sha(delta)==r["delta"]
data=(base,delta)
new=b"".join(data[k][s:s+n] for k,s,n in r["pieces"])
assert sha(new)=="8a74be781d9f5dfaa1ae9637ef14080bc3e49cb94c8d1494621628b90045ba7d"==r["candidate"]
(D/"baseline.exe").write_bytes(base);(D/"candidate.exe").write_bytes(new)
with zipfile.ZipFile(D/"Cut_Designer_Kombi_1.3.74.zip","w",zipfile.ZIP_STORED) as z:
    info=zipfile.ZipInfo("CADDesigner2D.exe",(2026,12,18,18,0,0))
    info.create_system=0;info.external_attr=0x20
    z.writestr(info,new)
assert sha((D/"Cut_Designer_Kombi_1.3.74.zip").read_bytes())=="d0b7921e3a14505f21ff626dceeac6efa4b53ca450e155a79bc1eb93d4a22dd9"
def extract_updater(b):
    h=struct.Struct('!8sIIII64s'); row=struct.Struct('!iIIIBc')
    pos=len(b)-h.size; magic,span,toc,tocs,py,_=h.unpack_from(b,pos)
    assert magic==b"MEI\x0c\x0b\x0a\x0b\x0e" and py==312
    root=len(b)-span;i=root+toc
    while i<pos:
        ln,off,sz,_,cmp,_=row.unpack_from(b,i)
        name=b[i+row.size:i+ln].rstrip(b'\0'); i+=ln
        if name==b"M_M_Automotive_DXF_LCC_v9_10_133":
            a=b[root+off:root+off+sz]
            boot=marshal.loads(zlib.decompress(a) if cmp else a)
            break
    else: raise SystemExit("Boot resource missing")
    def walk(co):
        for v in co.co_consts:
            if isinstance(v,types.CodeType):yield from walk(v)
            elif isinstance(v,str):yield v
    result=[]
    for s in walk(boot):
        for v in re.findall(r"FromBase64String\('([A-Za-z0-9+/=]+)'\)",s):
            try: raw=gzip.decompress(base64.b64decode(v))
            except (OSError,ValueError):continue
            if b"Find-CutRelease" in raw: result.append(raw)
    assert len(result)==1
    return result[0]
old_script=extract_updater(base);new_script=extract_updater(new)
assert new_script==old_script
(D/"updater-ref.ps1").write_bytes(old_script)
(D/"verify.ps1").write_bytes((inputs/"verify.ps1").read_bytes())
def boot_content(b):
    h=struct.Struct('!8sIIII64s'); row=struct.Struct('!iIIIBc')
    pos=len(b)-h.size; magic,span,toc,tocs,py,_=h.unpack_from(b,pos)
    assert magic==b"MEI\x0c\x0b\x0a\x0b\x0e" and py==312
    root=len(b)-span;i=root+toc
    while i<pos:
        ln,off,sz,_,cmp,_=row.unpack_from(b,i)
        name=b[i+row.size:i+ln].rstrip(b'\0'); i+=ln
        if name==b"M_M_Automotive_DXF_LCC_v9_10_133":
            a=b[root+off:root+off+sz]
            return marshal.loads(zlib.decompress(a) if cmp else a)
    raise RuntimeError("Missing boot code")
def tagged(code, name):
    for v in code.co_consts:
        if isinstance(v,types.CodeType): yield from tagged(v,name)
        if isinstance(v,tuple) and v and isinstance(v[0],tuple) and v[0][0]=='face_preview':
            for n,src in v:
                if n==name: yield src
old3d,=tagged(boot_content(base),"kombi_gl")
new3d,=tagged(boot_content(new),"kombi_gl")
assert old3d==new3d
notes,=tagged(boot_content(new),"print_sheet_notes")
assert 'class DcCapture' in notes and 'PROGRAM_DEFAULT=20' in notes
(D/"print_sheet_notes.py").write_text(notes,encoding="utf-8")
print("Pinned release ZIP, exact binaries, and unchanged embedded updater verified.")
