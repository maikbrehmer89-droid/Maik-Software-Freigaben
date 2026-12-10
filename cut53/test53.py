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
    assert appmod._COMBINED_RELEASE in ("1.3.52","1.3.53")
    if appmod.App.__init__.__name__!="start":
        appmod._combined_install(appmod.App)
    sx,sy=int(sys.argv[2]),int(sys.argv[3])
    free=sys.argv[4]=="free"
    specs=[(80,105,85,2,1,1),(95,68,75,1,2,2),(70,86,60,0,1,1),
           (50,100,55,1,1,0),(95,45,50,2,0,1),(48,70,45,1,2,1),
           (79,64,65,2,1,2),(53,45,65,0,2,1)]
    parts=[]
    expected=Counter()
    for i,(w,h,qty,pulses,holes,engraves) in enumerate(specs):
        f=home/f"QA_synthetic_type_{i}.dxf"
        doc=ezdxf.new("R2010",units=4)
        geom=doc.modelspace()
        geom.add_lwpolyline([(0,0),(w,0),(w,h),(w//3,h),(w//3,h//2),(0,h//2)],close=True)
        for k in range(pulses):geom.add_circle((15+12*k,9),1,dxfattribs={"layer":"PULS"})
        for k in range(holes):geom.add_circle((13+13*k,17),3)
        for k in range(engraves):geom.add_line((w-24,10+7*k),(w-9,10+7*k),dxfattribs={"layer":"GRAVUR"})
        doc.saveas(f)
        p=appmod.Part(str(f));p.restore_all_views();p.qty=qty;p.allow_rotate=True
        assert len(p.explicit_pulse_circles)==pulses and len(p.engrave_paths)==engraves
        assert sum(t=="circle" for t,*_ in p.items)==pulses+holes
        parts.append(p)
        expected.update(pulse=pulses*qty,hole=holes*qty,engraving=engraves*qty)
    root=tk.Tk() if sys.platform=="win32" else None
    if root is None:
        print("Fixture source validation passed",expected,flush=True)
        sys.exit(0)
    try:
        appmod._combined_start_view=lambda args:(False,None)
        root.geometry("1200x760+20+20");root.update_idletasks()
        app=appmod.App(root)
        app._combined_shell.open_nesting()
        app._changing_plate=True
        try:
            app.sheet_x.set(str(sx));app.sheet_y.set(str(sy))
            for margin in (app.margin_left,app.margin_right,app.margin_top,app.margin_bottom):margin.set("10")
            app.gap.set("10");app.lead.set("1")
            app.rest_mode.set("Neue Vollplatte")
            app.plate_mode.set("Manuelle Größe")
            app.nesting_quality.set("Power")
            app.rotation_policy.set("0° + 90°")
            app.nesting_fill_direction.set("Automatisch")
            app.parts=parts
        finally:
            app._changing_plate=False
        app.refresh_tree();root.update()
        def walk(w):
            yield w
            for c in w.winfo_children():yield from walk(c)
        def label(w):
            try:return str(w.cget("text"))
            except tk.TclError:return ""
        button=next(w for w in walk(root) if "Neu verteilen" in label(w) and hasattr(w,"invoke"))
        jobs=[]
        for i,p in enumerate(app.parts):
            w,h=p.size(False)
            jobs.extend(dict(pi=i,copy=j+1,w=w,h=h,area=w*h) for j in range(p.qty))
        want={(x["pi"],x["copy"]) for x in jobs}
        assert len(want)==500
        # Geometry check on the exact released rotation functions: the
        # asymmetric contour and every feature must share the same transform.
        from shapely import affinity
        from shapely.geometry import Point
        import math
        sample=app.parts[0]
        base=app._part_angle_geometry(sample,0)
        app.rotation_policy.set("Automatisch frei (1°)")
        assert {15.,30.,90.,180.}<=set(app._part_angle_options(sample,fine=True))
        angle_observed=[]
        for angle in (0,15,30,90,180,360):
            wanted=affinity.rotate(base,angle,origin=(0,0))
            x1,y1,x2,y2=wanted.bounds
            wanted=affinity.translate(wanted,-x1,-y1)
            actual=app._part_angle_geometry(sample,angle)
            assert actual.symmetric_difference(wanted).area<1e-6,angle
            for x,y,_ in sample.explicit_pulse_circles:
                rotated=Point(app._rotate_local_xy(sample,x,y,angle))
                expect=affinity.translate(affinity.rotate(Point(x,y),angle,origin=(0,0)),-x1,-y1)
                assert rotated.distance(expect)<1e-7 and actual.covers(rotated),angle
            for path in sample.engrave_paths:
                for x,y in path:
                    rotated=Point(app._rotate_local_xy(sample,x,y,angle))
                    assert actual.covers(rotated),angle
            angle_observed.append(angle)
        assert app._placement_angle({"angle":360})==0
        print("ANGLES500",json.dumps(angle_observed),flush=True)
        measurements=[]
        for i in range(1 if appmod._COMBINED_RELEASE=="1.3.52" else 3):
            app._changing_plate=True
            try:app.rotation_policy.set("Automatisch frei (1°)" if free else "0° + 90°")
            finally:app._changing_plate=False
            print(f"Lauf {i+1}/3: Neu verteilen, 500 Teile, 3000 x 1500 mm",flush=True)
            app.placements=[]
            start=time.perf_counter();button.invoke();root.update_idletasks()
            duration=time.perf_counter()-start
            assert app.placements and not app._nest_busy,(len(app.placements),app.info.get())
            gotpos={(x["pi"],x["copy"]) for x in app.placements}
            assert gotpos <= want and len(gotpos)==len(app.placements)
            span=app.vals()[:7]
            assert span==(sx,sy,10,10,10,10,10),span
            assert app._validate_nest_placements(app.placements,jobs,*span,[],len(gotpos)==500)[0]
            polygons=[app._placement_contour_geometry(p) for p in app.placements]
            usable=box(10,10,sx-10,sy-10).buffer(1e-7)
            assert all(p.is_valid and usable.covers(p) for p in polygons)
            minimum=min(a.distance(b) for a,b in combinations(polygons,2))
            assert minimum>=10-1e-7,minimum
            record=dict(sheet=[sx,sy],missing=500-len(polygons),run=i+1,mode=("free" if free else "0/90"),angles=sorted({app._placement_angle(p) for p in app.placements}),seconds=round(duration,3),parts=len(polygons),min_clearance=round(minimum,5),strategy=app._last_nest_strategy)
            record["offcut"]=appmod._combined_remainder_rank(app.placements,*span[:-1])[0]
            measurements.append(record);print("QA500",json.dumps(record),flush=True)
        assert all(m["parts"]==500 for m in measurements),measurements
        overlap=[dict(q) for q in app.placements]
        overlap[-1].update(x=overlap[0]["x"],y=overlap[0]["y"])
        ok,errors=app._validate_nest_placements(overlap,jobs,*span,[],True)
        assert not ok and any("überlappen" in err for err in errors),errors
        outside=[dict(q) for q in app.placements]
        outside[0]["x"]=0
        ok,errors=app._validate_nest_placements(outside,jobs,*span,[],True)
        assert not ok and any("außerhalb" in err for err in errors),errors
        print("NEGATIVE: overlap and out-of-sheet placements still rejected.",flush=True)
        Path(sys.argv[5]).write_text(json.dumps(measurements),encoding="ascii")
        print("Alle drei Belegungen geprüft. Jetzt LCC-Testexport ohne Maschinenanschluss.",flush=True)
        # Native exporter, isolated from the installed app and its normal storage.
        dest=home/"synthetic_QA_only.LCC"
        native=appmod.App.export
        env=native.__globals__
        dialogs=[]
        env["filedialog"]=types.SimpleNamespace(asksaveasfilename=lambda *a,**k:str(dest))
        env["messagebox"]=types.SimpleNamespace(askyesno=lambda *a,**k:True,
            showinfo=lambda *a,**k:None,showwarning=lambda *a,**k:None,
            showerror=lambda *a,**k:dialogs.append(a))
        native(app)
        assert dest.is_file() and not dialogs,dialogs
        data=dest.read_text()
        lines=data.splitlines()
        assert not appmod.validate_lcc_lines(lines,expected_g52=500)[0]
        calls=Counter(re.findall(r"^N\d+G52X[-.\d]+Y[-.\d]+L(\d+)",data,re.M))
        assert sum(calls.values())==500
        blocks={}
        for d in re.finditer(r"^N\d+G28X[-.\d]+Y[-.\d]+L(\d+)P\d+[^\n]*\n(.*?)^N\d+G98",data,re.M|re.S):
            blocks[d[1]]=d[2]
        assert set(calls)<=set(blocks)
        got=Counter()
        for ident,n in calls.items():
            body=blocks[ident]
            got.update(dict(pulse=n*len(re.findall(r"^N\d+M05M15\s*$",body,re.M)),
                            hole=n*sum(bool(re.search(r"^N\d+G[23]X[-.\d]+Y[-.\d]+I[-.\d]+J[-.\d]+",contour,re.M))
                                       for contour in re.findall(r"^N\d+G4[12]\s*\n(.*?)^N\d+G40",body,re.M|re.S)),
                            engraving=n*body.count("M04M16")))
        print("EXPORT500",json.dumps(dict(expected=expected,observed=got,placements=sum(calls.values()))),flush=True)
        assert got==expected,(got,expected)
    finally:
        root.destroy()
