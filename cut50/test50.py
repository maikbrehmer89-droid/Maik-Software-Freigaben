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

    class Var:
        def __init__(self,value):self.value=value
        def get(self):return self.value
    if appmod.App.__init__.__name__!="start":
        appmod._combined_install(appmod.App)
    fixture=home/"synthetic_35.LCC"
    packet=['%', '(TEST ONLY)','N10G29X2000Y1000P1H1']
    types=[(160,420,6),(115,87,17),(80,120,6),(40,100,5),(100,40,1)]
    num=15
    for i,(_,_,qty) in enumerate(types,1):
        for j in range(qty):
            packet.append(f"N{num}G52X{20+100*i}Y{20+20*j}L{i}")
            num+=5
    packet.append(f"N{num}G99")
    num=1000
    for i,(w,h,_) in enumerate(types,1):
        commands=[f"G28X{w}Y{h}L{i}P{i}(SYNTHETIC_{i})","G0X0Y-3","G1X0Y0M04M14","G42",
                  f"G1X{w}Y0",f"G1X{w}Y{h}",f"G1X0Y{h}","G1X0Y0","G1X0Y-1M05M15","G40","G98"]
        for cmd in commands:
            packet.append(f"N{num}"+cmd);num+=5
    fixture.write_text("\n".join([*packet,"&"])+"\n")
    tb=time.perf_counter()
    parts=appmod.parse_lcc_parts(fixture)
    print("Synthetic LCC import",round(time.perf_counter()-tb,4),"seconds",flush=True)
    job=[]
    for i,p in enumerate(parts):
        w,h=p.size(False)
        job.extend(dict(pi=i,copy=j+1,w=w,h=h,area=w*h) for j in range(p.qty))
    assert len(job)==35
    layouts={}
    for direction in ("Automatisch","Spalten füllen","Zeilen füllen"):
        a=appmod.App.__new__(appmod.App)
        a.parts=parts;a.rotation_policy=Var("0° + 90°")
        a.start_corner=Var("unten links");a.sequence=Var("spaltenweise")
        a.nesting_fill_direction=Var(direction);a.nesting_fill_corner=Var("unten links")
        a.nesting_quality=Var("Power");a._nest_ui_pulse=lambda *a,**kw:None
        a._nest_optimization_deadline=None;a.allow_holes=Var(False)
        a._interactive_fast_nest=True
        for p in a.parts:p.allow_rotate=True
        spec=(2000,1000,10,10,10,10,10)
        t=time.perf_counter()
        placements,complete=a._pack_jobs_power(job,*spec,[])
        s=time.perf_counter()-t
        print(direction,len(placements),complete,getattr(a,"_last_nest_strategy",None),f"{s:.3f}s",flush=True)
        layouts[direction]=[(p["pi"],p["copy"],round(p["x"],2),round(p["y"],2),p["angle"]) for p in placements]
        print("offcut rank",appmod._combined_remainder_rank(placements,*spec[:-1]),flush=True)
        assert complete and len(placements)==35
        assert a._validate_nest_placements(placements,job,*spec,[],True)[0]
        if sys.argv[2]=="1.3.50" and direction!="Automatisch":
            assert a._last_nest_strategy=="mixed/gruppierte Bänder",a._last_nest_strategy
    print("row and column identical:",layouts["Spalten füllen"]==layouts["Zeilen füllen"],flush=True)
    equal=layouts["Spalten füllen"]==layouts["Zeilen füllen"]
    assert equal==(sys.argv[2]=="1.3.49"),equal
    print("PASS: baseline reproduces direction loss; new build respects both explicit directions.",flush=True)
