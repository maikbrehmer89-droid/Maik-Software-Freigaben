from pathlib import Path
import ctypes
import os
import struct
import zlib
import marshal
import sys
import types
import tempfile
import hashlib
import time
import tkinter as tk

d=Path(sys.argv[1]).read_bytes()
c=struct.Struct('!8sIIII64s')
e=struct.Struct('!iIIIBc')
q=len(d)-c.size
magic,span,to,tl,pv,dll=c.unpack_from(d,q)
base=len(d)-span;at=base+to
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
    ctypes.WinDLL=lambda *args,**kwargs: Fake()
    ctypes.WINFUNCTYPE=ctypes.CFUNCTYPE

with tempfile.TemporaryDirectory(prefix="Cut42-test-") as tmp:
    home=Path(tmp)
    sys._MEIPASS=str(home)
    os.environ["LOCALAPPDATA"]=str(home/"LocalAppData")
    sys.path.insert(0,str(home))
    for key,(_,data) in entries.items():
        if key.startswith("mm_integrated_updates\\") or key in ("combined_mm_logo.png","MM_Cut_Designer_Desktop.ico","CADDesignerEmbedded.exe","mm_original_main.bin","PDFVektorImport.exe"):
            path=home.joinpath(*key.split("\\"))
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data)
    for name in ("lcc_to_dxf_v131",):
        module=types.ModuleType(name)
        module.__file__=str(home/(name+".py"))
        sys.modules[name]=module
        exec(embedded_code(name),module.__dict__)
    appmod=types.ModuleType("cut_roundtrip_windows")
    appmod.__file__=str(home/"RunApp.py")
    sys.modules[appmod.__name__]=appmod
    boot=marshal.loads(entries["M_M_Automotive_DXF_LCC_v9_10_133"][1])
    exec(boot,appmod.__dict__)
    assert appmod._COMBINED_RELEASE=="1.3.49"
    root=tk.Tk()
    errors=[]
    try:
        # Force the nesting start to avoid spawning the separate native CAD tab in CI.
        appmod._combined_start_view=lambda args:(False,None)
        root.geometry("1000x620+20+20");root.update_idletasks()
        app=appmod.App(root)
        app._combined_shell.open_nesting()
        root.report_callback_exception=lambda t,v,tb:errors.append(str(v))
        app.draw()
        root.update()
        left=app.left_panel
        canvas=app._mm_sidebar_wheel_canvas
        assert canvas.winfo_toplevel() is root
        # The real widget is an editable value with Tk's wheel binding.
        fields=[app.material_box, app.plate_combo, app.rest_combo, app.seq_box, app.qty_entry]
        def all_widgets(w):
            yield w
            for c in w.winfo_children():yield from all_widgets(c)
        for f in [w for w in all_widgets(left) if w.winfo_class() in ('TCombobox','TEntry','TSpinbox','Spinbox')]:
            if f not in fields:fields.append(f)
        assert len(fields)>=10,len(fields)
        verified=[]
        options=None
        for field in fields:
            assert field.bindtags()[0].startswith('CutDesignerSidebarWheel')
            if not field.winfo_ismapped():continue
            val=field.get()
            original_tags=field.bindtags()
            # This handler would mutate the field on affected Tk builds. It
            # must not be reached even while the widget owns keyboard focus.
            hits=[]
            field.bind('<MouseWheel>',lambda e:hits.append(1),add='+')
            root.update()
            canvas.yview_moveto(.20)
            root.update_idletasks()
            a=canvas.yview()
            field.event_generate('<MouseWheel>',delta=-120)
            root.update_idletasks()
            b=canvas.yview()
            assert b[0]>a[0],(field,a,b)
            field.event_generate('<MouseWheel>',delta=120)
            root.update_idletasks()
            assert canvas.yview()[0]<b[0] and field.get()==val and not hits
            assert field.bindtags()==original_tags
            verified.append(field)
            if field.winfo_class()=='TCombobox' and len(field.cget('values'))>=2:options=field
        assert len(verified)>=8 and options is not None,len(verified)
        # Selecting a different value intentionally remains possible.
        k=options.current()
        use=1 if k!=1 else 0
        options.current(use)
        assert options.current()==use
        # The independent wheel behavior of the drawing canvas still works.
        assert not app.c.bindtags()[0].startswith('CutDesignerSidebarWheel')
        assert app.c.bind('<MouseWheel>')
        z=app.zoom
        app.c.event_generate('<MouseWheel>',delta=120,x=100,y=100)
        root.update_idletasks()
        assert app.zoom!=z,(z,app.zoom)
        assert not errors,errors
        print(f"PASS: {len(verified)} visible inputs scroll only the sidebar; deliberate selection works; drawing zoom unchanged.",flush=True)
    finally:
        root.destroy()
