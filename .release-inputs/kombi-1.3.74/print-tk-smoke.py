"""Actual Windows Tk canvas; module extracted from packed release."""
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
import print_sheet_notes as m
with_head = SimpleNamespace(parts=[object()])
win=tk.Tk()
win.geometry("1000x800+0+0")
frame=ttk.Frame(win)
frame.pack(fill="both",expand=True)
c=tk.Canvas(frame)
c.pack(fill="both",expand=True)
win.update()
class Capture:
    target=c
    program_item=c.create_text(90,470,text="700001",font=("Arial",11))
    resize_args=0.25
cap=Capture()
def buttons(w,label):
    for x in w.winfo_children():
        if isinstance(x,ttk.Button) and x.cget("text")==label:return x
        a=buttons(x,label)
        if a:return a
m.attach_canvas(c,with_head,1,(50,50,900,550),2970,cap)
win.update()
responses=iter([(("V2A",),26), (("V2A neu",),32), (("Tafel zwei",),14)])
m.edit_text=lambda *a,**k:next(responses)
def click(x,y):
    c.event_generate("<Motion>",x=x,y=y)
    c.event_generate("<ButtonPress-1>",x=x,y=y)
    c.event_generate("<ButtonRelease-1>",x=x,y=y)
    win.update()
def button(label):buttons(win,label).invoke();win.update()
def click_first_note():
    note,=c.find_withtag(m.TAG)
    x0,y0,x1,y1=c.bbox(note)
    x,y=(x0+x1)//2,(y0+y1)//2
    assert note in c.find_overlapping(x-2,y-2,x+2,y+2),(c.bbox(note),c.gettags(note),x,y)
    click(x,y)
def noted(page):return m.note_rows(with_head,page)
button("Text aufs Blatt setzen");click(200,190)
assert noted(1)[0][2:]==(("V2A",),26),noted(1)
button("Text verschieben");click_first_note();click(300,220)
assert abs(noted(1)[0][0]-250/850)<1e-10
button("Text bearbeiten");click_first_note()
assert noted(1)[0][2:]==(("V2A neu",),32),(noted(1),c.bind("<Button-1>"),[(c.gettags(i),c.bbox(i)) for i in c.find_withtag(m.TAG)])
m.attach_canvas(c,with_head,2,(50,50,900,550),2970,cap)
m.paint_canvas(c,noted(2),(50,50,900,550),2970,True)
button("Text aufs Blatt setzen");click(750,300)
assert noted(2)[0][2:]==(("Tafel zwei",),14) and noted(1)[0][2][0]=="V2A neu"
def spins(w):
    for x in w.winfo_children():
        if isinstance(x,ttk.Spinbox):yield x
        yield from spins(x)
spin,=spins(win)
spin.set("30");spin.event_generate("<FocusOut>");win.update()
assert m.program_pt(with_head)==30
assert "bold" in c.itemcget(cap.program_item,"font") and c.itemcget(cap.program_item,"text")=="700001"
win.destroy()
print("PASS Windows Tk: free print position, page isolation, text movement, font size and unchanged program number")
