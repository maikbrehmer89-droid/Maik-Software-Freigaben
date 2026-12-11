from ctypes import WinDLL, c_int, c_size_t, c_ssize_t, c_void_p, c_wchar_p, create_unicode_buffer, addressof, byref, POINTER, sizeof, Structure
from ctypes.wintypes import HWND, DWORD, RECT, BOOL
from pathlib import Path
import tempfile, subprocess, os, sys, tkinter as tk, time, ezdxf

u=WinDLL("user32",use_last_error=True)
u.FindWindowExW.argtypes=[HWND,HWND,c_wchar_p,c_wchar_p];u.FindWindowExW.restype=HWND
u.PostMessageW.argtypes=[HWND,DWORD,c_size_t,c_ssize_t];u.PostMessageW.restype=BOOL
u.SetForegroundWindow.argtypes=[HWND];u.SetForegroundWindow.restype=BOOL
u.GetWindowThreadProcessId.argtypes=[HWND,POINTER(DWORD)];u.GetWindowThreadProcessId.restype=DWORD
u.GetDlgItem.argtypes=[HWND,c_int];u.GetDlgItem.restype=HWND
u.SendMessageTimeoutW.argtypes=[HWND,DWORD,c_size_t,c_ssize_t,DWORD,DWORD,POINTER(c_size_t)];u.SendMessageTimeoutW.restype=c_ssize_t
class Gui(Structure):
    _fields_=[("size",DWORD),("flags",DWORD),("active",HWND),("focus",HWND),("capture",HWND),
              ("menu",HWND),("move",HWND),("caret",HWND),("rect",RECT)]
u.GetGUIThreadInfo.argtypes=[DWORD,POINTER(Gui)];u.GetGUIThreadInfo.restype=BOOL
exe=Path(sys.argv[1]).resolve()

with tempfile.TemporaryDirectory(prefix="cut-enter-") as tmp:
    inbox=Path(tmp)/"inbox";inbox.mkdir()
    root=tk.Tk();root.title("Cut Designer: Windows Enter test");root.geometry("920x680+35+35")
    frame=tk.Frame(root);frame.pack(fill="both",expand=True);root.update()
    child=subprocess.Popen([str(exe)],cwd=tmp,env={**os.environ,"CAD_MM_NATIVE_PARENT":str(frame.winfo_id()),
                            "CAD_MM_INBOX":str(inbox),"CAD_MM_REVERSE_VIEW":"0"})
    def pump(sec=.08):
        end=time.monotonic()+sec
        while time.monotonic()<end:
            root.update();time.sleep(.005)
    def wait(fn):
        end=time.monotonic()+8
        while time.monotonic()<end:
            root.update()
            if v:=fn():return v
            time.sleep(.015)
        raise AssertionError("Windows editor did not reach expected state")
    def post(msg,wp=0,lp=0,hw=None):
        assert u.PostMessageW(hw or cad,msg,wp,lp)
    def mouse(msg,p,down=0):
        post(msg,down,p[0]+(p[1]<<16))
    def click(p):
        mouse(0x201,p,1);mouse(0x202,p);pump()
    def choose(i):
        click((13+i*22,45))
    def capture():
        g=Gui(size=sizeof(Gui));return bool(u.GetGUIThreadInfo(tid,byref(g)) and g.capture==cad)
    def enter(repeat=False,hw=None):
        post(0x100,13,(0x40000000 if repeat else 0)|0x001c0001,hw)
        post(0x102,13,0x001c0001,hw);pump()
    def drag(p,q,key=False):
        mouse(0x201,p,1);wait(capture);mouse(0x200,q,1);pump()
        if key:
            enter();assert not capture(),"Enter did not release drag/capture"
            enter(repeat=True)
        mouse(0x202,q);pump();assert not capture()
    def doc(n):
        old=set(inbox.glob("*.dxf"));post(0x805c)
        path=wait(lambda:next(iter(set(inbox.glob("*.dxf"))-old),None))
        d=ezdxf.readfile(path);entities=list(d.modelspace())
        assert len(entities)==n and all(e.dxftype()=="LINE" for e in entities),[(e.dxftype(),e.dxf.handle) for e in entities]
        return tuple((tuple(e.dxf.start),tuple(e.dxf.end)) for e in entities)
    def set_field(id,value):
        hw=u.GetDlgItem(cad,id);assert hw
        field=create_unicode_buffer(value);result=c_size_t()
        assert u.SendMessageTimeoutW(hw,0x0C,0,addressof(field),2,2000,byref(result))
        return hw
    try:
        cad=wait(lambda:u.FindWindowExW(frame.winfo_id(),None,"CADMMEmbeddedDrawing",None))
        tid=u.GetWindowThreadProcessId(cad,None);u.SetForegroundWindow(root.winfo_id());pump(.25)
        choose(2);drag((310,280),(375,310))
        l=doc(1)
        enter();enter();enter(repeat=True);assert doc(1)==l
        click((745,528));assert doc(1)==l
        print("PASS mouse-released line, repeated Enter, blank click and unchanged DXF coordinates",flush=True)
        choose(3);drag((450,275),(540,370),key=True)
        r=doc(5)
        assert r[:1]==l and all(a!=b for a,b in r[1:])
        assert {a for a,_ in r[1:]}=={b for _,b in r[1:]} and len({a for a,_ in r[1:]})==4
        enter();click((720,550));assert doc(5)==r
        print("PASS Enter during rectangle drag, key repeat and mouse release: one four-edge rectangle",flush=True)
        choose(2);enter();assert doc(5)==r # With no point picked, canvas Enter must not stamp a default line.
        drag((610,300),(650,355),key=True);assert doc(6)[:5]==r
        choose(7);click((210,410));click((250,420));enter()
        p=doc(7);click((205,565));enter();assert doc(7)==p
        print("PASS line during drag, idle tool Enter and finishing a polyline",flush=True)
        choose(2)
        field=set_field(101,"73.5")
        set_field(103,"21")
        set_field(104,"19")
        enter(hw=field)
        k=doc(8)
        assert k[:7]==p and sorted((k[-1][0][0],k[-1][1][0]))==[21,94.5] and k[-1][0][1]==k[-1][1][1]==19,k[-1]
        print("PASS Enter in numeric fields still makes exactly the requested 73.5 mm line",flush=True)
    finally:
        if child.poll() is None:child.terminate()
        child.wait(timeout=10)
        root.destroy()
