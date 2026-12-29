from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
import main
from core import inventory,materialize
with TemporaryDirectory() as tmp,sync_playwright() as pw:
 main.device.HOME=Path(tmp)/'Backups'
 a=main.API()
 s=main.demo()[:3]
 s[2]=[dict(listType='folder',displayName='同名',iconLists=[s[2][n:n+7]]) for n in (0,7)]+[dict(listType='folder',displayName='少量',iconLists=[s[2][14:17]])]+s[2][17:]
 a._channel='USB';a._key='test';a._ios='18';a._state=s
 b=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome')
 p=b.new_page(viewport={'width':1440,'height':860})
 p.set_default_timeout(4000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.expose_function('validate_edit',a.validate_edit)
 p.expose_function('arrange',a.arrange)
 p.expose_function('savePrefs',a.save_settings)
 p.set_content(main.html())
 ev=p.evaluate
 ev("d=>{window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),arrange,validate_edit,save_settings:window.savePrefs}};return show(d)}",a._view())
 p.click('#many')
 p.click('[data-folder="2,2"]')
 assert p.is_disabled('#folderRule [data-layout=row]')
 for lang in main.LANGS:
  ev("l=>{locale=l;translateTemplate();render()}",lang)
  assert p.locator('#folderRule [data-layout]').all_text_contents()==[main.tr(lang,x) for x in ('跟随全局','普通文件夹','左夹右一','左夹右二','左夹右三')]
  assert p.get_attribute('#folderRule [data-layout=row]','title')==main.tr(lang,'还差 {0} 个应用，夹内至少保留两个。',2)
  assert ev("Array.from(document.querySelectorAll('#folderRule button')).every(b=>b.scrollWidth<=b.clientWidth+1)")
 ev("locale='zh';translateTemplate();render()")
 p.keyboard.press('Escape')
 ev("fav.add('2-0:6')")
 ev("draft.folderRules=[{name:'同名',layout:'plain',keys:membersOf(plan[2][1])}]")
 def set_rule(layout):
  p.click(f'#folderRule [data-layout={layout}]')
  p.wait_for_function("v=>!pending && !!scenePlan && document.querySelector('#folderRule [aria-pressed=true]')?.dataset.layout===v",arg=layout)
  ev("saving")
  assert ev("selected && plan[selected[0]][selected[1]].folderRule===draft.folderRules.at(-1).layout")
  assert inventory(a._target(ev("writePlan()")))==inventory(a._state)
 p.click('[data-folder="2,0"]')
 set_rule('row')
 ev("saving")
 assert len(a._view()['settings']['folderRules'])==2
 def check():
  assert ev("plan[2][0].directCount===3 && plan[2].slice(1,4).includes('2-0:6') && plan[2][0].members.length===4")
  assert ev("plan.flat().some(x=>x.folderRule==='plain' && x.members.length===7 && !x.directCount)")
  assert inventory(materialize(s,ev("({style:'scenes',keep:true,pages:plan})")))==inventory(s)
 check()
 ev('d=>show(d)',a._view())
 ev('generate()')
 check()
 p.click('[data-folder="2,0"]')
 first=ev('plan[2][0].members[0]')
 p.click('[data-member="0"]')
 p.locator('#quickSlots button').first.click()
 p.wait_for_function("k=>plan[2][1]===k",arg=first)
 ev('saving')
 ev('d=>show(d)',a._view())
 ev('generate()')
 assert ev('plan[2][1]')==first
 p.click('[data-folder="2,0"]')
 set_rule('row1')
 assert ev('plan[2][1]')==first
 def check_history(layout):
  ev('saving')
  assert any(r['layout']==layout and r['direct'][0]==first for r in a._view()['settings']['folderRules'])
  assert inventory(a._target(ev('writePlan()')))==inventory(s)
 p.click('#undo')
 check_history('row')
 assert ev('plan[2][0].directCount===3')
 p.click('#redo')
 check_history('row1')
 assert ev('plan[2][0].directCount===1')
 p.click('[data-folder="2,0"]')
 assert ev("Array.from(document.querySelectorAll('#folderRule button'),b=>b.dataset.layout)")==['auto','plain','row1','row2','row']
 set_rule('row2')
 assert ev('plan[2][1].directCount===2 && blockWidth(2,1)===3 && blockWidth(2,0)===1 && pairStart(2,3)===1 && plan[2][2]')==first
 ev('d=>show(d)',a._view())
 ev('generate()')
 assert ev('plan[2][1].directCount===2 && plan[2][2]')==first
 before=ev("plan[2].slice(0,4)")
 p.locator('[data-folder="2,1"]').drag_to(p.locator('#newScreen'),steps=30)
 p.wait_for_function('plan.at(-1).length===3')
 assert ev('plan.at(-1)')==before[1:] and ev('plan[2][0]')==before[0]
 assert not errors,errors
 print("drag ok")
 p.click('#undo')
 assert ev('plan[2].slice(0,4)')==before
 p.click('[data-folder="2,1"]')
 set_rule('plain')
 assert ev("plan.flat().filter(k=>k.folderRule==='plain'&&k.members.length===7).length===2")
 p.click('#folderRules summary')
 p.locator('#folderRules button').first.click()
 p.wait_for_function("!pending && $('busy').hidden && draft.folderRules.length===1")
 assert ev('draft.folderRules.length===1')
 ev('saving')
 assert len(a._view()['settings']['folderRules'])==1
 a._key='other'
 ev('d=>show(d)',a._view())
 assert ev('draft.folderRules.length===0')
 a._key='test'
 ev('d=>show(d)',a._view())
 assert ev('draft.folderRules.length===1')
 pos=ev("Number(draft.folderRules[0].keys[0].split('-')[1].split(':')[0])")
 p.click(f'[data-folder="2,{pos}"]')
 p.click('#folderRule [data-layout=auto]')
 p.wait_for_function("!pending && $('busy').hidden && !draft.folderRules.length")
 ev('saving')
 assert not a._view()['settings'].get('folderRules')
 ev('d=>show(d)',a._view())
 assert ev('draft.folderRules.length===0')
 p.click('.screen[data-page="2"] .lockControl button')
 p.click('[data-folder="2,0"]')
 assert ev("pageLocks.has(2) && document.querySelectorAll('#folderRule [data-layout]:disabled').length===5")
 assert '解锁' in p.inner_text('#folderRule small')
 p.keyboard.press('Escape')
 from test_tablet import sample
 tablet=sample()
 tablet[:]=s
 a._state=tablet;a._key='tablet'
 ev('d=>show(d)',a._view())
 p.click('#many')
 p.click('[data-folder="2,0"]')
 assert p.locator('#folderRule button').count()==7
 for lang in main.LANGS:
  ev("l=>{locale=l;translateTemplate();render()}",lang)
  assert p.locator('#folderRule [data-layout]').all_text_contents()==[main.tr(lang,x) for x in ('跟随全局','普通文件夹','左夹右一','左夹右二','左夹右三','左夹右四','左夹右五')]
  assert p.get_attribute('#folderRule [data-layout=row5]','title')==main.tr(lang,'左夹右五仅可在横屏设置。')
 ev("locale='zh';translateTemplate();render()")
 for n in range(1,5):
  set_rule('row'+str(n))
  assert ev("plan[selected[0]][selected[1]].directCount")==n
 before=ev('writePlan()')
 assert p.is_disabled('#folderRule [data-layout=row5]')
 p.keyboard.press('Escape')
 p.click('#rotatePad')
 assert ev('writePlan()')==before
 p.click('[data-folder="2,0"]')
 assert p.is_enabled('#folderRule [data-layout=row5]')
 set_rule('row5')
 assert ev('plan[2][0].directCount===5')
 direct=ev('plan[2].slice(1,6)')
 p.click('#rotatePad')
 ev('generate()')
 before=ev('writePlan()')
 assert ev('plan[2][0].directCount===4')
 p.click('[data-folder="2,0"]')
 assert p.is_disabled('#folderRule [data-layout=row5]')
 p.keyboard.press('Escape')
 p.click('#rotatePad')
 assert ev('writePlan()')==before
 ev('generate()')
 assert ev('plan[2].slice(1,6)')==direct
 ev('saving')
 ev('d=>show(d)',a._view())
 ev('generate()')
 assert ev('plan[2].slice(1,6)')==direct
 assert inventory(a._target(ev('writePlan()')))==inventory(tablet)
 assert not errors,errors
 print('iPad folder controls, rotation and bound shortcuts OK')

 # Drag a right-aligned iPad group without taking the independent filler.
 from test_tablet import icon
 for horizontal,count in [(False,3),(True,4)]:
  state=sample()
  state[:]=[[icon(99)],[icon(98)],[dict(listType='folder',displayName='Tools',iconLists=[[icon(j) for j in range(7)]]),icon(7)]]
  a._state=state
  a._key='drag'+str(count)
  ev('d=>show(d)',a._view())
  if ev('landscape()')!=horizontal:p.click('#rotatePad')
  p.click('#many')
  p.click('[data-folder="2,0"]')
  set_rule('row'+str(count))
  before=ev('plan[2]')
  assert before[0]=='2-1' and before[1]['directCount']==count,before
  assert ev('blockWidth(2,0)===1 && blockWidth(2,1)')==count+1
  p.locator('[data-folder="2,1"]').drag_to(p.locator('#newScreen'),steps=30)
  p.wait_for_function('plan.length===4 && !pending')
  assert ev('plan[2]')==before[:1] and ev('plan[3]')==before[1:]
  assert inventory(a._target(ev('writePlan()')))==inventory(state)
  p.click('#undo')
  assert ev('plan[2]')==before
  p.click('#redo')
  assert ev('plan[2]')==before[:1] and ev('plan[3]')==before[1:]
  ev('saving')
  assert not errors,errors
  print('iPad drag and independent filler OK',count)
 b.close()
