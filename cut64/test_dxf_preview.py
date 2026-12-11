"""Drive the actual Windows CAD toolbar, preview, export dialog, and print dialog."""
from ctypes import WinDLL, WINFUNCTYPE, c_int, c_size_t, c_ssize_t, c_void_p, c_wchar_p, create_unicode_buffer, addressof, byref, POINTER
from ctypes.wintypes import HWND, DWORD, RECT, BOOL, HDC
from pathlib import Path
import tempfile, subprocess, os, sys, tkinter as tk, time, ezdxf, pymupdf

u=WinDLL("user32",use_last_error=True)
kernel=WinDLL("kernel32",use_last_error=True)
g=WinDLL("gdi32",use_last_error=True)
def bind(lib,n,restype,*args):
    f=getattr(lib,n);f.argtypes=args;f.restype=restype
bind(u,"FindWindowExW",HWND,HWND,HWND,c_wchar_p,c_wchar_p)
bind(u,"GetDlgItem",HWND,HWND,c_int)
bind(u,"GetDlgCtrlID",c_int,HWND)
bind(u,"GetWindowTextW",c_int,HWND,c_wchar_p,c_int)
bind(u,"GetClassNameW",c_int,HWND,c_wchar_p,c_int)
bind(u,"GetWindowThreadProcessId",DWORD,HWND,POINTER(DWORD))
bind(u,"IsWindowVisible",BOOL,HWND)
bind(u,"IsWindow",BOOL,HWND)
bind(u,"GetClientRect",BOOL,HWND,POINTER(RECT))
bind(u,"GetDC",HDC,HWND);bind(u,"ReleaseDC",c_int,HWND,HDC)
bind(u,"RedrawWindow",BOOL,HWND,c_void_p,c_void_p,DWORD)
bind(g,"GetPixel",DWORD,HDC,c_int,c_int)
bind(u,"PostMessageW",BOOL,HWND,DWORD,c_size_t,c_ssize_t)
bind(u,"SendMessageTimeoutW",c_ssize_t,HWND,DWORD,c_size_t,c_ssize_t,DWORD,DWORD,POINTER(c_size_t))
CB=WINFUNCTYPE(BOOL,HWND,c_ssize_t)
bind(u,"EnumWindows",BOOL,CB,c_ssize_t)
bind(u,"EnumChildWindows",BOOL,HWND,CB,c_ssize_t)
def string(fn,h):
    b=create_unicode_buffer(512);fn(h,b,512);return b.value
def title(h):return string(u.GetWindowTextW,h)
def cls(h):return string(u.GetClassNameW,h)
def pid(h):
    p=DWORD();u.GetWindowThreadProcessId(h,byref(p));return p.value
def enum(win=None):
    out=[]
    @CB
    def add(h,l):
        out.append(h);return True
    if win:u.EnumChildWindows(win,add,0)
    else:u.EnumWindows(add,0)
    return out
def post(h,msg,wp=0,lp=0):
    assert u.PostMessageW(h,msg,wp,lp),(h,msg)
def set_text(h,value):
    b=create_unicode_buffer(value);r=c_size_t()
    assert h and u.SendMessageTimeoutW(h,12,0,addressof(b),2,2000,byref(r)),(h,value)
def click(h,x,y):
    post(h,0x201,1,x+(y<<16));post(h,0x202,0,x+(y<<16))
def hit(h,id):
    b=u.GetDlgItem(h,id)
    assert b and u.IsWindowVisible(b),(h,id)
    post(b,0xF5)
def find_output_edit(h):
    f=u.GetDlgItem(h,1152)
    if f:
        if cls(f)=="Edit":return f
        q=[c for c in enum(f) if cls(c)=="Edit" and u.IsWindowVisible(c)]
        if q:return q[0]
    f=u.GetDlgItem(h,1148)
    if f:
        q=[c for c in enum(f) if cls(c)=="Edit" and u.IsWindowVisible(c)]
        if q:return q[0]
    q=[c for c in enum(h) if cls(c)=="Edit" and u.IsWindowVisible(c)]
    return q[-1] if q else None
def check_pdf(path,mode):
    with pymupdf.open(path) as d:
        assert len(d)==1
        p=d[0];txt=p.get_text()
        assert p.rect.width>p.rect.height or mode=="driver",(p.rect,txt)
        assert "Winkel (Halterung für Maik)" in txt,(mode,txt)
        assert "Maße aus Geometrie" not in txt and "Zeichnung" not in txt.splitlines(),(mode,txt)
        assert "M&M" in txt and "AUTOMOTIVE" in txt and "CAD Designer" in txt,(mode,txt)
        assert "Cut Designer" not in txt,(mode,txt)
        if mode in ("side","single-angle"):
            assert txt.splitlines().count("10 mm")==1,(mode,txt)
        expected={
           "import":["120 mm","84 mm","Ø 10 mm","R 8 mm","Importmaßstab ungeprüft"],
           "side":["Flachansicht","Winkelansicht","184,68 mm","100 mm","10 mm","90°","2 × Ø 14 mm","126 mm","29 mm","50 mm"],
           "stacked":["Flachansicht","Winkelansicht","184,68 mm","100 mm","90°","Ø 14"],
           "single-angle":["Winkelansicht","100 mm","90°","10 mm"],
        }.get(mode,["73,5 mm"])
        for t in expected:assert t in txt,(t,txt)
        if mode in ("side","stacked"):
            assert "325 mm" not in txt,(mode,txt)
            flat=p.search_for("Flachansicht")[0];angle=p.search_for("Winkelansicht")[0]
            box=p.search_for("184,68 mm")[0];a=p.search_for("90°")[0]
            if mode=="side":
                assert flat.x0<box.x0<angle.x0<a.x0,(flat,box,angle,a)
                for line in p.get_drawings():
                    r=line["rect"]
                    if 135<r.y0<380:assert not(r.x0<100 and r.x1>650),line
            else:
                assert flat.y0<angle.y0 and box.y0<angle.y0<a.y0,(flat,box,angle,a)
        if mode=="side":
            p.get_pixmap(matrix=pymupdf.Matrix(.9,.9),alpha=False).save(path.with_suffix(".png"))
        image=p.get_pixmap(matrix=pymupdf.Matrix(1,1),alpha=False)
        assert image.width>300 and image.height>300
        logo=[r for r in p.get_drawings() if r['type']=='f' and 645<=r['rect'].x0<=805 and 23<=r['rect'].y0<=69]
        assert len(logo)>100 and any(r['fill'][2]>.42 and r['fill'][0]<.35 for r in logo),len(logo)
        for word in p.get_text("words"):
            assert 0<word[0]<word[2]<p.rect.width+1 and 0<word[1]<word[3]<p.rect.height+1,(word,p.rect)
        print("PASS one printable vector page:",mode, " | ".join(x for x in txt.splitlines() if x),flush=True)

exe=Path(sys.argv[1]).resolve();testdir=Path(sys.argv[2]).resolve();testdir.mkdir(exist_ok=True,parents=True)
root=tk.Tk();root.title("Cut Designer preview Windows QA");root.geometry("960x700+22+22")
frame=tk.Frame(root);frame.pack(fill="both",expand=True);root.update()
def pump(sec=.15):
    end=time.monotonic()+sec
    while time.monotonic()<end:root.update();time.sleep(.01)
def wait(fn,secs=13):
    end=time.monotonic()+secs
    while time.monotonic()<end:
        root.update()
        if v:=fn():return v
        time.sleep(.025)
    raise AssertionError("Windows state not reached: "+ repr([(title(h),cls(h)) for h in enum() if u.IsWindowVisible(h)]))
def find_win(proc,pred):
    return next((h for h in enum() if u.IsWindowVisible(h) and pid(h)==proc.pid and pred(h)),None)
def choose_save(window,path):
    edit=wait(lambda:find_output_edit(window))
    def send(h,msg,w=0,l=0):
        result=c_size_t()
        assert u.SendMessageTimeoutW(h,msg,w,l,2,2500,byref(result)),(h,msg)
        return result.value
    set_text(edit,"")
    for ch in str(path):send(edit,0x102,ord(ch))
    b=create_unicode_buffer(600)
    send(edit,0xD,600,addressof(b))
    print("Dialog filename control",title(window),cls(edit),u.GetDlgCtrlID(edit),repr(b.value),flush=True)
    assert b.value==str(path),(b.value,path)
    ok=u.GetDlgItem(window,1)
    assert ok
    post(ok,0xF5)
    try:wait(lambda:path.exists() and path.stat().st_size>100 and not u.IsWindow(window),20)
    except AssertionError:
        print("Output directory:",[str(x) for x in path.parent.glob('*')],flush=True)
        for folder in (Path.home(),Path.home()/"Documents",Path.cwd()):
            print(folder,[str(x) for x in folder.glob("DXF-Zeichnung*")],flush=True)
        raise


fixture=testdir/"Input dimensions.dxf"
d=ezdxf.new("R2010");d.units=4;s=d.modelspace()
for a,b in zip([(0,0),(120,0),(120,84),(0,84)],[(120,0),(120,84),(0,84),(0,0)]):s.add_line(a,b)
s.add_circle((25,51),5);s.add_arc((76,51),8,12,166);s.add_line((42,20),(75,34))
d.saveas(fixture)
def make_example(mode):
    dok=ezdxf.new("R2010");dok.units=4;g=dok.modelspace()
    def shape(points):
        for a,b in zip(points,points[1:]+points[:1]):g.add_line(a,b)
    if mode!="single-angle":
        dy=225 if mode=="stacked" else 0
        shape([(0,dy),(184.68,dy),(184.68,dy+100),(0,dy+100)])
        g.add_circle((29,50+dy),7);g.add_circle((155,50+dy),7)
    dx=225 if mode=="side" else 0
    shape([(dx,0),(dx+100,0),(dx+100,10),(dx+10,10),(dx+10,100),(dx,100)])
    path=fixture.with_name(mode+".dxf");dok.saveas(path);return path
files={"sketch":None,"import":fixture,**{mode:make_example(mode) for mode in ("side","stacked","single-angle")}}
for m,f in files.items():
    original=f.read_bytes() if f else None
    args=[str(exe)]+([str(f)] if f else [])
    proc=subprocess.Popen(args,cwd=testdir,env={**os.environ,"CAD_MM_NATIVE_PARENT":str(frame.winfo_id()),
                            "CAD_MM_REVERSE_VIEW":"0"})
    try:
        cad=wait(lambda:u.FindWindowExW(frame.winfo_id(),None,"CADMMEmbeddedDrawing",None));pump(.3)
        if m=="sketch":
            click(cad,57,45);pump()
            for id,val in ((101,"73.5"),(103,"20"),(104,"20")):set_text(u.GetDlgItem(cad,id),val)
            post(u.GetDlgItem(cad,101),0x100,13,0x001c0001);pump()
        click(cad,596,16)
        p=wait(lambda:find_win(proc,lambda h:cls(h)=="CutDesignerDxfPrintPreview"))
        for id in (1601,1602,1603,1604,1605):assert u.GetDlgItem(p,id)
        assert title(p)=="DXF-Druckvorschau · CAD Designer",title(p)
        set_text(u.GetDlgItem(p,1605),"Winkel (Halterung für Maik)")
        u.RedrawWindow(p,None,None,0x101);pump()
        rc=RECT();assert u.GetClientRect(p,byref(rc))
        dc=u.GetDC(p)
        try:
            assert g.GetPixel(dc,rc.right//2,rc.bottom//3)>0xc0c0c0
            assert g.GetPixel(dc,4,rc.bottom//2)<0x606060
        finally:u.ReleaseDC(p,dc)
        print("PASS actual Windows A4 preview with visible white sheet and print controls:",m,flush=True)
        hit(p,1602)
        sd=wait(lambda:find_win(proc,lambda h:"Druckblatt als PDF" in title(h)))
        pdf=testdir/(m+".pdf");choose_save(sd,pdf);check_pdf(pdf,m)
        if m=="side":
            with pymupdf.open(pdf) as d:
                target=d[0].search_for("10 mm")[0]
            scale=min((rc.right-22)/842,(rc.bottom-108)/595)
            width,height=int(842*scale+.5),int(595*scale+.5)
            px=(rc.right-width)//2+int((target.x0+4)*width/842+.5)
            py=93+(rc.bottom-106-height)//2+int((target.y0+3)*height/595+.5)
            click(p,px,py);pump()
            def save_variant(name):
                hit(p,1602);fout=testdir/(name+".pdf")
                save_dialog=wait(lambda:find_win(proc,lambda h:"Druckblatt als PDF" in title(h)))
                choose_save(save_dialog,fout)
                return fout
            hidden=save_variant("side-hidden")
            with pymupdf.open(hidden) as d:
                txt=d[0].get_text()
                assert "10 mm" not in txt and "90°" in txt and "Winkelansicht" in txt and "126 mm" in txt,txt
                n_hidden=len(d[0].get_drawings())
            with pymupdf.open(pdf) as d:
                assert len(d[0].get_drawings())>n_hidden,"dimension lines must be hidden as well"
            hit(p,1604);pump()
            restored=save_variant("side-restored")
            assert restored.read_bytes()==pdf.read_bytes(),"Reset did not reproduce unmodified sheet"
            set_text(u.GetDlgItem(p,1605),"");pump()
            blank=save_variant("side-empty-title")
            with pymupdf.open(blank) as d:
                words=d[0].get_text("words")
                assert {x[4] for x in words if x[1]<62}=={"M&M","AUTOMOTIVE"},words
            set_text(u.GetDlgItem(p,1605),"Profil links");pump()
            renamed=save_variant("side-renamed")
            with pymupdf.open(renamed) as d:
                assert "Profil links" in d[0].get_text() and "Winkel (Halterung für Maik)" not in d[0].get_text()

            print("PASS click thickness -> hide only that annotation in PDF, then reset",flush=True)
        if m=="sketch":
            hit(p,1601)
            printer=os.getenv("CUT_DXF_TEST_PRINTER","")
            dialog=wait(lambda:find_win(proc,lambda h:h!=p and cls(h)=="#32770"))
            if printer:
                printdlg_text=title(dialog);print("Windows printer dialog:",printdlg_text,flush=True)
                assert printdlg_text.lower() in ("print","drucken"),printdlg_text
                assert u.GetDlgItem(dialog,1)
                post(dialog,0x111,1)
                out=testdir/"printed.pdf"
                od=wait(lambda:find_win(proc,lambda h:"Print Output" in title(h) or "Druckausgabe" in title(h)),20)
                choose_save(od,out);wait(lambda:out.read_bytes().strip().endswith(b"%%EOF"),30)
                check_pdf(out,"driver")
            else:
                print("NO VIRTUAL PRINTER available on Windows runner:",title(dialog),flush=True)
                post(dialog,0x111,2)
                wait(lambda:not u.IsWindow(dialog))
        hit(p,1603);wait(lambda:not u.IsWindow(p))
        if f:assert f.read_bytes()==original,"Original DXF changed"
    finally:
        if proc.poll() is None:proc.terminate()
        proc.wait(timeout=10)
        pump()
root.destroy()
