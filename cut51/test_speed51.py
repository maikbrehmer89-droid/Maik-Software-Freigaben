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
import json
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
    t=time.perf_counter();exec(boot,appmod.__dict__);print("bootstrap imports",round(time.perf_counter()-t,3),flush=True)
    assert appmod._COMBINED_RELEASE==sys.argv[2]
    from collections import Counter
    from itertools import combinations
    from shapely.geometry import box

    if appmod.App.__init__.__name__!="start":
        appmod._combined_install(appmod.App)
    fixture=home/"synthetic_140.LCC"
    packet=['%', '(TEST ONLY)','N10G29X8000Y1000P1H1']
    types=[(160,420,24),(115,87,68),(80,120,24),(40,100,20),(100,40,4)]
    num=15
    for i,(_,_,qty) in enumerate(types,1):
        for j in range(qty):
            packet.append(f"N{num}G52X{20+100*i}Y{20+5*j}L{i}")
            num+=5
    packet.append(f"N{num}G99")
    num=1000
    for i,(w,h,_) in enumerate(types,1):
        notch=w//3
        commands=[f"G28X{w}Y{h}L{i}P{i}(SYNTHETIC_{i})","G0X0Y-3","G1X0Y0M04M14","G42",
                  f"G1X{w}Y0",f"G1X{w}Y{h}",f"G1X{notch}Y{h}",
                  f"G1X{notch}Y{h//2}",f"G1X0Y{h//2}","G1X0Y0","G1X0Y-1M05M15","G40","G98"]
        for cmd in commands:
            packet.append(f"N{num}"+cmd);num+=5
    fixture.write_text("\n".join([*packet,"&"])+"\n")
    root=tk.Tk()
    try:
        # Start on nesting; do not spawn the native CAD pane in this test.
        appmod._combined_start_view=lambda args:(False,None)
        root.geometry("1200x760+20+20");root.update_idletasks()
        app=appmod.App(root)
        app._combined_shell.open_nesting()
        app._changing_plate=True
        try:
            app.sheet_x.set("8000");app.sheet_y.set("1000")
            app.margin_left.set("10");app.margin_right.set("10");app.margin_top.set("10");app.margin_bottom.set("10")
            app.gap.set("10")
            app.rest_mode.set("Neue Vollplatte")
            app.plate_mode.set("Manuelle Größe")
            app.nesting_quality.set("Power")
            app.rotation_policy.set("0° + 90°")
            app.nesting_fill_direction.set("Automatisch")
            app.parts=appmod.parse_lcc_parts(fixture)
            for part in app.parts: part.allow_rotate=True
        finally:
            app._changing_plate=False
        assert sum(p.qty for p in app.parts)==140
        app.refresh_tree();root.update()
        def walk(w):
            yield w
            for c in w.winfo_children():yield from walk(c)
        def label(w):
            try:return str(w.cget("text"))
            except tk.TclError:return ""
        button=next(w for w in walk(root) if "Neu verteilen" in label(w) and hasattr(w,"invoke"))
        start=time.perf_counter();button.invoke()
        root.update_idletasks();seconds=time.perf_counter()-start
        jobs=[]
        for i,p in enumerate(app.parts):
            w,h=p.size(False)
            jobs.extend(dict(pi=i,copy=j+1,w=w,h=h,area=w*h) for j in range(p.qty))
        assert len(app.placements)==140 and not app._nest_busy
        spec=app.vals()[:7]
        assert spec[:2]==(8000,1000),spec
        assert app._validate_nest_placements(app.placements,jobs,*spec,[],True)[0]
        offcut=appmod._combined_remainder_rank(app.placements,*spec[:-1])
        result=dict(version=sys.argv[2],seconds=seconds,offcut=offcut[0],parts=len(app.placements))
        Path(sys.argv[3]).write_text(json.dumps(result),encoding="ascii")
        print("CLICK TO PLAN",result,flush=True)
    finally:
        root.destroy()
