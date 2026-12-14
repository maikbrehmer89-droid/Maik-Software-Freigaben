"""Additive input panel for the tested native 1.3.66 numeric controls."""
from decimal import Decimal, InvalidOperation
import re

MODES = ("Bogenmitten A und B", "Bogenmitte A + Punktabstand",
         "Bogenenden A und B", "Bogenende A + Gesamtlänge")

def decimal(text):
    text = text.strip().replace(",", ".")
    if not re.fullmatch(r"[+-]?(?:[0-9]{1,6}(?:\.[0-9]{1,3})?|\.[0-9]{1,3})", text):
        raise ValueError("Bitte Maße als Zahlen in mm eingeben.")
    return Decimal(text)

def output(text):
    if abs(text) > 999999 or text != text.quantize(Decimal(".01")):
        raise ValueError("Das Eingabefeld unterstützt hier höchstens zwei Nachkommastellen; nicht gerundet.")
    return format(text, ".2f").replace(".", ",")

def measures(mode, fields, left=False):
    if mode not in range(4):
        raise ValueError("Bemaßungsart fehlt.")
    ax, ay, width = (decimal(fields[k]) for k in (0, 1, 4))
    if width <= 0:
        raise ValueError("Die Breite muss größer als 0 sein.")
    bx = decimal(fields[2])
    if mode in (0, 2):
        if ay != decimal(fields[3]):
            raise ValueError("Diese Eingabe unterstützt waagerechte Langlöcher: Y von A und B muss gleich sein.")
    else:
        if bx <= 0:
            raise ValueError("Abstand bzw. Gesamtlänge muss größer als 0 sein.")
        bx = ax + (-bx if left else bx)
    span = abs(bx - ax)
    if span <= (width if mode >= 2 else 0):
        raise ValueError("Die Punkte sind zu nah beieinander.")
    return tuple(map(output, (span if mode >= 2 else span + width, width, (ax+bx)/2, ay)))

def stage_controls(port, values):
    ids = (101, 102, 103, 104)
    port.check(ids)
    old = [port.get(k) for k in ids]
    touched = []
    try:
        for i,k in enumerate(ids):
            # Include the current field in rollback even if its setter raises.
            touched.append((k, old[i]))
            port.set(k, values[i])
        if any(decimal(port.get(k)) != decimal(v) for k,v in zip(ids, values)):
            raise ValueError("Die CAD-Felder haben die Werte nicht unverändert angenommen.")
    except Exception as exc:
        failed = False
        for k,value in reversed(touched):
            try:
                port.set(k,value)
                failed |= port.get(k) != value
            except Exception:
                failed = True
        if failed:
            raise ValueError("Werte nicht sicher übernommen. Bitte vor „Setzen“ alle vier CAD-Felder prüfen.") from exc
        raise

def native_port(shell):
    from ctypes import (WinDLL, c_int, c_size_t, c_ssize_t, c_wchar_p,
                        POINTER, byref, create_unicode_buffer, addressof)
    from ctypes.wintypes import HWND, DWORD, BOOL
    import sys
    if sys.platform != "win32" or not shell.showing_cad or not shell.cad_hwnd:
        raise ValueError("Bitte zuerst das CAD-Zeichenfenster öffnen.")
    u = WinDLL("user32", use_last_error=True)
    specs = {"GetClassNameW": (c_int, HWND, c_wchar_p, c_int),
             "GetDlgItem": (HWND, HWND, c_int),
             "GetParent": (HWND, HWND),
             "IsWindow": (BOOL, HWND), "IsWindowVisible": (BOOL, HWND),
             "IsWindowEnabled": (BOOL, HWND),
             "GetWindowThreadProcessId": (DWORD, HWND, POINTER(DWORD)),
             "SendMessageTimeoutW": (c_ssize_t,HWND,DWORD,c_size_t,c_ssize_t,DWORD,DWORD,POINTER(c_size_t))}
    for n,(restype,*argtypes) in specs.items():
        f=getattr(u,n);f.argtypes=argtypes;f.restype=restype
    w = shell.cad_hwnd
    def cls(h):
        b=create_unicode_buffer(128);u.GetClassNameW(h,b,len(b));return b.value
    def pid(h):
        p=DWORD();u.GetWindowThreadProcessId(h,byref(p));return p.value
    class Port:
        fields = {}
        def check(self, ids):
            p=pid(w)
            if (not shell.showing_cad or shell.cad_hwnd!=w or not u.IsWindow(w) or
                not u.IsWindowVisible(w) or cls(w)!="CADMMEmbeddedDrawing" or not p):
                raise ValueError("Kein erreichbares CAD-Zeichenfenster.")
            mapped={}
            for k in ids:
                h=u.GetDlgItem(w,k)
                if (not h or u.GetParent(h)!=w or pid(h)!=p or cls(h).lower()!="edit" or
                    not u.IsWindowVisible(h) or not u.IsWindowEnabled(h)):
                    raise ValueError("Bitte im CAD zuerst das Langloch-Werkzeug öffnen.")
                mapped[k]=h
            self.fields=mapped
        def call(self,k,msg,value,buffer):
            h=self.fields[k]
            if not shell.showing_cad or shell.cad_hwnd!=w or h!=u.GetDlgItem(w,k):
                raise ValueError("CAD-Zeichenfenster hat sich geändert.")
            result=c_size_t()
            if not u.SendMessageTimeoutW(h,msg,value,addressof(buffer),2,400,byref(result)):
                raise ValueError("Das CAD-Zeichenfenster antwortet nicht.")
            return result.value
        def get(self,k):
            b=create_unicode_buffer(64)
            if self.call(k,0xD,len(b),b)>=len(b)-1:
                raise ValueError("CAD-Feld ist nicht lesbar.")
            return b.value
        def set(self,k,text):
            b=create_unicode_buffer(text)
            if not self.call(k,0xC,0,b):
                raise ValueError("CAD-Feld wurde nicht übernommen.")
    return Port()

def install(shell):
    from tkinter import ttk, BooleanVar, StringVar, Toplevel, messagebox
    active = None
    def show():
        nonlocal active
        if active is not None and active.winfo_exists():
            active.lift();return
        if not shell.showing_cad:
            messagebox.showinfo("Langloch", "Bitte zuerst die CAD-Ansicht öffnen.", parent=shell.root)
            return
        win=active=Toplevel(shell.root)
        win.title("Langloch nach Zeichnungsmaßen")
        win.transient(shell.root)
        p=ttk.Frame(win,padding=12);p.grid(sticky="nsew")
        mode=ttk.Combobox(p,values=MODES,state="readonly",width=35)
        mode.grid(row=0,column=1,sticky="we");mode.current(0)
        ttk.Label(p,text="Bemaßung").grid(row=0,column=0,sticky="w")
        values=[StringVar(win) for _ in range(5)]
        labels=[]; entries=[]
        for i,v in enumerate(values):
            lab=ttk.Label(p);lab.grid(row=i+1,column=0,sticky="w",padx=(0,8))
            e=ttk.Entry(p,textvariable=v);e.grid(row=i+1,column=1,sticky="we")
            labels.append(lab);entries.append(e)
        direction=ttk.Combobox(p,values=("Nach rechts","Nach links"),state="readonly")
        direction.current(0);direction.grid(row=4,column=1,sticky="we")
        verified=BooleanVar(win,value=False)
        ttk.Checkbutton(p,variable=verified,text="Im CAD: waagerechtes Langloch, „Gesamt“ und richtiger Bezug").grid(
            row=6,columnspan=2,sticky="w",pady=(7,2))
        info=StringVar(win)
        ttk.Label(p,textvariable=info,wraplength=390).grid(row=7,columnspan=2,sticky="w",pady=(3,6))
        def evaluate(*_):
            try:
                a=measures(mode.current(),[v.get() for v in values],direction.current()==1)
                info.set(f"CAD-Eingabe: {a[0]} × {a[1]} mm, dX {a[2]}, dY {a[3]}")
            except (ValueError,InvalidOperation):
                info.set("Alle Maße in mm eingeben.")
        def change(_=None):
            m=mode.current(); outer=m>=2; dist=m%2==1
            base="Bogenende" if outer else "Bogenmitte"
            text=(base+" A: X",base+" A: Y",
                  ("Gesamtlänge" if outer else "Punktabstand") if dist else base+" B: X",
                  "Richtung" if dist else base+" B: Y","Breite / Ø")
            for lab, caption in zip(labels,text):lab.configure(text=caption)
            for v in values[:4]:v.set("")
            if dist:entries[3].grid_remove();direction.grid()
            else:direction.grid_remove();entries[3].grid()
            evaluate()
        def apply():
            if not verified.get():
                info.set("Bitte im CAD erst „Langloch → Gesamt“ und den Bezug wählen, dann hier bestätigen.")
                return
            try:
                a=measures(mode.current(),[v.get() for v in values],direction.current()==1)
                stage_controls(native_port(shell),a)
            except Exception as exc:
                info.set(str(exc));return
            win.destroy()
            messagebox.showinfo("Langloch", "Werte stehen in den CAD-Feldern. Dort kurz prüfen und auf „Setzen“ klicken.", parent=shell.root)
        mode.bind("<<ComboboxSelected>>",change)
        direction.bind("<<ComboboxSelected>>",evaluate)
        for v in values:v.trace_add("write",evaluate)
        ttk.Button(p,text="In CAD-Felder übernehmen",command=apply).grid(row=8,column=1,sticky="e")
        ttk.Button(p,text="Abbrechen",command=win.destroy).grid(row=8,column=0,sticky="w")
        win.bind("<Escape>",lambda event:win.destroy())
        # Leave this nonmodal: the user can check or change mode in native CAD.
        change();entries[0].focus_set()
    shell.menu.add_command(label="Langloch nach Zeichnungsmaßen …",command=show)
    b=shell.tk.Button(shell.nav_tabs,text="Langloch A/B …",command=show,
                      bg="#33343a",fg="#f1f3f7",relief="flat",padx=7,pady=4)
    b.pack(side="left",after=shell.cad_tab,padx=(0,5),pady=4)
    shell.slot_measure_button=b
