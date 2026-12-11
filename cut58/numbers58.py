class _CombinedProgramNumbers:
    def set_start(self,text):
        n=int(self.parse(text))
        if not 700001<=n<=799999:
            raise ValueError("Die automatische Startnummer muss zwischen 700001 und 799999 liegen.")
        self._atomic_text(self.base/"Startnummer.txt",str(n))

    def next_candidate(self):
        floor=700001
        config=self.base/"Startnummer.txt"
        if config.is_file():
            old=int(self.parse(config.read_text(encoding="ascii")))
            # Migrate legacy defaults or other old number series without
            # touching reservations, archived jobs or their file names.
            if floor<=old<=799999:
                floor=old
        used={int(p.stem) for p in self.base.glob("*.nr") if len(p.stem)<=8 and
              p.stem.isascii() and p.stem.isdecimal()}
        while floor<=799999 and floor in used:
            floor+=1
        return floor

    def reserve(self,manual=None):
        if manual is not None:
            number=self.parse(manual)
            try:(self.base/f"{int(number)}.nr").touch(exist_ok=False)
            except FileExistsError:raise ValueError("Diese Programmnummer wurde bereits vergeben.") from None
            return number
        i=self.next_candidate()
        while i<=799999:
            try:(self.base/f"{i}.nr").touch(exist_ok=False)
            except FileExistsError:i+=1;continue
            return str(i)
        raise ValueError("Der 7er-Nummernkreis ist ausgeschöpft. Bitte eine freie Nummer manuell vergeben.")

class _CombinedShell:
    def _wire_program_numbers(self):
        from tkinter import ttk
        target=self.menu
        try:
            for i in range((self.menu.index("end") or 0)+1):
                if self.menu.type(i)=="cascade" and self.menu.entrycget(i,"label")=="Speichern":
                    target=self.root.nametowidget(str(self.menu.entrycget(i,"menu")))
                    break
        except (self.tk.TclError,KeyError,TypeError):
            target=self.menu
        target.add_separator()
        target.add_command(label="Programmnummer ändern …",command=lambda:self.set_program_number("manual"))
        target.add_command(label="Neue Programmnummer",command=lambda:self.set_program_number("new"))
        target.add_command(label="Nächste Startnummer einstellen …",command=lambda:self.set_program_number("start"))
        target.add_separator()
        target.add_command(label="Zeichnungsnummer für Archiv …",command=self.set_archive_drawing)
        target.add_command(label="Zeichnungsarchiv öffnen",command=self.open_archive)
        target.add_command(label="Hauptordner fürs Archiv wählen …",command=self.choose_archive)
        for frame in self.root.winfo_children():
            for child in frame.winfo_children():
                if isinstance(child,self.tk.Label) and str(child.cget("textvariable"))==str(self.program_text):
                    b=ttk.Button(frame,textvariable=self.program_text,command=lambda:self.set_program_number("manual"))
                    b.pack(side="left",padx=8,before=child)
                    child.destroy()
                    return

    def _next_program_text(self):
        try:
            n=self.program_numbers.next_candidate()
            return f"Nächste Nr.: {n} · ändern …" if n<=799999 else "Programmnr. ändern …"
        except (ValueError,OSError):
            return "Programmnr. ändern …"

    def _set_active_program(self,number):
        self.program_no=number
        self.program_parts=tuple(self.app.parts) if number else ()
        self.app.print_program_no=number or ""
        self.program_text.set("Programmnr.: "+number+" · ändern …" if number else self._next_program_text())
        if number:
            for w in self._open_program_print_windows():
                if getattr(w,"_combined_program_parts",None)!=self.program_parts:
                    continue
                entry=getattr(w,"_combined_program_entry",None)
                if entry is not None and entry.winfo_exists():
                    name=str(entry.cget("textvariable"))
                    if name:
                        entry.setvar(name,number)

    def set_program_number(self,mode):
        from tkinter import simpledialog
        parent=self.root
        try:
            if mode=="start":
                value=simpledialog.askstring("Nummernkreis",
                    "Nächste automatische Programmnummer (700001 bis 799999):",
                    initialvalue=str(min(799999,self.program_numbers.next_candidate())),parent=parent)
                if value is not None:
                    self.program_numbers.set_start(value)
                    if not self.program_no:self.program_text.set(self._next_program_text())
                return
            windows=self._open_program_print_windows()
            if mode=="manual":
                focus=self.root.focus_get()
                if focus is not None and focus.winfo_toplevel() in windows:
                    parent=focus.winfo_toplevel()
                self._observe_program_parts()
                n=self.program_numbers.next_candidate()
                value=simpledialog.askstring("Programmnummer ändern",
                    "Programmnummer für diesen Auftrag (1 bis 8 Ziffern):\n"
                    "Bereits gespeicherte Dateien werden nicht umbenannt.",
                    initialvalue=self.program_no or (str(n) if n<=799999 else ""),parent=parent)
                if value is None:return
                if self.program_no and int(self.program_numbers.parse(value))==int(self.program_no):return
                self._set_active_program(self.program_numbers.reserve(manual=value))
                return
            if windows:
                self.messagebox.showinfo("Programmnummer","Bitte zuerst die Druckvorschau schließen.",parent=parent)
                return
            if self.program_no and not self.messagebox.askyesno("Neue Programmnummer",
               "Neue Nummer für den nächsten Auftrag vergeben? Bereits gespeicherte Dateien und Ausdrucke bleiben unverändert.",
               parent=parent):return
            self._set_active_program(self.program_numbers.reserve())
        except (ValueError,OSError) as exc:
            self.messagebox.showerror("Programmnummer",str(exc),parent=parent)

    def _lock_print_program_number(self,win):
        from tkinter import ttk
        for parent in win.winfo_children():
            widgets=parent.pack_slaves()
            for left,right in zip(widgets,widgets[1:]):
                if isinstance(left,ttk.Label) and str(left.cget("text"))=="Programmnr.:" and isinstance(right,ttk.Entry):
                    right.configure(state="readonly")
                    win._combined_program_entry=right
                    win._combined_program_parts=tuple(self.app.parts)
                    def change():
                        if win._combined_program_parts!=tuple(self.app.parts):
                            return self.messagebox.showinfo("Programmnummer",
                                "Diese Vorschau gehört zu einem früheren Auftrag. Bitte neu öffnen.",parent=win)
                        self.set_program_number("manual")
                    ttk.Button(parent,text="Nr. ändern …",command=change).pack(side="left",padx=(1,6),after=right)
                    return
