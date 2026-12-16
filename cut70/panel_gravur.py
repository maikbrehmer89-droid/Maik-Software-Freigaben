# Appended to the existing, byte-for-byte unchanged Langloch module.
_install_langloch = install

def _gravur_native(shell):
    import ctypes as c
    from ctypes import wintypes as w
    import sys
    if sys.platform != 'win32' or not shell.showing_cad or not shell.cad_host.winfo_ismapped():
        raise ValueError("Bitte zuerst die CAD-Ansicht öffnen.")
    if not (hw := shell.cad_hwnd):
        raise ValueError("Das CAD-Zeichenfenster ist noch nicht bereit.")
    class CopyData(c.Structure):
        _fields_ = [('id',c.c_size_t),('size',w.DWORD),('data',c.c_void_p)]
    msg = CopyData(0x47525631,0,None)
    u = c.WinDLL('user32',use_last_error=True)
    u.GetParent.argtypes=[w.HWND];u.GetParent.restype=w.HWND
    u.IsWindowVisible.argtypes=[w.HWND];u.IsWindowVisible.restype=w.BOOL
    u.GetClassNameW.argtypes=[w.HWND,w.LPWSTR,c.c_int];u.GetClassNameW.restype=c.c_int
    host = shell.cad_host.winfo_id()
    name = c.create_unicode_buffer(80)
    if (u.GetParent(hw) != host or not u.IsWindowVisible(hw)
        or not u.GetClassNameW(hw,name,len(name)) or name.value != 'CADMMEmbeddedDrawing'):
        raise ValueError("Das CAD-Zeichenfenster hat sich geändert.")
    call = u.SendMessageTimeoutW
    call.argtypes=[w.HWND,w.UINT,c.c_size_t,c.c_ssize_t,w.UINT,w.UINT,c.POINTER(c.c_size_t)]
    call.restype=c.c_ssize_t
    out=c.c_size_t()
    if not call(hw,0x004a,host,c.addressof(msg),0x0022,1500,c.byref(out)):
        raise ValueError("Keine Bestätigung vom CAD. Bitte erst die Zeichnung prüfen, nicht erneut drücken.")
    if out.value not in (0x47525601,0x47525602):
        raise ValueError("Keine geeignete Kontur gewählt. Wähle eine Schnitt- oder Gravurkontur. Puls und gemischte Gruppen bleiben unverändert.")
    return out.value

def install(shell,create=None):
    panel = _install_langloch(shell,create)
    from tkinter import messagebox
    def mark():
        try:
            _gravur_native(shell)
        except (ValueError,OSError) as exc:
            messagebox.showinfo("Gravur",str(exc),parent=shell.cad_host)
    b=shell.tk.Button(shell.nav_tabs,text="Gravur",command=mark,bg="#33343a",
                      fg="#f1f3f7",relief="flat",padx=7,pady=4)
    b.pack(side="left",after=shell.slot_measure_button,padx=(0,5),pady=4)
    shell.engraving_button=b
    return panel
