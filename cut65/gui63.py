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
    assert appmod._COMBINED_RELEASE in ("1.3.64","1.3.65")
    if appmod.App.__init__.__name__!="start":
        appmod._combined_install(appmod.App)
    class Var:
        def __init__(self,v):self.v=v
        def get(self):return self.v
        def set(self,v):self.v=v
    def make(specs,corner,policy='0° + 90°',direction='Automatisch'):
        parts=[]
        for i,(label,qty,ribbon,shape) in enumerate(specs):
            f=home/f'{label}.dxf';doc=ezdxf.new('R2010',units=4);m=doc.modelspace()
            m.add_lwpolyline(shape,close=True)
            if not ribbon:
                m.add_circle((160,70),4)
                m.add_circle((160,100),1.25,dxfattribs={'layer':'PULS'})
                m.add_line((135,32),(173,32),dxfattribs={'layer':'GRAVUR'})
            doc.saveas(f);p=appmod.Part(str(f));p.restore_all_views();p.qty=qty;p.allow_rotate=True;parts.append(p)
        app=appmod.App.__new__(appmod.App)
        for k,v in dict(nesting_quality='Power',rotation_policy=policy,nesting_fill_direction=direction,
                nesting_fill_corner=corner,start_corner=corner,sequence='zeilenweise',allow_holes=False,
                plate_engrave_enabled=False,plate_engrave_text='',inner_nesting=False,lcc_gravure_x_size='4',
                pulse_enabled=False).items():setattr(app,k,Var(v))
        app.parts=parts;app._interactive_fast_nest=False
        app._nest_optimization_deadline=None;app._nest_ui_pulse=lambda *a,**k:None
        app.active_rest_id=None;app._report_event=lambda *a:None
        jobs=[]
        for i,p in enumerate(parts):
            w,h=p.size(False)
            jobs.extend(dict(pi=i,copy=j+1,w=w,h=h,area=w*h) for j in range(p.qty))
        return app,jobs
    host=[(60,0),(210,0),(210,410),(75,410),(75,360),(60,360),(60,315),(0,315),(0,255),(60,255)]
    slat=[(0,0),(17,0),(17,187),(0,187)]
    specs=[('Abgesetztes Blech',17,False,host),('Schmaler Streifen',17,True,slat)]
    sx,sy=2500,1380
    from shapely import STRtree
    from shapely.geometry import Polygon
    for gap,corner,direction in ((5,'unten links','Automatisch'),(7.5,'oben links','Automatisch'),(8,'unten rechts','Automatisch'),
                                  (3,'unten links','Spaltenweise')):
        app,jobs=make(specs,corner,direction=direction)
        args=(sx,sy,7.,11.,17.,19.,gap)
        start=time.perf_counter();p,ok=app._pack_jobs_power(jobs,*args,obstacles=[]);msec=(time.perf_counter()-start)*1000
        assert ok and len(p)==len(jobs),(ok,len(p))
        assert app._validate_nest_placements(p,jobs,*args,[],True)[0]
        shapes=[app._placement_contour_geometry(q) for q in p]
        for i,g in enumerate(shapes):
            x,y,r,t=g.bounds;assert x>=args[2]-1e-7 and y>=args[4]-1e-7 and r<=sx-args[3]+1e-7 and t<=sy-args[5]+1e-7
            for z in shapes[:i]:
                assert g.intersection(z).area<1e-7 and g.distance(z)+1e-6>=gap,(i,g.distance(z))
        pockets=0
        for i in [i for i,q in enumerate(p) if q['pi']==0]:
            g=shapes[i]
            holes=box(*g.bounds).difference(Polygon(g.exterior)) if g.geom_type=='Polygon' else None
            if holes is not None:pockets+=sum(holes.covers(shapes[k]) for k,q in enumerate(p) if q['pi']==1)
        rest=(min(q.bounds[0] for q in shapes)-args[2]) if 'rechts' in corner else (sx-args[3]-max(q.bounds[2] for q in shapes))
        if appmod._COMBINED_RELEASE in ("1.3.64","1.3.65") and direction=='Automatisch':
            assert pockets>=15 and getattr(app,'_pocket_gain_mm',0)>45,(pockets,rest)
        print('POCKET',appmod._COMBINED_RELEASE,gap,corner,direction,'count',pockets,'rest_mm',round(rest,1),'ms',round(msec,1),'gain',getattr(app,'_pocket_gain_mm',0),getattr(app,'_last_nest_strategy',None),flush=True)
    if os.getenv('CUT_NEST_GUI')=='1':
        # Exercise the installed application class and live Tk controls using the
        # exact boot/inner modules from the candidate rather than a demo canvas.
        fixture,_=make(specs,'unten links')
        root=tk.Tk()
        try:
            appmod._combined_start_view=lambda args:(False,None)
            root.geometry('1250x830+20+20');root.update_idletasks()
            app=appmod.App(root)
            app._combined_shell.open_nesting()
            assert not app.gl_drag_enabled.get(),'OpenGL test must be opt-in'
            app._changing_plate=True
            try:
                for key,val in dict(sheet_x=2500,sheet_y=1380,margin_left=7,margin_right=11,margin_bottom=17,margin_top=19,gap=5,lead=1).items():
                    getattr(app,key).set(str(val))
                app.start_corner.set('unten links');app.nesting_fill_corner.set('unten links')
                app.rest_mode.set('Neue Vollplatte');app.plate_mode.set('Manuelle Größe')
                app.nesting_quality.set('Power');app.rotation_policy.set('0° + 90°')
                app.nesting_fill_direction.set('Automatisch')
                app.parts=fixture.parts
            finally:
                app._changing_plate=False
            app.placements=[];app.refresh_tree();root.update()
            def walk_widgets(w):
                yield w
                for c in w.winfo_children():yield from walk_widgets(c)
            def label(w):
                try:return str(w.cget('text'))
                except tk.TclError:return ''
            button=next(w for w in walk_widgets(root) if 'Neu verteilen' in label(w) and hasattr(w,'invoke'))
            t=time.perf_counter();button.invoke();root.update_idletasks();dt=(time.perf_counter()-t)*1000
            assert len(app.placements)==34,app.info.get()
            assert getattr(app,'_pocket_gain_mm',0)>45,vars(app).get('_last_nest_strategy')
            app.draw();root.update()
            shell=app._combined_shell
            assert len(shell.brand.find_withtag('calendar_logo'))==1
            header=list(shell._calendar_logos.values())[0]
            assert header.width() in (125,170) and header.height()>30
            assert app._calendar_watermark.width()==258
            for image in (header, app._calendar_watermark):
                w,h=image.width(),image.height()
                assert all(image.transparency_get(x,y) for x,y in [(0,0),(w-1,0),(0,h-1),(w-1,h-1)])
                assert sum(not image.transparency_get(x,y) for y in range(0,h,2) for x in range(0,w,2))>100
            print('PASS: Tk images have transparent corners and visible logo ink',flush=True)
            assert any(app.c.type(i)=='image' for i in app.c.find_withtag('branding'))
            shell.logo_on=False;shell._draw_header()
            assert not shell.brand.find_withtag('calendar_logo')
            shell.logo_on=True;shell._draw_header()
            assert len(shell.brand.find_withtag('calendar_logo'))==1
            print('PASS: calendar logo on Windows main header and nesting canvas, existing visibility toggle',flush=True)
            pi=max(range(len(app.placements)),key=lambda i:app._placement_contour_geometry(app.placements[i]).bounds[2])
            # Put one test part in the verified free scrap for a legal continuous
            # drag. Dragging a nested host directly to the right can correctly
            # stop against the strip currently sitting in its notch.
            p=app.placements[pi]
            assert all(app._manual_position_valid(pi,x,800.) for x in (1670.,1720.,1770.,1820.,1870.))
            p.update(x=1670.,y=800.)
            app.draw();root.update()
            old=(p['x'],p['y'])
            inside=app._placement_contour_geometry(p).representative_point()
            ax,ay=app._screen_to_sheet(0,0);bx,by=app._screen_to_sheet(100,100)
            x=round((inside.x-ax)*100/(bx-ax));y=round((inside.y-ay)*100/(by-ay))
            assert app._placement_hit_index(x,y)==pi,((x,y),pi,app._placement_hit_index(x,y))
            c=app.c
            c.event_generate('<ButtonPress-1>',x=x,y=y);root.update_idletasks()
            assert app._part_drag and app._part_drag['index']==pi,app._part_drag
            assert c.find_withtag(f'placement_{pi}'),'part drawing tag absent'
            start=time.perf_counter()
            for dx in (3,6,9,12,15,18,21,24,27,30):
                c.event_generate('<B1-Motion>',x=x+dx,y=y);root.update_idletasks()
            drag_ms=(time.perf_counter()-start)*1000
            assert app._part_drag.get('_manual_view_index') is not None
            c.event_generate('<ButtonRelease-1>',x=x+30,y=y);root.update()
            assert not app._part_drag and app.placements[pi]['x']>old[0]+5,(old,p,app.placements[pi])
            assert len(app.placements)==34
            assert app._validate_nest_placements(app.placements,app._all_program_jobs(),*app.vals()[:7],[],True)[0]
            print('WINDOWS_POCKET_DRAG',round(dt,1),round(drag_ms,1),round(app._pocket_gain_mm,1),len(app.placements),flush=True)
        finally:
            root.destroy()
