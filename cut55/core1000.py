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
    assert appmod._COMBINED_RELEASE in ("1.3.54","1.3.55")
    if appmod.App.__init__.__name__!="start":
        appmod._combined_install(appmod.App)
    specs=[(35,42),(48,30),(28,50),(55,22),(45,32),(30,50),(54,26),(39,36)]
    parts=[]
    for i,(w,h) in enumerate(specs):
        f=home/f"QA_small_{i}.dxf"
        doc=ezdxf.new("R2010",units=4)
        geom=doc.modelspace()
        geom.add_lwpolyline([(0,0),(w,0),(w,h),(w//3,h),(w//3,h//2),(0,h//2)],close=True)
        doc.saveas(f);p=appmod.Part(str(f));p.restore_all_views();p.qty=125;p.allow_rotate=True
        parts.append(p)
    sx,sy,free=3000,1500,False
    class Var:
        def __init__(self,v):self.v=v
        def get(self):return self.v
        def set(self,v):self.v=v
    app=appmod.App.__new__(appmod.App)
    for k,v in dict(nesting_quality="Power",rotation_policy=("Automatisch frei (1°)" if free else "0° + 90°"),nesting_fill_direction="Automatisch",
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
    app.vals=lambda:(sx,sy,10,10,10,10,10,1)
    app._report_event=lambda *a:None
    jobs=[]
    for i,p in enumerate(parts):
        w,h=p.size(False)
        jobs.extend(dict(pi=i,copy=j+1,w=w,h=h,area=w*h) for j in range(p.qty))
    start=time.perf_counter();app.placements,complete=app._pack_jobs_power(jobs,*app.vals()[:7],[])
    duration=time.perf_counter()-start
    print('OFFCUT52',appmod._combined_remainder_rank(app.placements,*app.vals()[:6]),flush=True)
    assert app.placements
    assert app._validate_nest_placements(app.placements,jobs,*app.vals()[:7],[],complete)[0]
    shapes=[app._placement_contour_geometry(p) for p in app.placements]
    clearance=min(p.distance(q) for p,q in combinations(shapes,2))
    print("OFFLINE500",json.dumps(dict(sheet=[sx,sy],mode="free" if free else "fixed",parts=len(app.placements),
                    seconds=duration,min_gap=clearance,complete=complete)),flush=True)
    if not complete:sys.exit(0)
    assert complete and len(app.placements)==1000
    assert clearance>=10-1e-7
    assert duration<6,duration
