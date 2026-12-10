def _combined_grouped_bands(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles,*,direction=None):
    # Consecutive bands are optional; keep legacy placement for tight or
    # complicated jobs where a whole contiguous group cannot fit.
    if obstacles or not 3<=len(jobs)<=100 or not _combined_math.isfinite(gap) or gap<0:
        return None
    get=lambda name,default:getattr(getattr(app,name,None),"get",lambda:default)()
    direction=direction or get("nesting_fill_direction","")
    if direction not in ("Spalten füllen","Zeilen füllen"):
        return None
    groups={}
    for j in jobs:groups.setdefault(int(j["pi"]),[]).append(j)
    if not 2<=len(groups)<=50:return None
    m=_combined_math
    corner=get("nesting_fill_corner",get("start_corner","unten links"))
    right="rechts" in corner;top="oben" in corner
    columns=direction=="Spalten füllen"
    wmax,hmax=sx-ml-mr,sy-mb-mt
    if wmax<=0 or hmax<=0:return None
    reserve=gap+.02
    choices=[]
    for pi,group in sorted(groups.items(),key=lambda g:(-max(float(j.get("area",0)) for j in g[1]),g[0])):
        part=app.parts[pi]
        angles=[a for a in app._part_angle_options(part)
                if min(float(a)%90.,90.-float(a)%90.)<=1e-8]
        candidates=[]
        def add(layout):
            x0=min(q["x"] for q in layout);x1=max(q["x"]+q["w"] for q in layout)
            y0=min(q["y"] for q in layout);y1=max(q["y"]+q["h"] for q in layout)
            sw,sh=x1-x0,y1-y0
            rank=(round(sw if columns else sh,5),round(sw*sh,5),
                  float(layout[0]["angle"])%180.)
            candidates.append((rank,[dict(q,x=q["x"]-x0,y=q["y"]-y0) for q in layout],sw,sh))
        interlocked=_combined_contour_columns(app,group,sx,sy,ml,mr,mb,mt,gap,[],for_columns=True) if columns else None
        if interlocked:add(interlocked)
        for angle in angles:
            w,h=map(float,app._part_angle_size(part,angle))
            if not all(m.isfinite(d) and d>0 for d in (w,h)) or w>wmax or h>hmax:continue
            maxcols=m.floor((wmax+reserve+1e-8)/(w+reserve))
            maxrows=m.floor((hmax+reserve+1e-8)/(h+reserve))
            if maxcols<1 or maxrows<1 or maxcols*maxrows<len(group):continue
            width=min(len(group),maxcols);height=min(len(group),maxrows)
            nc=m.ceil(len(group)/height) if columns else width
            nr=height if columns else m.ceil(len(group)/width)
            layout=[]
            for i,j in enumerate(group):
                if columns:c,r=divmod(i,height)
                else:r,c=divmod(i,width)
                x=(nc-1-c if right else c)*(w+reserve)
                y=(nr-1-r if top else r)*(h+reserve)
                layout.append(dict(pi=pi,copy=int(j["copy"]),x=x,y=y,w=w,h=h,
                                   angle=angle,rot=abs(angle-90.)<1e-8))
            add(layout)
        if not candidates:return None
        choices.append(sorted(candidates,key=lambda x:x[0])[:3])

    # Keep the four lowest ranked combinations after each group; additive
    # spans and areas and a stable prefix order preserve the former top four
    # without enumerating 3**number_of_types possible band combinations.
    def key(rows):
        return (sum(r[2] if columns else r[3] for r in rows),
                sum(r[2]*r[3] for r in rows),tuple(r[0] for r in rows))
    combos=[()]
    for group_choices in choices:
        combos=sorted((prefix+(band,) for prefix in combos for band in group_choices),key=key)[:4]
    from shapely.geometry import box
    plate=box(ml,mb,sx-mr,sy-mt).buffer(1e-7)
    for combo in combos[:4]:
        cursor=0.
        placed=[]
        for _rank,layout,w,h in combo:
            x=(sx-mr-w if right else ml)+((-cursor if right else cursor) if columns else 0.)
            y=(sy-mt-h if top else mb)+((-cursor if top else cursor) if not columns else 0.)
            placed.extend(dict(q,x=q["x"]+x,y=q["y"]+y) for q in layout)
            cursor+=(w if columns else h)+reserve
        if cursor-reserve>(wmax if columns else hmax)+1e-8:continue
        if not app._validate_nest_placements(placed,jobs,sx,sy,ml,mr,mb,mt,gap,[],True)[0]:continue
        geoms=[app._placement_contour_geometry(p) for p in placed]
        if all(g is not None and not g.is_empty and g.is_valid and plate.covers(g) for g in geoms):
            if all(a.distance(b)+1e-8>=gap if gap>0 else a.intersection(b).area<=1e-8
                   for i,a in enumerate(geoms) for b in geoms[i+1:]):
                return placed
    return None



def _combined_wrap_contour_packing(original):
    def pack(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=None):
        # Use a compact same-orientation candidate only if every part fits and
        # both normal and strict geometric validation accept it.
        try:
            candidate=_combined_contour_columns(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles)
        except Exception:
            candidate=None
        if candidate is not None:
            app._last_nest_strategy="identical/contour-columns"
            app._last_nest_candidates=1
            return candidate,True
        direction=getattr(getattr(app,"nesting_fill_direction",None),"get",lambda:"")()
        auto=direction=="Automatisch"
        groups=[]
        try:
            for d in (("Spalten füllen","Zeilen füllen") if auto else (direction,)):
                group=_combined_grouped_bands(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles,direction=d)
                if group is not None:groups.append(group)
        except Exception:
            # Optional strategy: if the inputs cannot be checked here, use
            # the established engine; never reuse an unchecked candidate.
            pass
        if groups:
            rank=lambda p:_combined_remainder_rank(p,sx,sy,ml,mr,mb,mt)
            group=max(groups,key=rank) if auto else groups[0]
            if not auto:
                app._last_nest_strategy="mixed/gruppierte Bänder"
                app._last_nest_candidates=1
                return group,True
            base,complete=app._pack_maxrects(jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles,
                                            order_strategy="area",refine=False,pack_heuristic="area_fit")
            area=(sx-ml-mr)*(sy-mb-mt)
            if not complete or rank(group)[0]+.02*area>=rank(base)[0]:
                app._last_nest_strategy="mixed/gruppierte Bänder (Auto)"
                app._last_nest_candidates=1+len(groups)
                return group,True
        if (2<=len(jobs)<=100 and not bool(getattr(app,"_interactive_fast_nest",False))
                and app.nesting_quality.get()=="Power" and len({j["pi"] for j in jobs})>1):
            result=_combined_mixed_search(app,jobs,sx,sy,ml,mr,mb,mt,gap,list(obstacles or []))
            if result is not None:return result
        return original(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles)
    return pack

