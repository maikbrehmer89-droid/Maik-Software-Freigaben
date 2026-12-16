"""One toolbar; one explicit insertion. Native insertion must be atomic.

Backend contract: create(spec) creates exactly one new slot in mm at the
absolute drawing coordinates. It either confirms it or rejects without
editing selected geometry. It must not simulate Setzen on a different tool.
"""
from dataclasses import dataclass
from decimal import Decimal
import re

@dataclass(frozen=True)
class Slot:
    x: Decimal
    y: Decimal
    length: Decimal
    width: Decimal
    vertical: bool

def mm(s):
    s=s.strip().replace(",",".")
    if not re.fullmatch(r"[+-]?(?:[0-9]{1,6}(?:\.[0-9]{1,2})?|\.[0-9]{1,2})",s):
        raise ValueError("Maße in mm mit höchstens zwei Nachkommastellen eingeben.")
    return Decimal(s)

def spec(mode, values, *, edge=False, vertical=False, distance=False, reverse=False, chain=False):
    x,y,a,w=map(mm,(values[0],values[1],values[2],values[4]))
    if w<=0:
        raise ValueError("Die Breite muss größer als 0 sein.")
    if mode=="Mitte":
        return checked(x,y,a,w,vertical)
    if mode!="Punkt A/B":
        raise ValueError("Bitte Mitte oder Punkt A/B wählen.")
    if chain:
        # A and B are ordinates from one datum, not incremental distances.
        # The second field is the common transverse coordinate.
        x,y,bx,by=(y,x,y,a) if vertical else (x,y,a,y)
    elif distance:
        if a<=0:
            raise ValueError("Der Abstand muss größer als 0 sein.")
        signed=-a if reverse else a
        bx,by=(x,y+signed) if vertical else (x+signed,y)
    else:
        bx,by=a,mm(values[3])
    dx,dy=bx-x,by-y
    if not dx and not dy:
        raise ValueError("Punkt A und B müssen verschieden sein.")
    if dx and dy:
        raise ValueError("A und B müssen waagerecht oder senkrecht liegen.")
    span=abs(dx or dy)
    return checked((x+bx)/2,(y+by)/2,span if edge else span+w,w,bool(dy))

def checked(x,y,length,width,vertical):
    if length<=width:
        raise ValueError("Die Gesamtlänge muss größer als die Breite sein.")
    if max(map(abs,(x,y,length,width)))>999999:
        raise ValueError("Das Maß liegt außerhalb des Zeichenbereichs.")
    # Midpoints on a half step (0.005 mm) are intentional. Never round them.
    return Slot(x,y,length,width,bool(vertical))

def native_create(shell, shape):
    """Invoke only the native slot-specific command. No legacy Setzen fallback."""
    import ctypes as c
    from ctypes import wintypes as w
    import sys
    if sys.platform!="win32" or not shell.showing_cad or not shell.cad_hwnd:
        raise RuntimeError("Das Windows-Zeichenfenster ist nicht erreichbar.")
    class Packet(c.Structure):
        _fields_=[("x",c.c_int64),("y",c.c_int64),("length",c.c_int64),("width",c.c_int64),
                  ("version",c.c_uint32),("axis",c.c_uint32)]
    class Msg(c.Structure):
        _fields_=[("id",c.c_size_t),("size",w.DWORD),("bytes",c.c_void_p)]
    expected=checked(shape.x,shape.y,shape.length,shape.width,shape.vertical)
    nums=[v*1000 for v in (expected.x,expected.y,expected.length,expected.width)]
    if not all(v==v.to_integral_value() for v in nums):
        raise ValueError("Das Maß lässt sich nicht ohne Rundung speichern.")
    assert c.sizeof(Packet)==40
    p=Packet(*map(int,nums),1,int(expected.vertical))
    msg=Msg(0x534C5431,c.sizeof(p),c.addressof(p))
    u=c.WinDLL("user32",use_last_error=True)
    u.GetParent.argtypes=[w.HWND];u.GetParent.restype=w.HWND
    u.IsWindowVisible.argtypes=[w.HWND];u.IsWindowVisible.restype=w.BOOL
    u.GetClassNameW.argtypes=[w.HWND,w.LPWSTR,c.c_int];u.GetClassNameW.restype=c.c_int
    host=shell.cad_host.winfo_id()
    hw=shell.cad_hwnd
    name=c.create_unicode_buffer(80)
    if (not u.IsWindowVisible(hw) or u.GetParent(hw)!=host or
        not u.GetClassNameW(hw,name,len(name)) or name.value!="CADMMEmbeddedDrawing"):
        raise RuntimeError("Das CAD-Zeichenfenster hat sich geändert.")
    call=u.SendMessageTimeoutW
    call.argtypes=[w.HWND,w.UINT,c.c_size_t,c.c_ssize_t,w.UINT,w.UINT,c.POINTER(c.c_size_t)]
    call.restype=c.c_ssize_t
    out=c.c_size_t()
    if not call(hw,0x004A,host,c.addressof(msg),0x0022,1500,c.byref(out)):
        raise RuntimeError("Keine Bestätigung vom CAD. Zeichnung prüfen, bevor du erneut setzt.")
    if out.value!=0x534C5401:
        raise ValueError("Langloch nicht gesetzt. Laufende CAD-Werkzeuge beenden und Version prüfen.")
    return True

def install(shell,create=None):
    """Build the inline controls without a separate window or secondary commit."""
    from tkinter import ttk,StringVar
    if create is None:
        create=lambda shape:native_create(shell,shape)
    panel=ttk.Frame(shell.cad_host.master,padding=(7,4))
    mode=StringVar(panel,"Mitte")
    how=StringVar(panel,"Bogenmitten")
    ab_format=StringVar(panel,"Maßkette")
    direction=StringVar(panel,"Waagerecht →")
    chain_axis=StringVar(panel,"Waagerecht")
    status=StringVar(panel)
    values=[StringVar(panel) for _ in range(5)]
    options=ttk.Frame(panel); options.grid(row=0,column=0,sticky='w')
    fields=ttk.Frame(panel); fields.grid(row=1,column=0,sticky='w',pady=(4,0))
    mode_pick=ttk.Combobox(options,values=("Mitte","Punkt A/B"),textvariable=mode,state="readonly",width=12)
    mode_pick.pack(side="left",padx=(0,5))
    kind=ttk.Combobox(options,values=("Bogenmitten","Bogenränder"),textvariable=how,state="readonly",width=13)
    entry_kind=ttk.Combobox(options,values=("Maßkette","A und B","A + Abstand"),textvariable=ab_format,state="readonly",width=12)
    axis=ttk.Combobox(options,values=("Waagerecht →","Senkrecht ↑","Waagerecht ←","Senkrecht ↓"),textvariable=direction,state="readonly",width=14)
    datum_axis=ttk.Combobox(options,values=("Waagerecht","Senkrecht"),textvariable=chain_axis,state="readonly",width=14)
    labels=[]; entries=[]
    for i,var in enumerate(values):
        l=ttk.Label(fields);e=ttk.Entry(fields,textvariable=var,width=9)
        l.grid(row=0,column=i*2,sticky="w",padx=(0,3))
        e.grid(row=0,column=i*2+1,sticky="w",padx=(0,9))
        labels.append(l);entries.append(e)
    ttk.Label(panel,textvariable=status).grid(row=2,column=0,sticky="w",pady=(3,0))
    busy=False
    saved_placement=None
    def hide():
        nonlocal saved_placement
        if panel.winfo_manager()=="place":
            panel.place_forget()
            if saved_placement and shell.cad_host.winfo_manager()=="place":
                shell.cad_host.place_configure(**saved_placement)
            saved_placement=None
        else:
            panel.pack_forget()
    def change(clear=False):
        ab=mode.get()!="Mitte"; dist=ab and ab_format.get()=="A + Abstand"
        chain=ab and ab_format.get()=="Maßkette"
        for c in (kind,entry_kind,axis,datum_axis):c.pack_forget()
        shown=(kind,entry_kind,datum_axis) if chain else (kind,entry_kind,axis) if dist else (kind,entry_kind) if ab else (axis,)
        for c in shown:
            c.pack(side="left",padx=(0,5))
        captions=("Mitte X","Mitte Y","Gesamtlänge",None,"Breite") if not ab else (
            "A: X","A: Y",("Gesamtlänge" if how.get()=="Bogenränder" else "Abstand") if dist else "B: X",
            None if dist else "B: Y","Breite")
        if chain:
            captions=("A: Y","X für beide","B: Y",None,"Breite") if chain_axis.get()=="Senkrecht" else (
                "A: X","Y für beide","B: X",None,"Breite")
        for l,e,t in zip(labels,entries,captions):
            if t:l.configure(text=t);l.grid();e.grid()
            else:l.grid_remove();e.grid_remove()
        if clear:
            for v in values:v.set("")
        status.set("A und B ab derselben Nullkante eingeben, nicht addieren." if chain else
                   "Koordinaten in mm, bezogen auf den Zeichnungsnullpunkt.")
    def insert():
        nonlocal busy
        if busy:return
        if not shell.showing_cad or not shell.cad_host.winfo_ismapped():
            status.set("Bitte die CAD-Ansicht öffnen.");return
        busy=True
        try:
            a=direction.get()
            chain=mode.get()=="Punkt A/B" and ab_format.get()=="Maßkette"
            shape=spec(mode.get(),[v.get() for v in values],edge=how.get()=="Bogenränder",
                       vertical=chain_axis.get()=="Senkrecht" if chain else a.startswith("Senkrecht"),
                       distance=ab_format.get()=="A + Abstand",
                       reverse=a.endswith(("←","↓")),chain=chain)
            if create(shape) is not True:
                raise RuntimeError("Das Langloch wurde nicht bestätigt. Bitte die Zeichnung prüfen; nicht blind erneut setzen.")
            status.set("Langloch gesetzt.")
        except (ValueError,RuntimeError) as err:
            status.set(str(err))
        finally:busy=False
    ttk.Button(fields,text="Setzen",command=insert).grid(row=0,column=10,sticky="w",padx=(4,0))
    ttk.Button(options,text="Schließen",command=hide).pack(side="right")
    mode_pick.bind("<<ComboboxSelected>>",lambda _:change(True))
    entry_kind.bind("<<ComboboxSelected>>",lambda _:change(True))
    kind.bind("<<ComboboxSelected>>",lambda _:change(True))
    datum_axis.bind("<<ComboboxSelected>>",lambda _:change(True))
    def show():
        nonlocal saved_placement
        if not shell.showing_cad or not shell.cad_host.winfo_ismapped():return
        if panel.winfo_ismapped():hide();return
        change()
        if shell.cad_host.winfo_manager()=="place":
            original=shell.cad_host.place_info()
            # The Kombi host fills its body using place, not pack. Keep that
            # layout and reserve a strip without overlapping its Win32 child.
            if float(original.get("relheight") or 0)!=1.0:
                status.set("CAD-Ansicht zuerst vollständig öffnen.")
                return
            saved_placement={k:int(original.get(k) or 0) for k in ("y","height")}
            panel.place(x=0,y=0,relwidth=1)
            panel.update_idletasks()
            offset=panel.winfo_reqheight()
            shell.cad_host.place_configure(y=int(original.get("y") or 0)+offset,
                                          height=int(original.get("height") or 0)-offset)
            panel.lift()
        else:
            panel.pack(before=shell.cad_host,side="top",fill="x")
        entries[0].focus_set()
    def on_cad_hide(_event):
        if not shell.showing_cad:hide()
    shell.cad_host.bind("<Unmap>",on_cad_hide,add="+")
    shell.menu.add_command(label="Langloch …",command=show)
    b=shell.tk.Button(shell.nav_tabs,text="Langloch …",command=show,bg="#33343a",fg="#f1f3f7",relief="flat",padx=7,pady=4)
    b.pack(side="left",after=shell.cad_tab,padx=(0,5),pady=4)
    shell.slot_measure_button=b
    return panel
