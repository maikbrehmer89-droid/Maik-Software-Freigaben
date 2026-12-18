"""Build from the pinned 1.3.70 distribution; change only nesting's PDF callback and version."""
from pathlib import Path
import struct,hashlib,sys,zlib,zipfile,json,marshal,types
ROW=struct.Struct('!iIIIBc')
COOKIE=struct.Struct('!8sIIII64s')
ZIP_SHA="d9bbc7a770908f7c29e7b93a9c5d7b5ffa8778e00d1db6df86d08cb2f4a5ef20"
HOST_SHA="bae0e8d40a4e846741168d1c40e056c88eeb4e4d7ec8fe814fa693a807b7ebd3"
HOST=b'M_M_Automotive_DXF_LCC_v9_10_133'
NEST=b'mm_original_main.bin'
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
def get(c,n):
    x,=(x for x in c.co_consts if isinstance(x,types.CodeType) and x.co_name==n)
    return x
def sub(c,prev,nxt):
    assert sum(x is prev for x in c.co_consts)==1
    return c.replace(co_consts=tuple(nxt if x is prev else x for x in c.co_consts))
def main():
    orig,out=map(Path,sys.argv[1:3])
    out.mkdir(parents=True,exist_ok=True)
    assert sys.version_info[:2]==(3,12)
    assert sha(orig.read_bytes())==ZIP_SHA
    with zipfile.ZipFile(orig) as z:d=z.read('CADDesigner2D.exe')
    assert sha(d)==HOST_SHA
    base,rows,magic,pv,dll=unpack(d)
    before=parts(rows)
    assert before[HOST].count(b"1.3.70")==2
    new_host=before[HOST].replace(b"1.3.70",b"1.3.71")
    marshal.loads(new_host)
    nest=marshal.loads(before[NEST])
    app=get(nest,"App"); dialog=get(app,"print_program"); save=get(dialog,"save_html")
    source=Path(__file__).with_name('save_preview.py').read_text(encoding="utf-8")
    new=get(get(compile(source,'save_preview.py','exec'),"bind"),"save_html")
    assert new.co_freevars==save.co_freevars and new.co_argcount==save.co_argcount
    dialog=sub(dialog,save,new)
    old_label,=(c for c in dialog.co_consts if c=="Druckdatei speichern")
    dialog=sub(dialog,old_label,"Als PDF speichern …")
    new_nest=marshal.dumps(sub(nest,app,sub(app,get(app,"print_program"),dialog)))
    updates={HOST:new_host,NEST:new_nest}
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
    exe=out/'CADDesigner2D-1.3.71.exe'
    with exe.open('xb') as f:f.write(payload)
    asset=out/'Cut_Designer_Kombi_1.3.71.zip'
    with zipfile.ZipFile(asset,'x',zipfile.ZIP_STORED) as f:
        item=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,18,12,0,0))
        item.create_system=0;item.external_attr=0x20
        f.writestr(item,payload)
    with zipfile.ZipFile(asset) as f:
        assert f.testzip() is None and f.namelist()==['CADDesigner2D.exe']
        assert sha(f.read('CADDesigner2D.exe'))==sha(payload)
    manifest=dict(version='1.3.71',base_sha256=sha(d),exe_sha256=sha(payload),
                  zip_sha256=sha(asset.read_bytes()),editor_sha256=sha(after[b"CADDesignerEmbedded.exe"]))
    (out/'candidate.json').write_text(json.dumps(manifest),encoding='ascii')
    print(manifest)
if __name__=="__main__":main()
