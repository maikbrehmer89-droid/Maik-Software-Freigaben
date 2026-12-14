"""Actual Win32 editor QA on synthetic work copies only."""
from qa_win32 import *
from collections import Counter
import hashlib
u.ShowWindow.argtypes=[w.HWND,c.c_int]
u.SetForegroundWindow.argtypes=[w.HWND]
u.ClientToScreen.argtypes=[w.HWND,c.POINTER(w.POINT)]
u.GetClientRect.argtypes=[w.HWND,c.POINTER(w.RECT)]
u.GetMenuItemRect.argtypes=[w.HWND,w.HMENU,w.UINT,c.POINTER(w.RECT)]
u.GetMenuStringW.argtypes=[w.HMENU,w.UINT,w.LPWSTR,c.c_int,w.UINT]
u.GetMenuItemCount.argtypes=[w.HMENU]
u.GetMenuState.argtypes=[w.HMENU,w.UINT,w.UINT]
u.GetDC.argtypes=[w.HWND];u.GetDC.restype=w.HDC
u.ReleaseDC.argtypes=[w.HWND,w.HDC]
pixel=bind(c.WinDLL('gdi32'),'GetPixel',w.DWORD,w.HDC,c.c_int,c.c_int)
keybd=bind(u,'keybd_event',None,w.BYTE,w.BYTE,w.DWORD,wp)
mouse=bind(u,'mouse_event',None,w.DWORD,w.DWORD,w.DWORD,w.DWORD,wp)
exe,folder=(Path(a).resolve() for a in sys.argv[1:3])
folder.mkdir(parents=True,exist_ok=False)
inbox=folder/'inbox';inbox.mkdir()
profile=folder/'profile';profile.mkdir()
fixture=folder/'disposable.dxf'
edges=[((-60,0),(60,0)),((60,0),(60,-65)),((60,-65),(-60,-65)),((-60,-65),(-60,0))]
extra=[((-100,-65),(-100,65)),((100,-65),(100,65))]
def fixture_text():
    a='0\nSECTION\n2\nHEADER\n9\n\u0024INSUNITS\n70\n4\n0\nENDSEC\n0\nSECTION\n2\nENTITIES\n'
    for (x,y),(xx,yy) in edges+extra:
        a+=f'0\nLINE\n8\n0\n10\n{x}\n20\n{y}\n11\n{xx}\n21\n{yy}\n'
    return a+'0\nCIRCLE\n8\n0\n10\n0\n20\n-25\n40\n10\n0\nENDSEC\n0\nEOF\n'
fixture.write_text(fixture_text(),encoding='ascii')
original=hashlib.sha256(fixture.read_bytes()).digest()
host=make(0,'STATIC','CAD Window QA',0x10CF0000,25,25,920,680,None,None,module(None),None)
assert host
def idle(t=.2):
    stop=time.monotonic()+t
    while time.monotonic()<stop:pump();time.sleep(.01)
env={**os.environ,'CAD_MM_NATIVE_PARENT':str(host),'CAD_MM_INBOX':str(inbox),
     'CAD_MM_REVERSE_VIEW':'0','APPDATA':str(profile),'LOCALAPPDATA':str(profile),'USERPROFILE':str(profile)}
def run(a=()):
    for f in inbox.glob('*.dxf'):f.unlink()
    p=subprocess.Popen([str(exe),*map(str,a)],cwd=folder,env=env)
    e=wait(lambda:find_child(host,None,'CADMMEmbeddedDrawing',None),'No embedded editor')
    idle(.35)
    u.SetForegroundWindow(host)
    idle()
    return p,e
def stop(p):
    p.terminate();p.wait(timeout=10);idle()
def move(e,x,y):
    pt=w.POINT(x,y);assert u.ClientToScreen(e,c.byref(pt))
    assert u.SetCursorPos(pt.x,pt.y)
    idle(.09)
def tap(vk):
    keybd(vk,0,0,0);keybd(vk,0,2,0);idle()
def mouseclick(flag):
    mouse(flag,0,0,0,0);idle(.05);mouse(flag*2,0,0,0,0);idle(.12)
def outline_pixels(e):
    r=w.RECT();assert u.GetClientRect(e,c.byref(r))
    dc=u.GetDC(e);assert dc
    rows=[]
    try:
        # Fixture's only long horizontal lines in the middle are its two edges.
        # Determine their exact pixels from the displayed window, not a fixed DPI.
        x=r.right//2+24
        for y in range(165,r.bottom-44):
            px=[pixel(dc,x+dx,y) for dx in (-20,-10,0,10,20,30,40)]
            if all(130<(p&255) and 135<((p>>8)&255) and p!=0xffffffff for p in px):
                if not rows or y-rows[-1][-1]>3:rows.append([])
                rows[-1].append(y)
    finally:u.ReleaseDC(e,dc)
    if len(rows)<2:raise AssertionError(f'Outline pixels not found: {r.right}x{r.bottom} {rows}')
    # Longest-distance pair is suitable for the sole part; reject caption-size hits.
    y0,y1=rows[0][len(rows[0])//2],rows[-1][len(rows[-1])//2]
    assert y1-y0>=75,(y0,y1,rows)
    return x,y0,y1
def popup(p,e,x,y,disabled=False,actual=True):
    move(e,x,y)
    if actual:mouseclick(8)
    else:assert post(e,0x205,0,x+(y<<16))
    h=wait(lambda:window(p,lambda h:txt(classname,h)=='#32768'),'Popup not visible')
    menu=send(h,0x1e1)
    n=u.GetMenuItemCount(menu)
    assert n in (10,11),n
    labels=[]
    for i in range(n):
        b=c.create_unicode_buffer(256)
        u.GetMenuStringW(menu,i,b,len(b),0x400)
        labels.append(b.value)
    assert 'Feinansicht' in labels and any(l.startswith('Verbinden') for l in labels),labels
    i=next(i for i,l in enumerate(labels) if l.startswith('Bereinigen'))
    assert bool(u.GetMenuState(menu,i,0x400)&3)==disabled,(labels,disabled)
    return h,menu,i
def choose(popup):
    h,menu,i=popup
    rc=w.RECT()
    if u.GetMenuItemRect(None,menu,i,c.byref(rc)) and rc.right>rc.left:
        assert u.SetCursorPos((rc.left+rc.right)//2,(rc.top+rc.bottom)//2)
        idle(.08);mouseclick(2)
    else:
        tap(0x23);tap(0x0d)
def confirm(p,yes):
    d=wait(lambda:window(p,lambda h:txt(classname,h)=='#32770' and 'Auswahl bereinigen' in txt(title,h)),
           'Keep-selection confirmation did not appear')
    lines=' '.join(get(q) for q in child_controls(d))
    assert '5 markierte Elemente' in lines and '2 NICHT markierte' in lines,lines
    assert 'STRG + Z' in lines
    dobutton(d,6 if yes else 7)
    wait(lambda:not visible(d),'Confirmation did not close')
    idle()
def compare(e,expected_edges):
    assert post(e,0x805C,0,0)
    def outcome():
        f=next(iter(inbox.glob('*.dxf')),None)
        if f:return ('dxf',f)
        dialog=window(p,lambda h:txt(classname,h)=='#32770' and
                      (txt(title,h)=='Maßstab nicht geprüft' or ('optional' in txt(title,h) and 'DXF exportieren' in txt(title,h))))
        return ('scale-warning',dialog) if dialog else None
    status,d=wait(outcome,'Neither a DXF handoff nor the optional scale warning appeared')
    if status!='dxf':
        # This is known synthetic millimetre geometry. Confirm the standard
        # optional warning; the DXF is only written to the disposable test inbox.
        dobutton(d,6)
        d=wait(lambda:next(iter(inbox.glob('*.dxf')),None),'DXF not generated after standard scale warning')
    idle(.2)
    # Native writer uses LF or CRLF and creates only actual DXF entities.
    k=d.read_text(encoding='ascii',errors='replace').splitlines()
    items=list(zip((s.strip() for s in k[::2]),(s.strip() for s in k[1::2])))
    curves=[];lines=[];current={}
    def add():
        kind=current.get('0')
        def pt(x,y):return float(current[x]),float(current[y])
        if kind=='LINE':lines.append(tuple(sorted((pt('10','20'),pt('11','21')))))
        if kind=='CIRCLE':curves.append((*pt('10','20'),float(current['40'])))
    for group,val in items:
        if group=='0':add();current={}
        current[group]=val
    add()
    assert Counter(lines)==Counter(tuple(sorted(edge)) for edge in expected_edges),lines
    assert curves==[(0.,-25.,10.)],curves
    d.unlink()
p,e=run()
try:
    h,_,_=popup(p,e,470,380,disabled=True,actual=False)
    tap(0x1b);wait(lambda:not visible(h),'Empty popup did not dismiss')
finally:stop(p)

p,e=run([fixture])
try:
    x,y0,y1=outline_pixels(e)
    print(f'Located part at ({x},{y0}), opposite edge at y={y1}',flush=True)
    compare(e,edges+extra)
    move(e,x,y0)
    keybd(0x11,0,0,0)
    try:idle(.12);mouseclick(2)
    finally:keybd(0x11,0,2,0);idle()
    h,_,_=popup(p,e,x,y0)
    tap(0x1b);wait(lambda:not visible(h),'Popup did not cancel')
    choose(popup(p,e,x,y0));confirm(p,False)
    compare(e,edges+extra)
    choose(popup(p,e,x,(y0+y1)//2));confirm(p,True)
    compare(e,edges)
    # The scale confirmation from the prior capture may leave keyboard focus
    # on the test host. Restore it by clicking the real drawing canvas.
    move(e,x+185,(y0+y1)//2)
    mouseclick(2)
    idle(.16)
    keybd(0x11,0,0,0)
    try:
        idle(.12)
        tap(ord('Z'))
    finally:
        keybd(0x11,0,2,0);idle()
    compare(e,edges+extra)
    assert hashlib.sha256(fixture.read_bytes()).digest()==original
    print('PASS: actual context menu, cancellation, No, Yes, exact hole and contours, Ctrl+Z, original DXF unchanged',flush=True)
finally:stop(p)
