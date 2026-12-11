class App:
    def _manual_position_valid(self,index,x,y):
        v=self.vals()
        if not v or index is None or not (0<=int(index)<len(self.placements)):
            return False
        sx,sy,ml,mr,mb,mt,gap,_lead=v
        pl=self.placements[int(index)]
        try:
            d=getattr(self,'_part_drag',None)
            use_cache=isinstance(d,dict) and int(d.get('index',-1))==int(index) and d.get('base_geom') is not None
            tree=None
            if use_cache:
                base=d['base_geom']
                usable=d.get('usable_geom')
                obstacles=d.get('obstacles')
                memo=d.get('_manual_view_index')
                if memo is None or memo[0] is not usable or memo[1] is not obstacles:
                    padded=usable.buffer(0.015) if usable is not None else None
                    geoms=tuple(g for g,_kind in (obstacles or ()))
                    if len(geoms)>=8:
                        try:
                            from shapely.strtree import STRtree
                            if all(g.is_valid for g in geoms):
                                tree=STRtree(geoms)
                        except Exception:
                            pass
                    memo=(usable,obstacles,padded,geoms,tree)
                    d['_manual_view_index']=memo
                _u,_o,padded,geoms,tree=memo
            else:
                part=self.parts[int(pl['pi'])]
                base=self._part_angle_geometry(part,self._placement_angle(pl))
                usable=Polygon([(ml,mb),(sx-mr,mb),(sx-mr,sy-mt),(ml,sy-mt)])
                padded=usable.buffer(0.015)
                geoms=tuple(g for g,_kind in self._manual_drag_obstacles(int(index)))
            cand=affinity.translate(base,xoff=float(x),yoff=float(y))
            if padded is None or not padded.covers(cand):
                return False
            min_gap=self._current_part_gap()
            nearby=geoms
            if tree is not None and math.isfinite(min_gap) and min_gap>=0 and cand.is_valid and not cand.is_empty:
                try:
                    from shapely.geometry import box
                    l,b,r,t=cand.bounds
                    pad=min_gap+1e-6
                    hits=tree.query(box(l-pad,b-pad,r+pad,t+pad))
                    nearby=tuple(g if hasattr(g,'intersection') else geoms[int(g)] for g in hits)
                except Exception:
                    nearby=geoms
            for og in nearby:
                try:
                    inter=cand.intersection(og)
                    if not inter.is_empty and (float(getattr(inter,'area',0.0))>0.005 or float(getattr(inter,'length',0.0))>0.10):
                        return False
                    if min_gap>0 and cand.distance(og)<min_gap-0.025:
                        return False
                except Exception:
                    return False
            return True
        except Exception:
            return False
