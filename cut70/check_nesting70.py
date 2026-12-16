"""Read-only compatibility check for GRAVUR layers in the shipped M&M application."""
from pathlib import Path
import ctypes
import os,struct,zlib,marshal,types,tempfile,sys
import ezdxf
d=Path(sys.argv[1]).read_bytes()
c=struct.Struct('!8sIIII64s');e=struct.Struct('!iIIIBc')
q=len(d)-c.size;_,span,to,*_=c.unpack_from(d,q);base=len(d)-span;at=base+to
entries={}
while at<q:
    n,off,sz,raw,cmp,ty=e.unpack_from(d,at)
    key=d[at+e.size:at+n].rstrip(b'\0').decode();at+=n
    data=d[base+off:base+off+sz]
    entries[key]=(ty,zlib.decompress(data) if cmp else data)
pyz=next(data for ty,data in entries.values() if ty==b'z')
toc=dict(marshal.loads(pyz[struct.unpack_from('!i',pyz,8)[0]:]))
def embedded_code(name):
    _,a,b=toc[name]
    return marshal.loads(zlib.decompress(pyz[a:a+b]))
if sys.platform!="win32":
    class Fake:
        def __getattr__(self,key):
            return Fake()
    ctypes.WinDLL=lambda *_a,**_k: Fake()
    ctypes.WINFUNCTYPE=ctypes.CFUNCTYPE
with tempfile.TemporaryDirectory(prefix="CadGravur-") as tmp:
    home=Path(tmp)
    sys._MEIPASS=str(home)
    os.environ["LOCALAPPDATA"]=str(home/"LocalAppData")
    sys.path.insert(0,str(home))
    for key,(_,data) in entries.items():
        if key.startswith("mm_integrated_updates") or key in ("combined_mm_logo.png","MM_Cut_Designer_Desktop.ico","CADDesignerEmbedded.exe","mm_original_main.bin","PDFVektorImport.exe"):
            path=home.joinpath(*key.split("\\"))
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data)
    for name in ("lcc_to_dxf_v131",):
        module=types.ModuleType(name)
        module.__file__=str(home/(name+".py"))
        sys.modules[name]=module
        exec(embedded_code(name),module.__dict__)
    appmod=types.ModuleType("cut_gravur_nesting_check")
    appmod.__file__=str(home/"RunApp.py")
    sys.modules[appmod.__name__]=appmod
    exec(marshal.loads(entries["M_M_Automotive_DXF_LCC_v9_10_133"][1]),appmod.__dict__)
    assert appmod._COMBINED_RELEASE=="1.3.70"
    f=home/'synthetic.dxf'
    doc=ezdxf.new('R2010',units=4);m=doc.modelspace()
    m.add_lwpolyline([(0,0),(100,0),(100,90),(0,90)],close=True)
    m.add_circle((15,18),4)
    layer={'layer':'GRAVUR'}
    m.add_line((30,30),(38,30),dxfattribs=layer)
    m.add_arc((50,50),8,0,120,dxfattribs=layer)
    m.add_circle((72,70),8,dxfattribs=layer)
    doc.saveas(f)
    part=appmod.Part(str(f))
    print("Engrave paths:",len(part.engrave_paths))
    assert len(part.engrave_paths)==3
    part.restore_all_views()
    assert len(part.engrave_paths)==3
    assert not part.explicit_pulse_circles
    assert len(part.items)==2 and len(part.native_paths)==1, "Gravur gelangte doppelt in Schnittgeometrie"
    print('PASS exact bundled Nesting: line, true arc and circle recognized as engraving.')
