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
with tempfile.TemporaryDirectory(prefix="CadPdf-", ignore_cleanup_errors=True) as tmp:
    home=Path(tmp)
    sys._MEIPASS=str(home)
    os.environ["LOCALAPPDATA"]=str(home/"LocalAppData")
    if sys.platform=="win32":
        # Verify the exact PyMuPDF shipped in 1.3.70, not a new PDF dependency.
        for key,(_,data) in entries.items():
            if key.startswith("pymupdf\\") or key.startswith("pymupdf-"):
                path=home.joinpath(*key.split("\\"))
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(data)
        dll_dirs=[os.add_dll_directory(str(home/"pymupdf"))]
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
    assert appmod._COMBINED_RELEASE=="1.3.71"

    import pymupdf, tkinter.filedialog, tkinter.messagebox
    if sys.platform=="win32": assert Path(pymupdf.__file__).is_relative_to(home)
    from types import SimpleNamespace
    from build71 import get
    from unittest.mock import patch
    from save_preview import bind
    real = appmod.App
    # Exercise the shipped painter and its existing Combined crop/note wrappers.
    class Fixture(real):
        def vals(self): return (1000.0, 600.0, 10.0, 10.0, 10.0, 10.0, 5.0, 0.0)
        def get_thickness(self, _): return 3.0
        def _batch_part_summary(self, placements): return [], {}
        def _print_existing_cut_polygons(self, index): return []
        def _placement_n_code_map(self, *args): return {}
    f=home/'synthetic.dxf'
    doc=ezdxf.new('R2010',units=4); m=doc.modelspace()
    m.add_lwpolyline([(0,0),(100,0),(100,90),(0,90)],close=True)
    m.add_circle((15,18),4)
    doc.saveas(f)
    class Var:
        def __init__(self,v): self.val=v
        def get(self): return self.val
        def set(self,v): self.val=v
    app=Fixture.__new__(Fixture)
    part=appmod.Part(str(f))
    app.parts=[part]
    app.path_number_show=False
    app.show_numbers=Var(True)
    app.root=SimpleNamespace(focus_get=lambda:None)
    base_preview=real._preview_page_on_canvas
    # Use the same argument wiring as the existing renderer wrapper.
    def render(canvas,batch,p,total,drawing,program,orientation,quick=False):
        def original(view,*args): return base_preview(view,*args,quick=quick)
        return appmod._combined_render_print(original,app,(canvas,),batch,p,total,drawing,program,
                                              (orientation,), "preview")
    app._preview_page_on_canvas=render
    batches=[[{"pi":0,"x":90,"y":83,"w":100,"h":90,"angle":0}],[{"pi":0,"x":500,"y":200,"w":100,"h":90,"angle":0}]]
    program,drawing,material,status=map(Var,("700041","Kühlblech <2>","Edelstahl", "bereit"))
    def commit(): app.print_scale_percent=120
    cb=bind(batches,commit,drawing,material,program,app,status)
    packaged=get(get(marshal.loads(entries["mm_original_main.bin"][1]),"App"),"print_program")
    assert "Als PDF speichern …" in packaged.co_consts and "Drucken" in packaged.co_consts and "Im Browser ansehen" in packaged.co_consts
    save=get(packaged,"save_html")
    assert save.co_code==cb.__code__.co_code
    cb=types.FunctionType(save,cb.__globals__,closure=cb.__closure__)
    for orientation in ("Querformat","Hochformat"):
        app.print_orientation=orientation
        target=home/(orientation+".pdf")
        with patch.object(tkinter.filedialog,"asksaveasfilename",return_value=str(target)), patch.object(tkinter.messagebox,"showerror") as error:
            import traceback
            error.side_effect=lambda *a,**k:traceback.print_exc()
            cb()
            assert not error.call_args, error.call_args
        with pymupdf.open(target) as pdf:
            assert len(pdf)==2
            assert (pdf[0].rect.width>pdf[0].rect.height)==(orientation=="Querformat")
            for i,page in enumerate(pdf,1):
                content=page.get_text()
                assert "700041" in content and "Kühlblech <2>" in content and "Edelstahl" in content, content
                assert len(page.get_drawings())>=3 and not page.get_images()
                assert all(-1<=r[0] and r[2]<=page.rect.width+1 for r in page.get_text("blocks"))
            print("PASS",orientation, len(pdf), pdf[0].rect)
    existing=home/"bestehend.pdf"; existing.write_bytes(b"keep")
    previous=status.get()
    with patch.object(tkinter.filedialog,"asksaveasfilename",return_value=""), patch.object(tkinter.messagebox,"showerror") as err:
        cb(); err.assert_not_called(); assert status.get()==previous
    with patch.object(tkinter.filedialog,"asksaveasfilename",return_value=str(existing)), patch.object(tkinter.messagebox,"showerror") as err, patch.object(os,"replace",side_effect=PermissionError("busy")):
        cb(); err.assert_called_once(); assert existing.read_bytes()==b"keep"; assert not list(home.glob(".cad-pdf-*"))
    print("PASS Abbruch, bestehende Datei bei Schreibfehler erhalten, keine temporären Reste")

