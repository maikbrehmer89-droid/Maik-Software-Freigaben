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
    # Preserve every angle per attempt; release a fully validated first
    # plan rather than launch another expensive heuristic after the budget.
    free=(app.rotation_policy.get()=="Automatisch frei (1°)")
    if free and len(jobs)>400:
        strategies=(("area","area_fit"),("long_side","compact"))
    budget=.32 if free else .55
    for order,heur in strategies:
        if best is not None and monotonic()-begin>=budget:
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
    stop=begin+(.32 if free else .42)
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
    # The released search already keeps its best validated MaxRects candidate
    # if optional contour refinement runs out of time. Keep that search, but
    # cap the refinement stage on exact rectangles with orthogonal rotation.
    import types
    code=original.__code__
    constants=code.co_consts
    if sum(type(v) is float and v==12.0 for v in constants)!=1 or "_nest_optimization_deadline" not in code.co_names:
        raise RuntimeError("Unexpected nesting-engine revision")
    def with_budget(seconds):
        short=code.replace(co_consts=tuple(seconds if type(v) is float and v==12.0 else v for v in constants))
        bounded=types.FunctionType(short,original.__globals__,original.__name__,original.__defaults__,original.__closure__)
        bounded.__kwdefaults__=original.__kwdefaults__
        return bounded
    bounded=with_budget(.12)
    preliminary=with_budget(0.0)

    class SameShapeSearch:
        """Reuse only truly identical deterministic preliminary searches."""
        def __init__(self, app):
            object.__setattr__(self,"app",app)
            object.__setattr__(self,"memo",{})
        def __getattr__(self,name):
            return getattr(self.app,name)
        def __setattr__(self,name,value):
            setattr(self.app,name,value)
        def _pack_maxrects(self,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=None,
                           order_strategy="area",refine=True,pack_heuristic="area_fit"):
            args=(jobs,sx,sy,ml,mr,mb,mt,gap)
            kwargs=dict(obstacles=obstacles,order_strategy=order_strategy,refine=refine,pack_heuristic=pack_heuristic)
            if refine or obstacles:
                return self.app._pack_maxrects(*args,**kwargs)
            order=tuple((j["pi"],j["copy"]) for j in sorted(jobs,key=lambda j:self.app._nest_order_key(j,order_strategy)))
            key=(sx,sy,ml,mr,mb,mt,gap,pack_heuristic,order)
            if key not in self.memo:
                plan,complete=self.app._pack_maxrects(*args,**kwargs)
                self.memo[key]=tuple(dict(p) for p in plan),complete
            plan,complete=self.memo[key]
            return [dict(p) for p in plan],complete

    def rectangle_eligible(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles):
        import math
        from shapely.geometry import box
        if not 25<=len(jobs)<=10000 or obstacles or getattr(app,"active_rest_id",None):
            return False
        if app.rotation_policy.get() not in ("0° + 90°","Nur 0°"):
            return False
        if not all(math.isfinite(v) for v in (sx,sy,ml,mr,mb,mt,gap)) or min(ml,mr,mb,mt,gap)<0:
            return False
        if sx<=ml+mr or sy<=mb+mt:
            return False
        keys={int(j["pi"]) for j in jobs}
        if len(keys)!=1:return False
        part=app.parts[next(iter(keys))]
        if getattr(part,"source_type","DXF")!="DXF":return False
        geom=app._part_angle_geometry(part,0.)
        return geom is not None and not geom.is_empty and geom.is_valid and geom.equals(box(*geom.bounds))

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
        if direction=="Automatisch" and rectangle_eligible(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles):
            result,complete=bounded(SameShapeSearch(app),jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles)
            if result and app._validate_nest_placements(result,jobs,sx,sy,ml,mr,mb,mt,gap,[],complete)[0]:
                return result,complete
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
        if (app.nesting_quality.get()=="Schnell" and app.rotation_policy.get() in ("0° + 90°","Nur 0°")
                and 1<=len(jobs)<=10000 and not app.allow_holes.get() and not app.inner_nesting.get()):
            # Explicit fill already had its normal opportunity above.
            # Do not go into a contour-refinement pass in Schnell if the
            # same preliminary MaxRects arrangement already places every job.
            args=(jobs,sx,sy,ml,mr,mb,mt,gap)
            p,complete=app._pack_maxrects(*args,obstacles=obstacles,
                order_strategy="area",refine=False,pack_heuristic="area_fit")
            if p and complete and app._validate_nest_placements(p,*args,obstacles,True)[0]:
                app._last_nest_strategy="Schnell / geprüfte Belegung"
                app._last_nest_candidates=1
                return p,True
        policy=getattr(getattr(app,"rotation_policy",None),"get",lambda:"")()
        extended=(401<=len(jobs)<=1000 and not obstacles and (policy=="0° + 90°" or
                  (policy=="Automatisch frei (1°)" and not getattr(app,"active_rest_id",None))))
        if ((2<=len(jobs)<=400 or extended) and not bool(getattr(app,"_interactive_fast_nest",False))
                and app.nesting_quality.get()=="Power" and len({j["pi"] for j in jobs})>1):
            result=_combined_mixed_search(app,jobs,sx,sy,ml,mr,mb,mt,gap,list(obstacles or []))
            if result is not None:return result
            # A large orthogonal job that needs more than one blank sheet
            # still retains the best validated MaxRects/contour candidate.
            # Optional contour search must not consume 12 s on each sheet.
            # Do not constrain obstacle, free-angle or hole-nesting searches.
            if (2<=len(jobs)<=1000 and (len(jobs)>=100 or gap>=40) and not obstacles and not getattr(app,"active_rest_id",None)
                    and app.rotation_policy.get()=="0° + 90°"
                    and direction=="Automatisch" and not app.allow_holes.get()
                    and not app.inner_nesting.get()):
                # Extremely large separation can generate dozens of sheets.
                # Retain all quick candidate strategies on each of them, but
                # avoid a contour polish whose cost would multiply per sheet.
                overclearance=gap>=4.*max(max(float(j["w"]),float(j["h"])) for j in jobs)
                solve=preliminary if overclearance else bounded
                p,complete=solve(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles)
                if p and app._validate_nest_placements(p,jobs,sx,sy,ml,mr,mb,mt,gap,[],complete)[0]:
                    return p,complete
        return original(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles)
    return pack


