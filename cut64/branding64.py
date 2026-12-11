class _CombinedShell:
    def _draw_header(self,event=None):
        import marshal as _marshal
        import types as _types
        import tkinter as _tk
        original=_types.FunctionType(_marshal.loads(__OLD_HEADER__),globals())
        show_logo=self.logo_on
        self.logo_on=False
        try:
            original(self,event)
        finally:
            self.logo_on=show_logo
        c=self.brand
        w=c.winfo_width()
        if not show_logo or w<620:return
        # The original header constructs the CAD title as items 2 and 3;
        # identify the text by value instead of relying on the item IDs.
        title_right=0
        for item in c.find_all():
            if c.type(item)=='text' and c.itemcget(item,'text') in ('CAD Designer','2D','Zeichnen  ·  Konstruieren  ·  Verschachteln'):
                bounds=c.bbox(item)
                if bounds:title_right=max(title_right,bounds[2])
        right=w-385
        left=title_right+14
        available=right-left
        if available<125:return
        name='logo_header.png' if available>=170 else 'logo_header_small.png'
        cache=getattr(self,'_calendar_logos',None)
        if cache is None:
            cache=self._calendar_logos={}
        if name not in cache:
            cache[name]=_tk.PhotoImage(master=self.root,data=__HEADER__ if name=='logo_header.png' else __SMALL__)
        c.create_image(right,33,anchor='e',image=cache[name],tags=('calendar_logo',))

class App:
    def draw_watermark(self,left,top,right,bottom):
        # Like the previous watermark, this is a display-only Canvas item.
        c=self.c
        w=c.winfo_width()
        if w<215:return
        if not hasattr(self,'_calendar_watermark'):
            self._calendar_watermark=tk.PhotoImage(master=c,data=__CANVAS__)
        logo=self._calendar_watermark
        if w<logo.width()+24:return
        c.create_image(w-16,28,anchor='ne',image=logo,tags=('branding',))
        c.create_text(w-16,34+logo.height(),anchor='ne',text='Software Made by Maik Brehmer',
                      font=('Segoe UI',8,'italic'),fill='#d2dce6',tags=('branding',))
