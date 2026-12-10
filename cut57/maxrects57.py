import math

class App:
    def _pack_maxrects(self,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=None,order_strategy="area",refine=True,pack_heuristic="area_fit"):
        """2D-Freiflaechen-Packing fuer Voll- und Restplatten.

        v9.10.52: Power-Nesting kann jetzt echte Kombinationen aus Teilreihenfolge
        und MaxRects-Heuristik testen. Danach wird weiterhin nur eine kleine Zahl
        der besten Kandidaten konturbasiert nachverdichtet, damit die Rechenzeit
        trotz besserer Materialausnutzung niedrig bleibt.
        """
        minx=ml; miny=mb; maxx=sx-mr; maxy=sy-mt
        if minx>=maxx or miny>=maxy:
            return [],False

        free=[{"x":minx,"y":miny,"w":maxx-minx,"h":maxy-miny}]

        # Bereits geschnittene Bereiche einer Restplatte zuerst aus dem Freiraum entfernen.
        for ob in obstacles or []:
            try:
                ox=float(ob["x"]); oy=float(ob["y"])
                ow=float(ob["w"]); oh=float(ob["h"])
            except Exception:
                continue
            if ow<=0 or oh<=0:
                continue
            x=max(minx,ox-gap); y=max(miny,oy-gap)
            r=min(maxx,ox+ow+gap); t=min(maxy,oy+oh+gap)
            if r>x and t>y:
                free=self._split_free_rects(free,{"x":x,"y":y,"w":r-x,"h":t-y})

        ordered=sorted(jobs,key=lambda j:self._nest_order_key(j,order_strategy))
        placed=[]
        occupied_bounds=None
        boxes={}
        use_grid=len(jobs)>=100 and all(math.isfinite(v) for v in (minx,miny,maxx,maxy,gap)) and gap>=0
        cell=max(1.,gap,(maxx-minx)/48.,(maxy-miny)/48.) if use_grid else 1.
        def cells(x,y,r,t):
            x0,x1=math.floor((x-minx)/cell),math.floor((r-minx)/cell)
            y0,y1=math.floor((y-miny)/cell),math.floor((t-miny)/cell)
            for bx in range(x0,x1+1):
                for by in range(y0,y1+1):
                    yield bx,by
        def possible_neighbors(x,y,w,h):
            if not use_grid:
                yield from placed
                return
            # This padded rectangle contains every possible conflict. The
            # original exact overlap predicate still decides each candidate.
            margin=gap+1e-8
            for key in cells(x-margin,y-margin,x+w+margin,y+h+margin):
                yield from boxes.get(key,())
        unplaced=[]
        corner=self.start_corner.get()
        start_left="links" in corner
        start_bottom="unten" in corner
        # Winkel- und Größenlisten sind fuer Kopien desselben Teils identisch.
        # Cache entlastet insbesondere Mengenänderungen mit vielen gleichen Teilen.
        option_cache={}
        first_angle={}
        penalties={}
        prepared={ }
        hname=str(pack_heuristic or "area_fit")
        bcompact=hname in ("compact","group_compact","edge_compact")
        bshort=hname=="short_side"
        blong=hname=="long_side"
        barea=not (bcompact or bshort or blong)

        for _job_i,j in enumerate(ordered):
            if _job_i % 25 == 0:
                self._nest_ui_pulse()
            pi=int(j["pi"])
            part=self.parts[j["pi"]]
            options=option_cache.get(pi)
            if options is None:
                options=[]
                for angle in self._part_angle_options(part):
                    rw,rh=self._part_angle_size(part,angle)
                    options.append((angle,rw,rh))
                option_cache[pi]=options

            # Candidate scores depend on the first orientation of this type,
            # not all earlier copies. Both the first angle and the resulting
            # angle penalties are invariant after the first placement.
            pref=first_angle.get(pi)
            key=(pi,pref)
            angle_penalties=penalties.get(key)
            if angle_penalties is None:
                orth_areas=[float(rw)*float(rh) for a,rw,rh in options
                            if min((self._norm_nest_angle(a)%90.0),90.0-(self._norm_nest_angle(a)%90.0))<=1e-6]
                orth_bbox_area=min(orth_areas) if orth_areas else None
                angle_penalties={}
                for angle,w,h in options:
                    part_area=max(1.0,float(w)*float(h))
                    a_norm=self._norm_nest_angle(angle)%180.0
                    non_orth=min(a_norm%90.0,90.0-(a_norm%90.0))
                    penalty=0.0
                    if pref is not None:
                        delta=abs(a_norm-pref); delta=min(delta,180.0-delta)
                        if delta>1e-6:
                            penalty+=part_area*0.020
                    if non_orth>1e-6:
                        if orth_bbox_area is not None:
                            penalty+=max(0.0,float(w)*float(h)-float(orth_bbox_area))*1.25
                        penalty+=part_area*0.008
                    angle_penalties[angle]=penalty
                penalties[key]=angle_penalties
            choices=prepared.get(key)
            if choices is None:
                choices=[(angle,w,h,float(w)*float(h),angle_penalties[angle]) for angle,w,h in options]
                prepared[key]=choices
            best=None
            wide=len(options)>8
            for fi,f in enumerate(free):
                fx,fy,fw,fh=f["x"],f["y"],f["w"],f["h"]
                wf,hf=fw+1e-9,fh+1e-9
                fa=float(fw)*float(fh)
                for angle,w,h,wa,bias in choices:
                    if w>wf or h>hf:
                        continue
                    # Exact primary key from the existing scorer. Test area
                    # before computing coordinates, and keep every tied key.
                    if wide and barea and best is not None:
                        left=fa-wa
                        first=(left if left>0. else 0.)+bias
                        if first>best[0][0]:
                            continue
                    x=fx if start_left else fx+fw-w
                    y=fy if start_bottom else fy+fh-h
                    if wide and not barea and best is not None:
                        if bcompact:
                            if occupied_bounds is None:
                                first=wa+bias
                            else:
                                lx,by,rx,ty=occupied_bounds
                                first=max(0.,max(rx,float(x)+float(w))-min(lx,float(x)))*max(0.,max(ty,float(y)+float(h))-min(by,float(y)))+bias
                        elif bshort:
                            first=min(max(0.,float(fw)-float(w)),max(0.,float(fh)-float(h)))
                        else:
                            first=max(max(0.,float(fw)-float(w)),max(0.,float(fh)-float(h)))
                        if first>best[0][0]:
                            continue

                    cand={"x":x,"y":y,"w":w,"h":h}
                    if any(self._rects_overlap_gap(cand,q,gap) for q in possible_neighbors(x,y,w,h)):
                        continue
                    score=self._maxrect_candidate_score(
                        pack_heuristic,f,w,h,x,y,placed,minx,miny,maxx,maxy,fi,
                        angle_bias=bias,occupied_bounds=occupied_bounds
                    )
                    if best is None or score<best[0]:
                        best=(score,angle,x,y,w,h)

            if best is None:
                unplaced.append(j)
                continue

            _,angle,x,y,w,h=best
            q={"pi":j["pi"],"copy":j["copy"],"x":x,"y":y,"angle":angle,
               "rot":abs(self._norm_nest_angle(angle)-90.0)<1e-6,"w":w,"h":h}
            placed.append(q)
            if pi not in first_angle:
                first_angle[pi]=self._norm_nest_angle(self._placement_angle(q))%180.0
            if use_grid:
                for key in cells(x,y,x+w,y+h):boxes.setdefault(key,[]).append(q)
            if occupied_bounds is None:
                occupied_bounds=(float(x),float(y),float(x)+float(w),float(y)+float(h))
            else:
                lx,by,rx,ty=occupied_bounds
                occupied_bounds=(min(lx,float(x)),min(by,float(y)),
                                 max(rx,float(x)+float(w)),max(ty,float(y)+float(h)))

            # Reserve from the placed part towards the unoccupied interior.
            # The positive-axis-only reservation starved top/right corners
            # even on empty sheets with enough room for every part.
            gx=gap if (x+w < maxx-1e-9 if start_left else x > minx+1e-9) else 0.
            gy=gap if (y+h < maxy-1e-9 if start_bottom else y > miny+1e-9) else 0.
            used={"x":x if start_left else x-gx,"y":y if start_bottom else y-gy,
                  "w":w+gx,"h":h+gy}
            free=self._split_free_rects(free,used)

        if refine:
            # Aufbewahren: MaxRects ist die konservative Ausgangsanordnung.
            # Ein Konturpass darf weder Teile verlieren noch Überlappungen erzeugen.
            safe_placed=[dict(q) for q in placed]
            safe_unplaced=list(unplaced)
            try:
                self._check_nest_optimization_budget()
                placed=self._contour_refine_placements(placed,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles)
                # Der aufwendige 2D-Lücken-Neuaufbau lohnt vor allem, wenn noch
                # Teile fehlen. Bei vollständiger Belegung sparen wir ihn bewusst
                # ein – die Konturverdichtung ist bereits erfolgt und die GUI bleibt schnell.
                # v9.10.64: Bei kleinen/mittleren Auftraegen auch nach kompletter
                # Belegung noch einmal echte 2D-Luecken suchen. Sonst konnten
                # einzelne Teile nach MaxRects weit rechts/oben "gestrandet" bleiben.
                if unplaced or len(placed)<=70:
                    self._check_nest_optimization_budget()
                    placed=self._contour_reinsert_small_parts(placed,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles)
                self._check_nest_optimization_budget()
                placed,unplaced=self._contour_insert_unplaced_jobs(
                    placed,unplaced,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles
                )
                self._check_nest_optimization_budget()
                placed,unplaced=self._hole_nest_unplaced_jobs(
                    placed,unplaced,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles
                )
            except Exception as exc:
                self._last_nest_refine_warning=f"Kontur-Nachverdichtung: {exc}"
                placed=safe_placed
                unplaced=safe_unplaced
            else:
                valid,errs=self._validate_nest_placements(
                    placed,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles
                )
                # Refinement darf keine bereits erfolgreich gelegten Kopien
                # verlieren, selbst wenn der verbleibende Rest valide aussieht.
                old_ids={(int(q["pi"]),int(q["copy"])) for q in safe_placed}
                new_ids={(int(q["pi"]),int(q["copy"])) for q in placed}
                lost=old_ids-new_ids
                if not valid or lost:
                    details=("; ".join(errs[:3]) if errs else
                             f"{len(lost)} zuvor platzierte Teile verloren")
                    self._last_nest_refine_warning="Kontur-Nachverdichtung verworfen: "+details
                    placed=safe_placed
                    unplaced=safe_unplaced
        # Nach jeder Optimierung gilt die *tatsächlich* platzierte Stückzahl.
        expected={(int(j["pi"]),int(j["copy"])) for j in jobs}
        actual={(int(q["pi"]),int(q["copy"])) for q in placed}
        unplaced=[j for j in jobs if (int(j["pi"]),int(j["copy"])) not in actual]
        return placed,(len(unplaced)==0 and len(placed)==len(jobs))


