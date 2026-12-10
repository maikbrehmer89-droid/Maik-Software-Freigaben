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
import re, json
from itertools import combinations
from collections import Counter
from shapely.geometry import box
import tkinter as tk
import ezdxf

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
    assert appmod._COMBINED_RELEASE=="1.3.55"
    if appmod.App.__init__.__name__!="start":
        appmod._combined_install(appmod.App)
    specs=[(50,150)]
    parts=[]
    for i,(w,h) in enumerate(specs):
        f=home/f"QA_small_{i}.dxf"
        doc=ezdxf.new("R2010",units=4)
        geom=doc.modelspace()
        geom.add_lwpolyline([(0,0),(w,0),(w,h),(0,h)],close=True)
        doc.saveas(f);p=appmod.Part(str(f));p.restore_all_views();p.qty=1000;p.allow_rotate=True
        parts.append(p)
    root=tk.Tk()
    try:
        appmod._combined_start_view=lambda args:(False,None)
        root.geometry("1250x830+20+20");root.update_idletasks()
        app=appmod.App(root)
        app._combined_shell.open_nesting()
        def configure(sx,sy,quality):
            app._changing_plate=True
            try:
                app.sheet_x.set(str(sx));app.sheet_y.set(str(sy))
                for margin in (app.margin_left,app.margin_right,app.margin_top,app.margin_bottom):margin.set("10")
                app.gap.set("10");app.lead.set("1")
                app.rest_mode.set("Neue Vollplatte")
                app.plate_mode.set("Manuelle Größe")
                app.nesting_quality.set(quality)
                app.rotation_policy.set("0° + 90°")
                app.nesting_fill_direction.set("Automatisch")
                app.parts=parts
            finally:
                app._changing_plate=False
            app.placements=[]
            app.refresh_tree();root.update()
        def walk(w):
            yield w
            for c in w.winfo_children():yield from walk(c)
        def label(w):
            try:return str(w.cget("text"))
            except tk.TclError:return ""
        def click():
            button=next(w for w in walk(root) if "Neu verteilen" in label(w) and hasattr(w,"invoke"))
            start=time.perf_counter();button.invoke();root.update_idletasks()
            return time.perf_counter()-start
        for repeat in range(3):
            configure(3000,1500,"Power")
            print(f"Lauf {repeat+1}/3: Neu verteilen",flush=True)
            seconds=click()
            assert seconds<3.0,seconds
            jobs=app._all_program_jobs()
            assert len(jobs)==1000 and 0<len(app.placements)<1000
            assert "Tafelanzahl: 3 " in app.demand_info.get(),app.demand_info.get()
            started=time.perf_counter()
            batches=app._print_plate_batches()
            seconds_split=time.perf_counter()-started
            assert len(batches)==3 and sum(map(len,batches))==1000
            assert {(q["pi"],q["copy"]) for batch in batches for q in batch}=={(q["pi"],q["copy"]) for q in jobs}
            for batch in batches:
                assert app._validate_nest_placements(batch,jobs,*app.vals()[:7],[],False)[0]
            print("RECT1000",json.dumps(dict(run=repeat+1,seconds=round(seconds,3),subsequent_print_split_seconds=round(seconds_split,3),plates=[len(x) for x in batches])),flush=True)
    finally:
        root.destroy()
