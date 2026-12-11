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
    assert appmod._COMBINED_RELEASE=="1.3.66"
    if appmod.App.__init__.__name__!="start":
        appmod._combined_install(appmod.App)

    from tkinter import ttk
    def widgets(w):
        yield w
        for child in w.winfo_children():yield from widgets(child)
    root=tk.Tk()
    def fail_callback(ex, value, trace):
        import traceback; traceback.print_exception(ex,value,trace)
        raise SystemExit(4)
    root.report_callback_exception=fail_callback
    try:
        appmod._combined_start_view=lambda args:(False,None)
        root.geometry("1150x750+15+15")
        app=appmod.App(root)
        shell=app._combined_shell
        shell.open_nesting()
        f=home/"BoardTest.dxf"
        doc=ezdxf.new("R2010",units=4)
        m=doc.modelspace()
        m.add_lwpolyline([(0,0),(95,0),(95,65),(0,65)],close=True)
        m.add_circle((34,30),6)
        doc.saveas(f)
        p=appmod.Part(str(f));p.restore_all_views();p.qty=11;p.allow_rotate=False
        app._changing_plate=True
        try:
            for k,v in dict(sheet_x=240,sheet_y=180,margin_left=10,margin_right=10,
                 margin_bottom=10,margin_top=10,gap=8,lead=1).items():
                getattr(app,k).set(str(v))
            app.start_corner.set("unten links");app.nesting_fill_corner.set("unten links")
            app.nesting_fill_direction.set("Automatisch")
            app.plate_mode.set("Manuelle Größe");app.rest_mode.set("Neue Vollplatte")
            app.parts=[p];app.plate_engrave_enabled.set(False);app.thickness.set("2")
            app.laser_start_x.set("0");app.laser_start_y.set("0")
        finally:app._changing_plate=False
        app.placements=[];app.refresh_tree();root.update()
        for w in widgets(root):
            try:label=str(w.cget("text"))
            except tk.TclError:continue
            if "Neu verteilen" in label and hasattr(w,"invoke"):
                w.invoke();break
        else:raise AssertionError("Nesting button missing")
        root.update()
        assert 0<len(app.placements)<11,app.info.get()
        first=app.placements
        first_copy=[dict(x) for x in first]
        number1=shell._ensure_program()
        printed=app._print_plate_batches()
        assert len(printed)>1 and sum(map(len,printed))==11,printed
        assert {(q["pi"],q["copy"]) for page in printed for q in page}=={(0,i) for i in range(1,12)}
        svg=app._print_svg_for_plate(printed[1],2,len(printed),"Test",number1)
        assert f"Tafel 2 von {len(printed)}" in svg and number1 not in svg
        def repack_forbidden(*a,**kw):
            raise AssertionError("Navigation must not repack the printed sheets")
        app._pack_jobs=repack_forbidden
        export_g=type(app).export.__globals__
        saved=home/"second.LCC"
        def save_dialog(*a,**kw):return str(saved)
        class Dialog:
            asksaveasfilename=staticmethod(save_dialog)
        class Msg:
            @staticmethod
            def askyesno(*a,**kw):return True
            @staticmethod
            def showinfo(*a,**kw):print("INFO",a)
            @staticmethod
            def showwarning(*a,**kw):print("WARN",a)
            @staticmethod
            def showerror(*a,**kw):raise AssertionError(a)
        export_g["filedialog"]=Dialog()
        export_g["messagebox"]=Msg()
        shell.messagebox=Msg()
        exported=[]
        shell._archived_export=lambda path,n:exported.append((str(path),n))
        shell.board_button.invoke()
        root.update()
        win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and w.title().startswith("Tafelplan"))
        box=next(w for w in widgets(win) if isinstance(w,ttk.Combobox))
        assert box.current()==1
        btn=next(w for w in widgets(win) if isinstance(w,ttk.Button) and w.cget("text")=="Diese Tafel als LCC exportieren")
        cn=next(w for w in widgets(win) if isinstance(w,tk.Canvas))
        assert any(cn.type(z)=="text" and cn.itemcget(z,"text")==f"Tafel 2 von {len(printed)}" for z in cn.find_all())
        info=[w.cget("text") for w in widgets(win) if isinstance(w,ttk.Label)]
        print("BEFORE_EXPORT",btn.state(),info, type(app).export.__code__.co_name, app.sequence.get(),flush=True)
        assert "disabled" not in btn.state(),info
        assert app.get_laser_start()==(0.,0.)
        def trace(frame,event,arg):
            if frame.f_code.co_name in {"export_page","export","_combined_numbered_export","asksaveasfilename","save_dialog","get_laser_start"} and event in ("call","return","exception"):
                print("TRACE",frame.f_code.co_name,event,frame.f_lineno,str(arg)[:100],flush=True)
            return trace
        sys.settrace(trace)
        try:btn.invoke()
        finally:sys.settrace(None)
        assert saved.exists(),(exported,[w.cget("text") for w in widgets(win) if isinstance(w,ttk.Label)])
        code=saved.read_text(encoding="ascii")
        g52=re.findall(r"^N\d+G52X(-?\d+(?:\.\d+)?)Y(-?\d+(?:\.\d+)?)L\d+",code,re.M)
        assert len(g52)==len(printed[1]),(g52,printed[1])
        dx,dy=app.get_laser_start()
        assert sorted((round(float(x),2),round(float(y),2)) for x,y in g52)==sorted(
            (round(q["x"]+dx,2),round(q["y"]+dy,2)) for q in printed[1]),(g52,printed[1],dx,dy)
        assert len(exported)==1 and exported[0][1]!=number1 and exported[0][1] in svg,exported
        assert app.placements is first and first==first_copy
        digest=hashlib.sha256(saved.read_bytes()).digest()
        btn.invoke()
        assert hashlib.sha256(saved.read_bytes()).digest()==digest and len(exported)==1
        print("PASS_WINDOWS_BOARDS",list(map(len,printed)), "page 2 printed XY and G52 match; unique program; no board 1 mutation or overwrite")
    finally:root.destroy()
