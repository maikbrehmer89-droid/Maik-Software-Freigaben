"""Actual Win32 editor + exact bundled toolbar and DXF export, no machine use."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import math, os, struct, marshal, zlib, subprocess, time, sys
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
import ezdxf

exe, packaged, folder=map(lambda a:Path(a).resolve(),sys.argv[1:4])
folder.mkdir()
inbox=folder/'inbox';inbox.mkdir()
profile=folder/'profile';profile.mkdir()
# Extract and execute the exact UTF-8 toolbar source included in the tested EXE.
data=packaged.read_bytes()
row=struct.Struct('!iIIIBc');cookie=struct.Struct('!8sIIII64s')
end=len(data)-cookie.size
magic,span,to,tl,pv,dll=cookie.unpack_from(data,end)
base=len(data)-span;i=base+to
while i<end:
 n,a,sz,raw,cmp,ty=row.unpack_from(data,i)
 name=data[i+row.size:i+n].rstrip(b'\0');i+=n
 if name==b'M_M_Automotive_DXF_LCC_v9_10_133':
  contents=data[base+a:base+a+sz]
  code=marshal.loads(zlib.decompress(contents) if cmp else contents)
  break
else:raise AssertionError('No wrapped shell')
def method(co,name):return next(x for x in co.co_consts if getattr(x,'co_name',None)==name)
wire=method(method(code,'_CombinedShell'),'_wire_program_numbers')
inline,=[x for x in wire.co_consts if isinstance(x,str) and 'def native_create(' in x]
assert 'Maßkette' in inline and 'Bogenränder' in inline
scope={'__name__':'cad_slot_panel'}
exec(compile(inline,'cad_slot_panel.py','exec'),scope)

root=tk.Tk();root.geometry('1100x680+30+30')
root.tk.call('tk','scaling',1.8)
menu=tk.Menu(root)
tabs=tk.Frame(root);tabs.pack(fill='x')
tab=tk.Button(tabs,text='CAD');tab.pack(side='left')
body=tk.Frame(root);body.pack(fill='both',expand=True)
host=tk.Frame(body);host.place(x=0,y=0,relwidth=1,relheight=1)
root.update()
u=c.WinDLL('user32',use_last_error=True)
u.FindWindowExW.argtypes=[w.HWND,w.HWND,w.LPCWSTR,w.LPCWSTR]
u.FindWindowExW.restype=w.HWND
u.PostMessageW.argtypes=[w.HWND,w.UINT,c.c_size_t,c.c_ssize_t];u.PostMessageW.restype=w.BOOL
host_id=host.winfo_id()
p=subprocess.Popen([str(exe)],cwd=folder,
    env={**os.environ,'CAD_MM_NATIVE_PARENT':str(host_id),'CAD_MM_INBOX':str(inbox),
          'CAD_MM_REVERSE_VIEW':'0','APPDATA':str(profile),'LOCALAPPDATA':str(profile),'USERPROFILE':str(profile)})
def wait(fn):
    stop=time.monotonic()+22
    while time.monotonic()<stop:
        root.update()
        if v:=fn():return v
        if p.poll() is not None:break
        time.sleep(.025)
    raise RuntimeError(f'Timeout; editor exit={p.poll()}')
def widgets(parent,kind):
    for w in parent.winfo_children():
        if isinstance(w,kind):yield w
        yield from widgets(w,kind)
try:
    e=wait(lambda:u.FindWindowExW(host_id,None,'CADMMEmbeddedDrawing',None))
    dummy=SimpleNamespace(cad_hwnd=e,cad_host=host,nav_tabs=tabs,cad_tab=tab,
                          showing_cad=True,tk=tk,menu=menu)
    panel=scope['install'](dummy)
    dummy.slot_measure_button.invoke()
    root.update()
    assert panel.winfo_ismapped() and panel.winfo_height()>0
    assert host.winfo_y()>=panel.winfo_height(),(host.winfo_y(),panel.winfo_height())
    mode=next(c for c in widgets(panel,ttk.Combobox) if 'Punkt A/B' in c['values'])
    def set_combo(box,label):
        box.set(label);box.event_generate('<<ComboboxSelected>>');root.update()
    set_combo(mode,'Punkt A/B')
    put=next(x for x in widgets(panel,ttk.Button) if x['text']=='Setzen')
    def populate(values):
        entries=[x for x in widgets(panel,ttk.Entry)
                 if not isinstance(x,ttk.Combobox) and x.winfo_ismapped()]
        assert len(entries)==len(values)
        for ent,v in zip(entries,values):
            ent.delete(0,tk.END);ent.insert(0,v)
        put.invoke()
    for vals in [('33','30','113','13'),('33','-30','113','13'),
                 ('148','50','218','10'),('148','-50','218','10')]:
        populate(vals)
        assert any(l.cget('textvariable') and l.getvar(l.cget('textvariable'))=='Langloch gesetzt.'
                   for l in widgets(panel,ttk.Label))
        assert not any(isinstance(w,tk.Toplevel) for w in root.winfo_children())
    # Invalid row must not create another entity.
    populate(('148','-50','148','10'))
    # Arc edges and the classic midpoint entry alongside the ordinate layout.
    how=next(c for c in widgets(panel,ttk.Combobox) if 'Bogenränder' in c['values'])
    set_combo(how,'Bogenränder')
    populate(('140,5','80','176,5','13'))
    set_combo(mode,'Mitte')
    populate(('300','-20','30','10'))
    dummy.slot_measure_button.invoke()
    root.update()
    assert not panel.winfo_ismapped() and host.winfo_y()==0
    assert u.PostMessageW(e,0x805c,0,0)
    def read():
        for f in inbox.glob('*.dxf'):
            try:return ezdxf.readfile(f)
            except (OSError,ezdxf.DXFStructureError):pass
    d=wait(read);m=d.modelspace()
    assert len(m.query('LINE'))==12
    got=sorted((round(a.dxf.center.x,5),round(a.dxf.center.y,5),round(a.dxf.radius,5))
               for a in m.query('ARC'))
    expect=sorted((x,y,r) for xs,y,r in [
       ((33,113),30,6.5),((33,113),-30,6.5),((148,218),50,5),((148,218),-50,5),
       ((147,170),80,6.5),((290,310),-20,5)] for x in xs)
    assert got==expect,(got,expect)
    print('PASS: Windows toolbar with one Setzen, all four drawing slots, edges, midpoint and actual DXF.')
finally:
    if p.poll() is None:p.terminate()
    p.wait(timeout=10)
    root.destroy()
