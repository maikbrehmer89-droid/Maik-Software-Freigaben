"""M&M Sidebar: the wheel scrolls the panel, not editable widget values."""
def _mm_sidebar_wheel_setup(app):
    import tkinter as tk
    left=getattr(app,'left_panel',None)
    w=getattr(app,'material_box',None)
    if left is None or w is None:
        return
    canvas=None
    while w is not None and w is not left:
        if isinstance(w,tk.Canvas):
            if canvas is not None:return
            canvas=w
        w=getattr(w,'master',None)
    if w is not left or canvas is None:return
    if getattr(app,'_mm_sidebar_wheel_canvas',None) is canvas:return
    tag="CutDesignerSidebarWheel"+str(canvas)
    root=canvas.winfo_toplevel()
    def scroll(event):
        d=getattr(event,'delta',0)
        num=getattr(event,'num',0)
        if num in (4,5):
            n=-3 if num==4 else 3
        elif isinstance(d,(int,float)) and d:
            n=(-1 if d>0 else 1)*max(1,abs(int(d))*3//120)
        else:
            return 'break'
        canvas.yview_scroll(n,'units')
        return 'break'
    def register(w):
        tags=w.bindtags()
        if tag not in tags:w.bindtags((tag,*tags))
    def enroll(start):
        register(start)
        for child in start.winfo_children():
            if child.winfo_toplevel() is root:enroll(child)
    def mapped(event):
        item=event.widget
        p=item
        while p is not None:
            if p is left:
                register(item)
                return
            p=getattr(p,'master',None)
            if isinstance(p,tk.Toplevel):return
    for sequence in ('<MouseWheel>','<Button-4>','<Button-5>'):
        canvas.bind_class(tag,sequence,scroll)
    # This one canvas used to attach/detach the application's global wheel
    # handler on hover. The scoped tags replace both hover hooks.
    canvas.unbind('<Enter>')
    canvas.unbind('<Leave>')
    enroll(left)
    root.bind('<Map>',mapped,add='+')
    app._mm_sidebar_wheel_canvas=canvas

_mm_sidebar_previous_install=install_export_fallback
def install_export_fallback(app):
    result=_mm_sidebar_previous_install(app)
    original_draw=app.draw
    def draw(self,*args,**kwargs):
        if getattr(self,'_mm_sidebar_wheel_canvas',None) is None:
            _mm_sidebar_wheel_setup(self)
        return original_draw(self,*args,**kwargs)
    app.draw=draw
    return result
