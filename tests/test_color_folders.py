import unittest, io, base64
from PIL import Image
from main import tone
from core import inventory,materialize
from test_scenes import arrange
from test_tablet import sample,icon

class ColorFolders(unittest.TestCase):
    def test_swatch(self):
        for color,label in zip(['red','#ff8200','yellow','lime','cyan','blue','purple','hotpink','black','gray','white'],'大红 橙色 明黄 正绿 青色 正蓝 深紫 浅粉 墨黑 中灰 纯白'.split()):
            buf=io.BytesIO()
            Image.new('RGB',(64,64),color).save(buf,'PNG')
            value=tone('data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode())
            pages=self.color([value,value])
            self.assertEqual(pages[2][0]['name'],label)
    def color(self,tones,pad=False,**args):
        state=sample() if pad else []
        state[:]=[[icon(101)],[icon(102)],[icon(i) for i in range(len(tones))]]
        opts=dict(keep=True,packing='colors',priority='color',target=1,autoCompact=True,tones={f'2-{i}':v for i,v in enumerate(tones)})
        r=arrange(state,**(opts|args))
        self.assertEqual(r['packing'],(opts|args)['packing'])
        self.assertEqual(inventory(materialize(state,r)),inventory(state))
        return r['pages']
    def test_sizes(self):
        for pad in (True,False):
            for n in range(2,25):
                row=self.color([40]*n,pad)[2]
                self.assertTrue(all(2<=len(x['members'])<=9 for x in row))
                self.assertEqual(len(row),(n+8)//9)
                self.assertEqual([k for x in row for k in x['members']],[f'2-{i}' for i in range(n)])
    def test_order(self):
        row=self.color([3000,400,40,3000,41]+[700]*10,language='en')[2]
        self.assertEqual([x if isinstance(x,str) else x['name'] for x in row],['Red','2-1','Blue','Blue','2-0','2-3'])
        self.assertEqual([len(x['members']) for x in row if isinstance(x,dict)],[2,8,2])
    def test_home(self):
        pages=self.color([40]*12,keep=False,pins=['2-3'])
        self.assertIn('2-3',pages[1])
        self.assertEqual([x['name'] for x in pages[1] if isinstance(x,dict)],['大红','大红'])

    def test_all_start_colors(self):
        names=[c+'色' for c in '红橙黄绿青蓝紫粉黑灰白']
        values=[40,120,200,350,500,700,810,940,1050,1500,1980]
        for i,name in enumerate(names):
            expected=names[i:]+names[:i]
            for pad in (True,False):
                row=self.color(values*2,pad,firstColor=name)[2]
                self.assertEqual([x['name'] for x in row],[dict(zip(names,'大红 橙色 明黄 正绿 青色 正蓝 紫色 玫粉 墨黑 中灰 纯白'.split()))[n] for n in expected])
                row=self.color(values,pad,firstColor=name,packing='none',fav=['2-0'])[2]
                self.assertEqual([names[int(k[2:])] for k in row],expected)
        row=self.color([40,40,810,810,500,500,3000],firstColor='蓝色')[2]
        self.assertEqual([x if isinstance(x,str) else x['name'] for x in row],['紫色','大红','青色','2-6'])

    def test_png_gradient(self):
        values=[]
        for color in ['#800000','#000080','#ffaaaa','#99ccff','#ff0000','#0055ff']:
            buf=io.BytesIO()
            Image.new('RGB',(60,60),color).save(buf,'PNG')
            values.append(tone('data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()))
        for pad in (True,False):
            row=self.color(values*2,pad,firstColor='蓝色')[2]
            self.assertEqual([x['name'] for x in row],['深蓝','正蓝','浅蓝','粉红','大红','深红'])
            flat=self.color(values*2,pad,firstColor='蓝色',packing='none')[2]
            self.assertEqual(flat,[k for item in row for k in item['members']])

    def test_localized_shades(self):
        from scenes import SHADES
        from i18n import CATALOG
        for shades in SHADES.values():
            for shade in shades:
                self.assertEqual(len(CATALOG[shade]),8)


    def test_locked_home_and_unknowns(self):
        for pad in (False,True):
            for packing in ('none','colors'):
                pages=self.color([3000,40,40,3000,700],pad,keep=False,packing=packing,
                                 locks=[dict(index=1,row=['1-0'])],firstColor='黄色')
                self.assertEqual(pages[1],['1-0'])
                self.assertEqual(pages[2][-2:],['2-0','2-3'])
                self.assertEqual(pages[2][0],'2-4')


    def test_all_shades_without_numbers(self):
        from scenes import SHADES
        from i18n import LANGS,tr
        samples=[[h,l] for h in (40,120,200,350,500,700,810,940) for l in (750,500,270)]
        samples.extend([1000,1100,1200,1300,1500,1700,1850,1940,2000])
        labels=[shade for shades in SHADES.values() for shade in shades]
        self.assertEqual(len(set(labels)),33)
        for value,label in zip(samples,labels,strict=True):
            for lang in LANGS:
                row=self.color([value]*19,language=lang)[2]
                self.assertEqual([len(x['members']) for x in row],[9,8,2])
                self.assertEqual([x['name'] for x in row],[tr(lang,label)]*3)
                self.assertFalse(any(c.isdigit() for c in row[0]['name']))

    def test_mixed_legacy_and_new(self):
        values=[700,[700,750],40,[700,500],[40,500],[700,270],3000,None,[700,750]]
        for pad in (False,True):
            for first in '红橙黄绿青蓝紫粉黑灰白':
                both=dict(firstColor=first+'色')
                flat=self.color(values,pad,packing='none',**both)[2]
                grouped=self.color(values,pad,**both)[2]
                self.assertEqual(flat,[k for item in grouped for k in ([item] if isinstance(item,str) else item['members'])])
                self.assertEqual(flat[-2:],['2-6','2-7'])

    def test_cover_transitions_and_rotation(self):
        values=[[h,l] for h in (700,810) for l in (800,450,200)]*2
        for pad in (False,True):
            blue=self.color(values,pad,firstColor='蓝色')[2]
            self.assertEqual([x['name'] for x in blue],['浅蓝','正蓝','深蓝','深紫','紫色','浅紫'])
            purple=self.color(values,pad,firstColor='紫色')[2]
            self.assertEqual(purple,blue[3:]+blue[:3])
            flat=self.color(values,pad,firstColor='紫色',packing='none')[2]
            self.assertEqual(flat,[k for item in purple for k in item['members']])

    def test_split_covers(self):
        values=[[700,800],[700,800],[700,240],[700,240]]+[[810,370+15*i] for i in range(18)]
        row=self.color(values)[2]
        self.assertEqual([len(item['members']) for item in row],[2,2,9,9])
        self.assertEqual(row[2]['members'],[f'2-{i}' for i in range(4,13)])
        self.assertEqual(row[3]['members'],[f'2-{i}' for i in range(13,22)])



    def test_rotation_across_pages(self):
        from itertools import product
        from core import layout
        families='红橙黄绿青蓝紫粉黑灰白'
        values=[[h,l] for h in (40,120,200,350,500,700,810,940) for l in (790,510,240)]
        values+=[1000,1100,1200,1300,1500,1700,1850,1940,2000]
        values+= [[h,l] for h in (40,120,200,350,500,700,810,940) for l in (740,490,190)]
        values+= [1020,1140,1230,1310,1510,1710,1860,1950,1990,3000,3000]
        def jump(levels):
            return sum((x-y)**2 for x,y in zip(levels,levels[1:]+levels[:1]))
        neutral=[10,120,215,305,505,705,855,945,995]
        optimum=min(jump([x for sign in signs for x in [765,500,215][::sign]]+neutral)
                    for signs in product((1,-1),repeat=8))
        for pad,land in ((False,False),(True,False),(True,True)):
            state=sample() if pad else []
            state[:]=[[icon(100)],[icon(101)]]+[[icon(i) for i in range(j,min(j+20,len(values)))] for j in range(0,len(values),20)]
            keys=[k for row in layout(state)[2:] for k in row]
            tones=dict(zip(keys,values,strict=True))
            for i,c in enumerate(families):
                def result(packing):
                    r=arrange(state,keep=True,priority='color',packing=packing,firstColor=c+'色',tones=tones,landscape=land)
                    self.assertEqual(inventory(materialize(state,r)),inventory(state))
                    self.assertGreater(len(r['pages']),3)
                    return [x for row in r['pages'][2:] for x in row]
                grouped=result('colors')
                self.assertEqual(grouped[-2:],keys[-2:])
                covers=grouped[:-2]
                self.assertEqual(len(covers),33)
                if i==0:
                    base=covers
                    def level(v):return v[1] if isinstance(v,list) else v-1000
                    means=[sum(level(tones[k]) for k in x['members'])/len(x['members']) for x in covers]
                    self.assertEqual(jump(means),optimum)
                self.assertEqual(covers,base[i*3:]+base[:i*3])
                self.assertEqual(result('none'),[k for x in covers for k in x['members']]+keys[-2:])

    def test_color_favorites(self):
        for pad in (False,True):
            tones=[40]*13+[700]*4
            fav=['2-0','2-3','2-11','2-15']
            row=self.color(tones,pad,fav=fav)[2]
            self.assertEqual([x['name'] if isinstance(x,dict) else x for x in row],
                             ['大红','2-0','2-3','大红','2-11','正蓝','2-15'])
            self.assertEqual(row[3]['members'],['2-9','2-10','2-12'])
            self.assertEqual(self.color(tones,pad,packing='none',fav=fav),self.color(tones,pad,packing='none'))
            self.assertEqual(self.color([40,40,700,700],pad,fav=['2-0','2-2','2-3'])[2],['2-1','2-0','2-2','2-3'])


    def test_favorites_across_color_cycle(self):
        values=[40]*13+[700]*4+[810]*2+[3000]
        fav=['2-0','2-4','2-10','2-16','2-18','2-19']
        for pad in (False,True):
            for first in '红橙黄绿青蓝紫粉黑灰白':
                opts=dict(firstColor=first+'色')
                base=self.color(values,pad,**opts)[2]
                expected=[]
                for cover in base:
                    if isinstance(cover,str):
                        expected.append(cover)
                        continue
                    members=cover['members']
                    inside=[k for k in members if k not in fav]
                    if len(inside)>1:
                        expected.append(dict(cover,members=inside))
                    else:
                        expected.extend(inside)
                    expected.extend(k for k in members if k in fav)
                self.assertEqual(self.color(values,pad,fav=fav,**opts)[2],expected)
                self.assertEqual(self.color(values,pad,packing='none',fav=fav,**opts),
                                 self.color(values,pad,packing='none',**opts))
