import unittest
from decimal import Decimal as D
from slot_inline import spec, Slot
class Tests(unittest.TestCase):
 def test_maiks_drawing_250(self):
    # Drawing 1:2: the stated dimensions are already real-world mm.
    for a,b,y,width,cx,total,left,right in [
      ('33','113','30','13','73','93','26.5','119.5'),
      ('33','113','-30','13','73','93','26.5','119.5'),
      ('148','218','50','10','183','80','143','223'),
      ('148','218','-50','10','183','80','143','223'),
    ]:
      with self.subTest(a=a,y=y):
        s=spec('Punkt A/B',[a,y,b,'',width],chain=True)
        self.assertEqual(s,Slot(D(cx),D(y),D(total),D(width),False))
        self.assertEqual((s.x-s.length/2,s.x+s.length/2),(D(left),D(right)))
        self.assertEqual(s,spec('Punkt A/B',[left,y,right,'',width],chain=True,edge=True))
 def test_vertical_chain(self):
    self.assertEqual(spec('Punkt A/B',['50','33','-50','','10'],chain=True,vertical=True),
                     Slot(D('33'),D('0'),D('110'),D('10'),True))
 def test_equal_ways(self):
    expected=Slot(D('158.5'),D('15'),D('36'),D('13'),False)
    for mode,data,kw in [
       ('Mitte',['158,50','15','36','','13'],{}),
       ('Punkt A/B',['147','15','170','15','13'],{}),
       ('Punkt A/B',['170','15','147','15','13'],{}),
       ('Punkt A/B',['140,5','15','176,5','15','13'],{'edge':True}),
       ('Punkt A/B',['147','15','23','','13'],{'distance':True}),
       ('Punkt A/B',['170','15','23','','13'],{'distance':True,'reverse':True}),
       ('Punkt A/B',['140,5','15','36','','13'],{'distance':True,'edge':True}),
    ]:self.assertEqual(spec(mode,data,**kw),expected)
 def test_vertical(self):
    s=Slot(D('158.5'),D('15'),D('36'),D('13'),True)
    self.assertEqual(spec('Punkt A/B',['158.5','3.5','158.5','26.5','13']),s)
    self.assertEqual(spec('Punkt A/B',['158.5','33','36','','13'],edge=True,distance=True,reverse=True,vertical=True),s)
    self.assertEqual(spec('Mitte',['158.5','15','36','','13'],vertical=True),s)
 def test_odd_center_not_rounded(self):
    self.assertEqual(spec('Punkt A/B',['147','15','170,01','15','13']).x,D('158.505'))
 def test_reject_invalid(self):
    for arg in [['147','15','147','15','13'],['147','15','170','16','13'],
                ['147','15','170','15','-13'],['nan','15','170','15','13']]:
      with self.assertRaises(ValueError):spec('Punkt A/B',arg)
    with self.assertRaises(ValueError):spec('Punkt A/B',['147','15','150','15','13'],edge=True)
    with self.assertRaises(ValueError):spec('Mitte',['147','15','13','','13'])
if __name__=='__main__':unittest.main()
