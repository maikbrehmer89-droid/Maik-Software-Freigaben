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
    assert appmod._COMBINED_RELEASE=="1.3.53"
    if appmod.App.__init__.__name__!="start":
        appmod._combined_install(appmod.App)
    specs=[(80,120,60,2,1,1),(96,70,80,1,2,2),(68,92,60,0,1,1),(53,104,60,1,1,0),(90,42,40,2,0,1)]
    parts=[]
    expected=Counter()
    for i,(w,h,qty,pulses,holes,engraves) in enumerate(specs):
        f=home/f"QA_synthetic_type_{i}.dxf"
        doc=ezdxf.new("R2010",units=4)
        geom=doc.modelspace()
        geom.add_lwpolyline([(0,0),(w,0),(w,h),(w//3,h),(w//3,h//2),(0,h//2)],close=True)
        for k in range(pulses):geom.add_circle((15+12*k,9),1,dxfattribs={"layer":"PULS"})
        for k in range(holes):geom.add_circle((14+16*k,23),4)
        for k in range(engraves):geom.add_line((w-24,12+8*k),(w-9,12+8*k),dxfattribs={"layer":"GRAVUR"})
        doc.saveas(f)
        p=appmod.Part(str(f));p.restore_all_views();p.qty=qty;p.allow_rotate=True
        assert len(p.explicit_pulse_circles)==pulses and len(p.engrave_paths)==engraves
        assert sum(t=="circle" for t,*_ in p.items)==pulses+holes
        parts.append(p)
        expected.update(pulse=pulses*qty,hole=holes*qty,engraving=engraves*qty)
    class Var:
        def __init__(self,v):self.v=v
        def get(self):return self.v
        def set(self,v):self.v=v
    app=appmod.App.__new__(appmod.App)
    for k,v in dict(nesting_quality="Power",rotation_policy="0° + 90°",nesting_fill_direction="Automatisch",
        nesting_fill_corner="unten links",start_corner="unten links",sequence="zeilenweise",allow_holes=False,
        plate_engrave_enabled=False,plate_engrave_text="",inner_nesting=False,lcc_gravure_x_size="4",
        pulse_enabled=False).items():setattr(app,k,Var(v))
    app.parts=parts;app._interactive_fast_nest=False
    app._nest_optimization_deadline=None
    app._nest_ui_pulse=lambda *a,**k:None
    app.active_rest_id=None
    app.pending_plate_id="QA"
    app.force_plate_engrave_once=False
    app.local_data_dir=home
    app.plate_engraving_paths=lambda **k:None
    app._plate_engrave_values=lambda *a:None
    app.get_laser_start=lambda:(0.,0.)
    app.get_all_lcc_pulse_marks=lambda:[]
    app.get_all_pulse_marks=lambda:[]
    app.get_thickness=lambda *a:3.
    app.vals=lambda:(3000,1500,10,10,10,10,float(sys.argv[2]),1)
    app._report_event=lambda *a:None
    jobs=[]
    for i,p in enumerate(parts):
        w,h=p.size(False)
        jobs.extend(dict(pi=i,copy=j+1,w=w,h=h,area=w*h) for j in range(p.qty))
    start=time.perf_counter();app.placements,complete=app._pack_jobs_power(jobs,*app.vals()[:7],[])
    print('OFFLINE_FREE',len(app.placements),complete,time.perf_counter()-start,sorted({p["angle"] for p in app.placements}),flush=True)
    assert complete and len(app.placements)==300
    from itertools import combinations
    want=float(sys.argv[2])
    polys=[app._placement_contour_geometry(p) for p in app.placements]
    assert min(x.distance(y) for x,y in combinations(polys,2))>=want-1e-7
    print("REQUESTED_GAP",want,flush=True)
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
    assert not appmod.validate_lcc_lines(lines,expected_g52=300)[0]
    calls=Counter(re.findall(r"^N\d+G52X[-.\d]+Y[-.\d]+L(\d+)",data,re.M))
    assert sum(calls.values())==300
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
    print("EXPORT300",json.dumps(dict(expected=expected,observed=got,placements=sum(calls.values()))),flush=True)
    assert got==expected,(got,expected)
