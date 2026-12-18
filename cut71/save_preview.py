"""Replacement for the existing M&M preview's save callback."""

def bind(batches, commit_print_options, drawing, material, program, self, status):
    def save_html():
        from pathlib import Path
        from tkinter import filedialog, messagebox
        from tempfile import NamedTemporaryFile
        from xml.sax.saxutils import escape, quoteattr
        import os
        import re

        class Paper:
            def __init__(self, portrait):
                self.size = (2100, 2970) if portrait else (2970, 2100)
                self.items = []

            def winfo_width(self):
                return self.size[0] + 16

            def winfo_height(self):
                return self.size[1] + 16

            def delete(self, tag):
                if tag != "all":
                    raise ValueError("Unbekanntes Vorschau-Element")
                self.items.clear()

            def number(self, value):
                return "%.4f" % float(value)

            def shape(self, tag, body, fill="", outline="", width=1, dash=(), **kw):
                if set(kw) - {"tags", "joinstyle", "capstyle"}:
                    raise ValueError("Unbekannte Zeichenoption in der Druckvorschau")
                style = " fill=" + quoteattr(fill or "none") + " stroke=" + quoteattr(outline or "none")
                style += ' stroke-width="' + self.number(width * 2.4) + '"'
                if dash:
                    style += ' stroke-dasharray="' + " ".join(self.number(x * 2.4) for x in dash) + '"'
                self.items.append("<" + tag + " " + body + style + "/>")

            def create_rectangle(self, x, y, x2, y2, **kw):
                self.shape("rect", 'x="%s" y="%s" width="%s" height="%s"' %
                           tuple(map(self.number, (min(x, x2), min(y, y2), abs(x2-x), abs(y2-y)))), **kw)

            def create_oval(self, x, y, x2, y2, **kw):
                self.shape("ellipse", 'cx="%s" cy="%s" rx="%s" ry="%s"' %
                           tuple(map(self.number, ((x+x2)/2, (y+y2)/2, abs(x2-x)/2, abs(y2-y)/2))), **kw)

            def points(self, coords):
                while len(coords) == 1 and isinstance(coords[0], (list, tuple)):
                    coords = coords[0]
                flat = [v for c in coords for v in (c if isinstance(c, (tuple,list)) else (c,))]
                if len(flat) % 2:
                    raise ValueError("Unvollständige Kontur")
                return 'points="' + " ".join(self.number(v) for v in flat) + '"'

            def create_polygon(self, *coords, **kw):
                self.shape("polygon", self.points(coords), **kw)

            def create_line(self, *coords, fill="black", **kw):
                self.shape("polyline", self.points(coords), outline=fill, **kw)

            def create_text(self, x, y, text="", fill="black", font=("Segoe UI", 9),
                            anchor="center", justify="center", angle=0, **kw):
                if set(kw) - {"tags"}:
                    raise ValueError("Unbekannte Textoption in der Druckvorschau")
                if not text:
                    return
                size = max(abs(float(font[1])), 7) * 3.55
                lines = str(text).split("\n")
                # Tk anchors the text block; the SVG y coordinate is a baseline.
                offset = 0.88 * size if anchor.startswith("n") else (
                    -(len(lines)-1)*1.12*size - 0.25*size if anchor.startswith("s")
                    else 0.34*size - (len(lines)-1)*0.56*size)
                align = "start" if anchor.endswith("w") else "end" if anchor.endswith("e") else "middle"
                transform = (' transform="rotate(%s %s %s)"' %
                             (self.number(-angle), self.number(x), self.number(y))) if angle else ""
                for i, line in enumerate(lines):
                    self.items.append('<text x="%s" y="%s"%s text-anchor="%s" font-family="Arial" font-weight="%s" font-size="%s" fill=%s>%s</text>' %
                        (self.number(x), self.number(y+offset+i*1.12*size), transform, align,
                         "bold" if "bold" in font[2:] else "normal", self.number(size),
                         quoteattr(fill), escape(line)))

            def svg(self):
                w, h = self.size
                if len(self.items) < 3 or self.items[0].split()[0] != "<rect" or self.items[1].split()[0] != "<rect":
                    raise ValueError("Die Druckseite konnte nicht aufgebaut werden.")
                return ('<svg xmlns="http://www.w3.org/2000/svg" width="%smm" height="%smm" viewBox="8 8 %d %d">' %
                        (w/10, h/10, w, h) + "".join(self.items[2:]) + "</svg>").encode("utf-8")

        root = self.root
        focused = root.focus_get()
        parent = focused.winfo_toplevel() if focused is not None else root
        number = program.get().strip()
        drawing_no = drawing.get().strip()
        suggested = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", number or drawing_no or "Druckvorschau")
        target = filedialog.asksaveasfilename(parent=parent, title="Druckvorschau als PDF speichern",
                defaultextension=".pdf", filetypes=(("PDF-Datei", "*.pdf"),),
                initialfile="Druckvorschau_" + suggested[:96] + ".pdf")
        if not target:
            return

        temporary = None
        try:
            path = Path(target)
            if path.suffix.casefold() != ".pdf":
                raise ValueError("Bitte einen Dateinamen mit der Endung .pdf wählen.")
            import pymupdf
            commit_print_options()
            self.print_material = material.get().strip()
            orientation = getattr(self, "print_orientation", "Querformat")
            with pymupdf.open() as pdf:
                for index, batch in enumerate(batches, 1):
                    paper = Paper(orientation == "Hochformat")
                    self._preview_page_on_canvas(paper, batch, index, len(batches),
                                drawing_no, number, orientation, quick=False)
                    with pymupdf.open(stream=paper.svg(), filetype="svg") as svg:
                        with pymupdf.open(stream=svg.convert_to_pdf(), filetype="pdf") as page:
                            if page.page_count != 1:
                                raise ValueError("Aus einer Vorschauseite wurde keine einzelne PDF-Seite.")
                            pdf.insert_pdf(page)
                if pdf.page_count != len(batches) or not pdf.page_count:
                    raise ValueError("Keine vollständigen Druckseiten vorhanden.")
                pdf.set_metadata({"title": "Druckvorschau " + number, "creator": "CAD Designer 2D"})
                with NamedTemporaryFile(prefix=".cad-pdf-", suffix=".tmp", dir=path.parent, delete=False) as f:
                    temporary = f.name
                pdf.save(temporary, deflate=True, garbage=3)
            os.replace(temporary, path)
            temporary = None
        except Exception as exc:
            messagebox.showerror("PDF speichern", f"Die PDF wurde nicht gespeichert:\n{exc}", parent=parent)
            return
        finally:
            if temporary is not None:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass
        status.set("PDF gespeichert: " + path.name)
    return save_html
