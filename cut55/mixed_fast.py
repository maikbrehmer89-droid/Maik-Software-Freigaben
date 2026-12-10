def _combined_mixed_search(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles):
    """Use a verified complete layout before spending time on optional search."""
    from time import monotonic
    args=(jobs,sx,sy,ml,mr,mb,mt,gap)
    def score(p):
        return app._nest_candidate_score(p,jobs,sx,sy,ml,mr,mb,mt)
    def valid(p):
        return app._validate_nest_placements(p,*args,obstacles=obstacles,require_complete=True)[0]

    begin=monotonic()
    best=None
    tried=0
    full=False
    # For larger jobs give the useful compact baseline a head start, but
    # run at most two cheap attempts before handing tight jobs to the old path.
    strategies=(("long_side","compact"),("area","area_fit")) if len(jobs)>400 else (
        ("area","area_fit"),("long_side","short_side"),("width","group_compact"),
        ("area","compact"),("height","compact"))
    for order,heur in strategies:
        if best is not None and monotonic()-begin>=.55:
            break
        app._nest_ui_pulse()
        placed,complete=app._pack_maxrects(*args,obstacles=obstacles,
                                          order_strategy=order,refine=False,pack_heuristic=heur)
        tried+=1
        if not complete or not valid(placed):
            continue
        rec=(score(placed),placed,order,heur)
        if best is None or rec[0]<best[0]:
            best=rec
    # Geometrically tight or obstacle-heavy jobs still use the legacy search.
    if best is None:
        return None

    best_score,placed,order,heur=best
    # One optional contour pass, not repetitive re-insertion and re-polish of
    # a job already at full count. This limit never skips either validation.
    previous=getattr(app,"_nest_optimization_deadline",None)
    stop=begin+.42
    if monotonic()>=stop:
        app._last_nest_strategy=order+"/"+heur
        app._last_nest_candidates=tried
        return placed,True
    if previous is not None:stop=min(stop,previous)
    app._nest_optimization_deadline=stop
    try:
        # Only private copies can be altered by the optional optimizer.
        refined=app._contour_refine_placements([dict(p) for p in placed],sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles)
        if valid(refined) and score(refined)<best_score:
            placed=refined
            full=True
    except TimeoutError:
        pass
    finally:
        app._nest_optimization_deadline=previous
    app._last_nest_strategy=order+"/"+heur+(" + Kontur" if full else "")
    app._last_nest_candidates=tried
    return placed,True


def _combined_wrap_contour_packing(original):
    def verified_rectangular_grid(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles):
        import math
        from shapely.geometry import box
        n=len(jobs)
        if obstacles or n<25 or n>10000 or not math.isfinite(gap) or gap<0:
            return None
        policy=app.rotation_policy.get()
        if policy not in ("0° + 90°","Nur 0°"):return None
        keys={int(j["pi"]) for j in jobs}
        if len(keys)!=1:return None
        pi=next(iter(keys))
        part=app.parts[pi]
        if getattr(part,"source_type","DXF")!="DXF":return None
        if any(not math.isfinite(d) for d in (sx,sy,ml,mr,mb,mt)):return None
        width,height=sx-ml-mr,sy-mb-mt
        if min(width,height)<=0:return None
        geom=app._part_angle_geometry(part,0.)
        if geom is None or geom.is_empty or not geom.is_valid:return None
        l,b,r,t=geom.bounds
        w,h=r-l,t-b
        if min(w,h)<=0 or not geom.equals(box(l,b,r,t)):
            return None
        # Conservative upper bound: disjoint half-gap buffers of rectangles
        # occupy at least wh+gap*(w+h) each and are inside the enlarged plate.
        # Only take this shortcut when the minimum possible sheet count is met.
        denom=(w*h+gap*(w+h))*(1.-1e-10)
        if denom<=0:return None
        upper=int(((width+gap)*(height+gap)+1e-7)/denom)
        if upper<1:return None
        choices=[]
        for angle in app._part_angle_options(part):
            if angle not in (0.,90.):continue
            dw,dh=app._part_angle_size(part,angle)
            if min(dw,dh)<=0:continue
            cols=int((width+gap+1e-8)//(dw+gap))
            rows=int((height+gap+1e-8)//(dh+gap))
            cap=cols*rows
            if cap<1:continue
            count=min(n,cap)
            if (n+cap-1)//cap!=(n+upper-1)//upper:continue
            columns=app.nesting_fill_direction.get()=="Spalten füllen"
            if columns:
                cols=(count+rows-1)//rows
                rows=min(rows,count)
            else:
                cols=min(cols,count)
                rows=(count+cols-1)//cols
            spanw=cols*(dw+gap)-gap
            spanh=rows*(dh+gap)-gap
            offcut=max((width-spanw)*height,(height-spanh)*width)
            choices.append((-count,-offcut,angle,cols,rows,dw,dh))
        if not choices:return None
        _,_,angle,cols,rows,dw,dh=min(choices)
        count=min(n,cols*rows)
        corner=getattr(getattr(app,"nesting_fill_corner",None),"get",app.start_corner.get)()
        right="rechts" in corner; top="oben" in corner
        columns=app.nesting_fill_direction.get()=="Spalten füllen"
        plan=[]
        for i,j in enumerate(jobs[:count]):
            if columns:col,row=divmod(i,rows)
            else:row,col=divmod(i,cols)
            x=(sx-mr-dw-col*(dw+gap)) if right else ml+col*(dw+gap)
            y=(sy-mt-dh-row*(dh+gap)) if top else mb+row*(dh+gap)
            plan.append(dict(pi=pi,copy=int(j["copy"]),x=x,y=y,w=dw,h=dh,angle=angle,rot=angle==90.))
        if not app._validate_nest_placements(plan,jobs,sx,sy,ml,mr,mb,mt,gap,[],count==n)[0]:
            return None
        app._last_nest_strategy="identical/geprüftes Rechteckraster"
        app._last_nest_candidates=1
        return plan,count==n

    def pack(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=None):
        grid=verified_rectangular_grid(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles)
        if grid is not None:return grid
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
        extended=(401<=len(jobs)<=1000 and not obstacles and
                  getattr(getattr(app,"rotation_policy",None),"get",lambda:"")()=="0° + 90°")
        if ((2<=len(jobs)<=400 or extended) and not bool(getattr(app,"_interactive_fast_nest",False))
                and app.nesting_quality.get()=="Power" and len({j["pi"] for j in jobs})>1):
            result=_combined_mixed_search(app,jobs,sx,sy,ml,mr,mb,mt,gap,list(obstacles or []))
            if result is not None:return result
        return original(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles)
    return pack


