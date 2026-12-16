"""Activate the exact bundled Gravur button with an actual native Windows editor."""
from qa_win32 import *
from pathlib import Path
from types import SimpleNamespace
import hashlib,marshal,struct,zlib,tkinter as tk
import ezdxf

exe, packaged, folder=map(lambda a:Path(a).resolve(),sys.argv[1:4])
folder.mkdir()
cbuf=struct.Struct('!8sIIII64s')
row=struct.Struct('!iIIIBc')
pkg=packaged.read_bytes()
end=len(pkg)-cbuf.size
_,span,ix,*_=cbuf.unpack_from(pkg,end)
base=len(pkg)-span
idx=base+ix
while idx<end:
    n,a,sz,_,cmp,_=row.unpack_from(pkg,idx)
    name=pkg[idx+row.size:idx+n].rstrip(b'\0');idx+=n
    if name==b'M_M_Automotive_DXF_LCC_v9_10_133':
        body=pkg[base+a:base+a+sz]
        code=marshal.loads(zlib.decompress(body) if cmp else body)
        break
else:raise AssertionError('No wrapper')
def find(co,name):
    return next(x for x in co.co_consts if getattr(x,'co_name',None)==name)
wire=find(find(code,'_CombinedShell'),'_wire_program_numbers')
inline,=[x for x in wire.co_consts if isinstance(x,str) and 'def _gravur_native(' in x]
scope={'__name__':'cad_slot_panel'}
exec(compile(inline,'cad_slot_panel.py','exec'),scope)
errors=[]
from tkinter import messagebox
messagebox.showinfo=lambda _title,msg,**_k:errors.append(msg)
root=tk.Tk();root.geometry('1100x680+30+30')
menu=tk.Menu(root); tabs=tk.Frame(root);tabs.pack(fill='x')
tab=tk.Button(tabs,text='CAD');tab.pack(side='left')
body=tk.Frame(root);body.pack(fill='both',expand=True)
host=tk.Frame(body);host.place(x=0,y=0,relwidth=1,relheight=1)
root.update()
profile=folder/'profile';profile.mkdir()
inbox=folder/'inbox';inbox.mkdir()
env={**os.environ,'CAD_MM_NATIVE_PARENT':str(host.winfo_id()),'CAD_MM_INBOX':str(inbox),
     'CAD_MM_REVERSE_VIEW':'0','APPDATA':str(profile),'LOCALAPPDATA':str(profile),'USERPROFILE':str(profile)}
shell=SimpleNamespace(cad_hwnd=None,cad_host=host,nav_tabs=tabs,cad_tab=tab,
                      showing_cad=True,tk=tk,menu=menu)
scope['install'](shell)
button=shell.engraving_button
root.update()
assert button['text']=='Gravur' and button.winfo_ismapped()
getrect=bind(u,'GetClientRect',w.BOOL,w.HWND,c.POINTER(w.RECT))
def scope_call():
    errors.clear()
    button.invoke()
    return not errors
def start(path=None):
    p=subprocess.Popen([str(exe),*([str(path)] if path else [])],cwd=folder,env=env)
    try:
        h=wait(lambda:find_child(host.winfo_id(),None,'CADMMEmbeddedDrawing',None),'No editor')
        shell.cad_hwnd=h
        wait(lambda:visible(h),'Editor not displayed')
        root.update()
        time.sleep(.25)
        return p,h
    except BaseException:
        p.terminate();p.wait(timeout=12)
        raise
def snapshot(p,h):
    for f in inbox.glob('*.dxf'):f.unlink()
    assert post(h,0x805C,0,0)
    def fresh():
        for f in inbox.glob('*.dxf'):
            try:
                if f.read_bytes().strip().endswith(b'EOF'):
                    return ezdxf.readfile(f)
            except (OSError,ezdxf.DXFStructureError):pass
        d=window(p,lambda q:txt(classname,q)=='#32770' and
            ('Maßstab nicht geprüft' in txt(title,q) or 'DXF exportieren' in txt(title,q)))
        if d:dobutton(d,6)
    return wait(fresh,'No CAD-to-inbox DXF',seconds=18)
def shapes(doc):
    return [(e.dxftype(),e.dxf.layer,{k:v for k,v in e.dxfattribs().items()
            if k not in ('handle','owner','layer')}) for e in doc.modelspace()]
for kind in ('LINE','ARC','CIRCLE','SLOT'):
    src=None
    if kind!='SLOT':
        src=folder/(kind+'.dxf')
        doc=ezdxf.new('R2010',units=4)
        m=doc.modelspace()
        if kind=='LINE':m.add_line((-60,-25),(60,25))
        if kind=='ARC':m.add_arc((0,0),35,200,350)
        if kind=='CIRCLE':m.add_circle((0,0),35)
        doc.saveas(src)
        src_hash=hashlib.sha256(src.read_bytes()).digest()
    p,h=start(src)
    try:
        assert not scope_call()
        if kind=='SLOT':
            from decimal import Decimal as D
            assert scope['native_create'](shell,scope['Slot'](D(0),D(0),D(36),D(13),False))
            # The existing slot tool selects the inserted native slot.
            marked=scope_call()
        else:
            assert [x[0] for x in shapes(snapshot(p,h))]==[kind]
            r=w.RECT();assert getrect(h,c.byref(r))
            marked=False
            # The single known contour is centered by fit-to-view. Scan actual
            # click points without assuming global desktop position or DPI.
            for y in range(r.bottom//2,r.bottom-56,6):
                for x in range(125,r.right-160,8):
                    arg=x+(y<<16);send(h,0x201,1,arg);send(h,0x202,0,arg)
                    if scope_call():marked=True;break
                if marked:break
        assert marked,(kind,errors)
        got=shapes(snapshot(p,h))
        assert got and all(e[1]=='GRAVUR' for e in got),(kind,got)
        assert sorted(e[0] for e in got)==(sorted(['LINE','LINE','ARC','ARC']) if kind=='SLOT' else [kind])
        assert scope_call(),errors
        after=shapes(snapshot(p,h))
        assert all(e[1]=='0' for e in after),(kind,after)
        assert [(a,b) for a,_,b in after]==[(a,b) for a,_,b in got]
        if src:assert hashlib.sha256(src.read_bytes()).digest()==src_hash
        print('PASS Gravur button, native Windows DXF and back:',kind,flush=True)
    finally:
        p.terminate();p.wait(timeout=12)
root.destroy()
