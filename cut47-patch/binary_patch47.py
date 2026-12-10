"""Reassemble an existing verified release with two binary archive member replacements."""
import base64, hashlib, json, struct, sys, zipfile
from pathlib import Path
C=struct.Struct('!8sIIII64s')
R=struct.Struct('!iIIIBc')
boot=b'M_M_Automotive_DXF_LCC_v9_10_133'
bridge=b'mm_integrated_updates\\mm_export_detour_bridge.py'
allowed={boot,bridge}
sha=lambda b:hashlib.sha256(b).hexdigest()
prior='3fdd0b0f005b02d7e1e4378a7f7623a72e35077860fb597778cd52af529f6c29'

def unpack(b):
    pos=len(b)-C.size
    magic,span,to,tl,pv,dll=C.unpack_from(b,pos)
    start=len(b)-span
    p=start+to
    assert p+tl==pos
    rows=[]
    while p<pos:
        r=R.unpack_from(b,p)
        key=b[p+R.size:p+r[0]]
        rows.append((key,r,b[start+r[1]:start+r[1]+r[2]]))
        p+=r[0]
    assert p==pos
    return start,rows,magic,pv,dll

def make(old,new,dest):
    a=old.read_bytes(); b=new.read_bytes()
    assert sha(a)==prior
    p, before, *_=unpack(a)
    k, after, *_=unpack(b)
    assert a[:p]==b[:k]
    olds={n.rstrip(b'\0'):(r,x) for n,r,x in before}
    news={n.rstrip(b'\0'):(r,x) for n,r,x in after}
    assert olds.keys()==news.keys()
    assert {n for n in olds if olds[n][1]!=news[n][1]}==allowed
    d={n.decode():[news[n][0][3],base64.b64encode(news[n][1]).decode()] for n in allowed}
    dest.write_text(json.dumps({'base_sha256':prior,'exe_sha256':sha(b),'rows':d},sort_keys=True)+'\n')

def build(base, patch, dest):
    src=base.read_bytes()
    plan=json.loads(patch.read_text())
    assert sha(src)==prior==plan['base_sha256']
    start,rows,magic,pv,dll=unpack(src)
    changes={k.encode():(raw,base64.b64decode(v,validate=True)) for k,(raw,v) in plan['rows'].items()}
    assert set(changes)==allowed
    out=bytearray(src[:start])
    table=[]
    for key,r,data in sorted(rows,key=lambda x:x[1][1]):
        n,_,_,raw,comp,kind=r
        name=key.rstrip(b'\0')
        if name in changes:
            raw,data=changes[name]
        table.append(R.pack(n,len(out)-start,len(data),raw,comp,kind)+key)
        out.extend(data)
    packed=b''.join(table)
    off=len(out)-start
    out.extend(packed)
    out.extend(C.pack(magic,off+len(packed)+C.size,off,len(packed),pv,dll))
    assert sha(out)==plan['exe_sha256']
    dest.mkdir(parents=True,exist_ok=True)
    (dest/'CADDesigner2D-1.3.47.exe').write_bytes(out)
    package=dest/'Cut_Designer_Kombi_1.3.47.zip'
    with zipfile.ZipFile(package,'w',zipfile.ZIP_STORED) as z:
        info=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,10,14,0,0))
        info.create_system=0
        info.external_attr=0x20
        z.writestr(info,out)
    with zipfile.ZipFile(package) as z:
        assert z.testzip() is None and sha(z.read('CADDesigner2D.exe'))==plan['exe_sha256']
    digest=sha(package.read_bytes())
    (dest/'candidate.json').write_text(json.dumps({'version':'1.3.47','base_sha256':prior,
          'exe_sha256':plan['exe_sha256'],'zip_sha256':digest})+'\n')
    print(plan['exe_sha256'],digest)

if __name__=='__main__':
    mode,*args=sys.argv[1:]
    (make if mode=='make' else build)(*map(Path,args))
