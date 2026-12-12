from slot_panel import measures, stage_controls
w=("36,00","13,00","158,50","15,00")
assert measures(0,["147","15","170","15","13"])==w
assert measures(1,["147","15","23","","13"])==w
assert measures(1,["170","15","23","","13"],True)==w
assert measures(2,["140,5","15","176,5","15","13"])==w
assert measures(3,["176,5","15","36","","13"],True)==w
for mode,values in ((0,["147","15","170","16","13"]),(0,["147","15","147","15","13"]),
                   (2,["147","15","150","15","13"]),(1,["147","15","23,001","","13"])):
    try:measures(mode,values)
    except ValueError:pass
    else:raise AssertionError(values)
class Port:
    def __init__(self,fail=False):
        self.data=dict(zip(range(101,105),["60,00","13,00","160,00","15,00"]))
        self.fail=fail
    def check(self,ids):assert ids==tuple(self.data)
    def get(self,k):return self.data[k]
    def set(self,k,v):
        self.data[k]=v
        if self.fail and k==103 and v=="158,50":raise ValueError("simulated editor failure")
p=Port();stage_controls(p,w);assert tuple(p.data.values())==w
p=Port(True);original=p.data.copy()
try:stage_controls(p,w)
except ValueError:pass
else:raise AssertionError("rollback wasn't required")
assert original==p.data
print("PASS: A/B centres or outer ends, distances, guarded staging and rollback")
