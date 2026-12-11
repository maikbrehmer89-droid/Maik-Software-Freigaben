"""Navigation through the exact shared M&M print batches."""
def _v66_install(shell):
    from tkinter import ttk
    from types import FunctionType
    app=shell.app
    root=shell.root
    native_batches=app._print_plate_batches
    native_export=type(app).export
    state={"key":None,"pages":(),"numbers":{},"meta":{},"window":None}
    def signature():
        return (tuple(app.vals() or ()), tuple((id(p), p.qty, p.allow_rotate,
                     id(getattr(p,"items",None))) for p in app.parts),
                tuple(tuple(sorted((k,repr(v)) for k,v in x.items())) for x in app.placements),
                getattr(app,"active_rest_id",None), shell.program_no,
                tuple(getattr(app,n).get() for n in
                ("sequence","plate_mode","rest_mode","nesting_quality","rotation_policy","nesting_fill_direction")))
    def new_pages():
        key=signature()
        if state["key"]!=key:
            pages=tuple(tuple(dict(x) for x in page) for page in native_batches() if page)
            state.update(key=key,pages=pages,numbers={},meta={})
        return state["pages"]
    def batches():
        return [[dict(x) for x in page] for page in new_pages()]
    def number(index):
        if index==0:return shell._ensure_program()
        seen=state["numbers"]
        if index not in seen:seen[index]=shell.program_numbers.reserve()
        return seen[index]
    app._print_plate_batches=batches
    for name,i,j,n in (("_preview_page_on_canvas",2,3,5),
                       ("_native_print_page",2,3,5),("_print_svg_for_plate",1,2,4)):
        old=getattr(app,name)
        def renderer(*args,_old=old,_i=i,_j=j,_n=n,**kwargs):
            if len(args)>_n and args[_j]>1 and args[_i]>1:
                args=list(args); args[_n]=number(args[_i]-1)
            return _old(*args,**kwargs)
        setattr(app,name,renderer)

    def is_pending():
        return any(getattr(getattr(shell,name,None),"pending",False)
                   for name in ("plate_edit","nesting_view"))
    def open_boards():
        existing=state["window"]
        if existing is not None and existing.winfo_exists():
            existing.lift();return
        if is_pending() or not app.placements:
            shell.messagebox.showinfo("Tafelplan","Bitte zuerst Teile verschachteln und die Berechnung abwarten.",parent=root)
            return
        try:
            shell._ensure_program()
            pages=new_pages()
        except (ValueError,OSError) as exc:
            shell.messagebox.showerror("Tafelplan",str(exc),parent=root);return
        if not pages:return
        key=state["key"]
        tk=shell.tk
        win=tk.Toplevel(root)
        state["window"]=win
        win.title("Tafelplan | M&M Nesting")
        win.transient(root)
        win.geometry(f"{min(1100,max(560,root.winfo_width()-30))}x{min(750,max(420,root.winfo_height()-50))}")
        win.minsize(520,360)
        bar=ttk.Frame(win,padding=7);bar.pack(fill="x")
        picker=ttk.Combobox(bar,state="readonly",width=18,
                            values=tuple(f"Tafel {i} von {len(pages)}" for i in range(1,len(pages)+1)))
        picker.pack(side="left")
        picker.current(1 if len(pages)>1 else 0)
        info=tk.StringVar(master=win)
        ttk.Label(bar,textvariable=info).pack(side="left",padx=10)
        ttk.Button(bar,text="Schließen",command=win.destroy).pack(side="right")
        canvas=tk.Canvas(win,bg="#202832",highlightthickness=0)
        canvas.pack(fill="both",expand=True)
        def display(_event=None):
            index=picker.current()
            if index<0:return
            if key!=signature() or key!=state["key"] or is_pending():
                info.set("Belegung geändert. Tafelplan neu öffnen."); save.configure(state="disabled")
                return
            try:
                nr=number(index)
                save.configure(state="normal")
                label=f"{len(pages[index])} Teile · Programm {nr}"
                info.set(label)
                app._preview_page_on_canvas(canvas,[dict(x) for x in pages[index]],index+1,len(pages),
                    getattr(app,"print_drawing_no",""),nr,"Querformat",False)
            except (OSError,ValueError) as exc:
                info.set(str(exc));save.configure(state="disabled")
        def export_page():
            index=picker.current()
            if index<0 or key!=signature() or key!=state["key"] or is_pending():
                shell.messagebox.showwarning("Tafelplan","Belegung geändert. Bitte Tafelplan neu öffnen.",parent=win)
                return
            if index==0:
                app.export()
                return
            absent=object()
            before={k:getattr(app,k,absent) for k in ("placements","active_rest_id","pending_plate_id",
                "pending_plate_meta","current_plate_id","manual_ids","force_plate_engrave_once")}
            exported=False
            def archived(path):
                nonlocal exported
                exported=True
                state["meta"][index]=(app.pending_plate_id,app.pending_plate_meta)
                return shell._archived_export(path,number(index))
            class NewFileOnly:
                def __init__(self, base):self.base=base
                def __getattr__(self,key):return getattr(self.base,key)
                def asksaveasfilename(self,*args,**kwargs):
                    from pathlib import Path
                    fn=self.base.asksaveasfilename(*args,**kwargs)
                    if fn and Path(fn).exists():
                        shell.messagebox.showwarning("LCC-Datei bereits vorhanden",
                            "Bitte einen neuen Dateinamen wählen. Keine Datei wurde überschrieben.",parent=win)
                        return ""
                    return fn
            try:
                if app.sequence.get()=="manuell":
                    shell.messagebox.showinfo("Manuelle Schnittreihenfolge",
                        "Für Folgetafeln bitte vor der Berechnung eine automatische Reihenfolge wählen.",parent=win)
                    return
                app.placements=[dict(x) for x in pages[index]]
                app.active_rest_id=None
                app.current_plate_id=tk.StringVar(master=win,value="")
                app.pending_plate_id,app.pending_plate_meta=state["meta"].get(index,(None,None))
                app.manual_ids=[]
                app.force_plate_engrave_once=False
                scope=dict(native_export.__globals__)
                scope["filedialog"]=NewFileOnly(scope["filedialog"])
                guarded=FunctionType(native_export.__code__,scope,native_export.__name__,
                                     native_export.__defaults__,native_export.__closure__)
                guarded.__kwdefaults__=native_export.__kwdefaults__
                _combined_numbered_export(guarded,app,number(index),shell.program_numbers,on_saved=archived)
            except (ValueError,OSError,RuntimeError,AttributeError) as exc:
                shell.messagebox.showerror("LCC-Export",str(exc),parent=win)
            finally:
                for k,v in before.items():
                    if v is not absent:setattr(app,k,v)
                    elif hasattr(app,k):delattr(app,k)
            if exported:
                info.set(f"{len(pages[index])} Teile · Programm {number(index)} gespeichert")
        save=ttk.Button(bar,text="Diese Tafel als LCC exportieren",command=export_page)
        save.pack(side="right",padx=6)
        picker.bind("<<ComboboxSelected>>",display)
        canvas.bind("<Configure>",display)
        win.bind("<Escape>",lambda event:win.destroy())
        win.grab_set()
        picker.focus_set()
        win.after_idle(display)
    shell.menu.add_command(label="Tafelplan …",command=open_boards)
    parent=shell.nav_tabs
    button=shell.tk.Button(parent,text="Tafeln …",command=open_boards,
          bg="#33343a",fg="#f1f3f7",relief="flat",padx=7,pady=4)
    button.pack(side="left",after=shell.mm_tab,padx=(0,5),pady=4)
    shell.board_button=button
