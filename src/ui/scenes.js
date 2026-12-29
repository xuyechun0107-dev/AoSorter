let scenePlan=null,draft,target=null,pending=false
const pageName=scene=>scene?.custom?scene.name:t(scene?.name)
function subtitle(i){
 if(!scenePlan||original||!scenePlan.names?.[i])return ''
 const name=scenePlan.names[i]
 const custom=draft.scenes.find(s=>s.name===name)
 return ' · '+(custom?pageName(custom):t(name))
}
const locked=(i,k)=>!i||pageLocks.has(i)||app(k).fixed
const keepHome=()=>$('home').value==='keep'
const candidates=()=>ids().filter(k=>!keepHome()||!k.startsWith('1-'))
// Only explicit additions and exclusions persist. Resolve current categories
// when showing counts, editing membership and generating the actual plan.
const sceneKey=s=>s.custom?'custom:'+s.name:s.name
const broadScene=s=>!s.custom&&compactGroups.includes(s.name)&&!data.groups.includes(s.name)
const followsCategory=s=>s.custom||data.groups.includes(s.name)||broadScene(s)
function matchesScene(s,k){
 const detail=app(k).sceneCat
 return broadScene(s)?compactLabels[detail]===s.name:detail===sceneKey(s)
}
function pageOptions(selected){
 const menu=$('newPage')
 menu.replaceChildren()
 function addGroup(label,keys){
  if(!keys.length)return
  const group=document.createElement('optgroup')
  group.label=t(label)
  for(const key of keys)group.append(new Option(t(key),key))
  menu.append(group)
 }
 menu.add(new Option(t('新建分类…'),'自定义'))
 addGroup('自定义',customKeys())
 addGroup('精简分类',compactGroups.filter(c=>!data.groups.includes(c)))
 addGroup('详细分类',data.groups.filter(c=>!c.startsWith('custom:')))
 menu.add(new Option('VPN','VPN'))
 menu.value=selected
 if(!menu.value)menu.value='开发'
 menu.title=menu.selectedOptions[0].textContent
 $('sceneName').hidden=menu.value!=='自定义'
}
function sceneMembers(keys){
 const available=new Set(keys),taken=new Set(keepHome()||pageLocks.has(1)?[]:draft.pins)
 const pages=draft.scenes.map(s=>{
  const chosen=[]
  for(const k of s.keys)if(available.has(k)&&!taken.has(k)){chosen.push(k);taken.add(k)}
  return {name:s.name,keys:chosen}
 })
 // A detailed page wins over its broader group, regardless of creation order.
 const bySpecificity=draft.scenes.map((s,i)=>({s,i})).sort((a,b)=>Number(broadScene(a.s))-Number(broadScene(b.s)))
 bySpecificity.forEach(({s,i})=>{
  if(!followsCategory(s))return
  const skip=new Set(s.excluded)
  for(const k of keys)if(!taken.has(k)&&!skip.has(k)&&matchesScene(s,k)){
   pages[i].keys.push(k)
   taken.add(k)
  }
 })
 return pages
}
function setSceneMember(index,k,include){
 const s=draft.scenes[index]
 if(include){
  draft.pins=draft.pins.filter(id=>id!==k)
  for(const other of draft.scenes)other.keys=other.keys.filter(id=>id!==k)
  if(s.excluded)s.excluded=s.excluded.filter(id=>id!==k)
  const override=broadScene(s)&&draft.scenes.some(other=>other!==s&&!broadScene(other)&&matchesScene(other,k))
  if(override||!matchesScene(s,k))s.keys.push(k)
 }else{
  s.keys=s.keys.filter(id=>id!==k)
  if(matchesScene(s,k)&&!s.excluded.includes(k))s.excluded.push(k)
 }
}

for(let i=1;i<=15;i++)$('target').add(new Option('',i))
function initSettings(){
 for(const a of Object.values(data.items))if(a.sceneCat){
  a.cat=a.sceneCat
  if(!data.groups.includes(a.cat))data.groups.push(a.cat)
 }
 mode=0;draft={pins:[],scenes:[]};$('colorPacking').value='none';$('firstColor').value='auto'
 $('favoriteOrder').value='high';$('target').value='0';$('home').value='keep';$('packing').value='rows'
 $('limit').value=data.pages[1].filter(k=>app(k).kind==='widget').length>=2?8:20
 $('tops').value='3';$('newPage').selectedIndex=0;$('sceneName').value=''
 const saved=data.settings||{}
 categoryMode=saved.categoryMode??(Object.keys(saved).length?'detailed':'compact')
 mode=saved.mode??0;draft.folderRules=clone(saved.folderRules||[]);draft.pins=saved.pins||[];draft.scenes=clone(saved.scenes||[])
 for(const key of [...(saved.customCategories||[]),...draft.scenes.filter(s=>s.custom).map(sceneKey)]){
  if(!data.groups.includes(key))data.groups.push(key)
 }
 pageOptions(saved.newPage||'开发')
 for(const s of draft.scenes)if(followsCategory(s)&&!s.excluded){
  // Old presets stored a one-time selection. Keep out-of-category additions.
  s.keys=s.keys.filter(k=>!matchesScene(s,k))
  s.excluded=[]
 }
 fav=new Set(saved.fav||[])
 for(const id of optionIds)if(saved[id]!==undefined)$(id).value=String(saved[id])
 $('sceneName').hidden=$('newPage').value!=='自定义'
}
const optionIds=['firstColor','colorPacking','packing','home','limit','tops','target','favoriteOrder','newPage']
let saving=Promise.resolve()
function rememberSettings(){
 if(!data||data.channel==='demo')return
 const token=data.token
 const options=clone({mode,categoryMode,customCategories:customKeys(),folderRules:draft.folderRules,pins:draft.pins,scenes:draft.scenes,fav:[...fav]})
 for(const id of optionIds)options[id]=['limit','tops','target'].includes(id)?Number($(id).value):$(id).value
 saving=saving.then(async()=>{
  const r=await window.pywebview.api.save_settings(token,options)
  if(!r.ok)throw Error(r.error)
 }).catch(e=>note(t('配置未保存')+' · '+e.message,true))
}
function dirty(){
 rememberSettings()
 pending=true;$('apply').disabled=true
 note(t('设置已更新，点击「生成预览」查看结果。'))
}
function closePicker(){
 target=null;$('picker').hidden=true;$('inspector').hidden=false
}
function edit(i){
 target=i;$('picker').hidden=false;$('inspector').hidden=true
 $('search').value='';$('picker').parentElement.scrollTop=0
 refreshSettings()
}
function refreshSettings(){
 renderFolderRules()
 $('packing').querySelector('[value="rows"]').textContent=groupWidth()===6?t('左夹右五'):widePad()?t('左夹右四'):t('左夹右三')
 if($('newPage').dataset.lang!==locale){
  pageOptions($('newPage').value)
  $('newPage').dataset.lang=locale
 }
 const local=mode===2
 $('home').disabled=local
 $('customHome').hidden=keepHome()||local
 $('groupSystem').hidden=local||!keepHome()||pageLocks.has(1)||!systemCategories.some(c=>ids().filter(k=>app(k).cat===c).length>=2)
 for(let n=1;n<=$('target').options.length-1;n++)$('target').options[n].textContent=t('最多 {0} 屏',n)
 const colorFolders=mode===3&&$('colorPacking').value==='colors'
 $('colorPacking').parentElement.hidden=mode!==3
 $('target').disabled=local
 $('extra').hidden=local
 $('home').parentElement.hidden=local
 $('packing').parentElement.hidden=local||mode===3
 $('target').parentElement.hidden=local
 if(local)closePicker()
 $('favoriteOrder').parentElement.hidden=local||mode===3
 const color=$('firstColor')
 color.parentElement.hidden=mode!==3
 const swatch=color.selectedOptions[0]?.dataset.swatch
 color.classList.toggle('swatch',!!swatch)
 color.style.setProperty('--swatch',swatch||'transparent')
 $('favoriteOrder').disabled=mode===3||local
 $('orderHint').hidden=local||mode===3
 const sort=$('favoriteOrder').value
 $('orderHint').textContent=({high:t('高 → 低'),low:t('低 → 高'),az:t('A → Z · 中文按拼音'),za:t('Z → A · 中文按拼音'),group:t('同类相邻，类内按频率从高到低')})[sort]+
   (['high','low'].includes(sort)&&!Object.keys(freq).length?' · '+t('暂无频率，沿用原顺序'):'')
 $('rules').textContent=local?t('仅在原屏内按分类排列，保留首屏、现有文件夹和屏数。'):
   (mode===3?(colorFolders?t('每夹最多 9 个应用。常用应用排在所属色夹后，单个或未知颜色的应用平铺。'):t('按主色平铺，普通文件夹会拆开。')):($('packing').value==='rows'?(categoryMode==='compact'?t('★ 常用优先直达，同类可在一屏排多行。'):t('★ 常用靠右排，超过三个续屏。拖左夹移动整行。')):t('常用放在分类夹下方。')))+
   (Number($('target').value)&&mode!==3&&$('packing').value!=='none'?' '+t('必要时增加收纳，包括「其他」。'):'')+' '+t('固定项不移动，专页计入总屏数。')
 if(!local&&mode!==3&&['pairs','mixed'].includes($('packing').value)){
  $('rules').textContent=($('packing').value==='pairs'?t('每行两类，每类左夹右一。'):t('常用满三个且能成夹时占一行，其余左夹右一。'))+
    ' '+t('按排序选常用，没标记则自动选。打开夹子点应用可换到外面。')
 }
 if(groupWidth()===6&&!local&&mode!==3){
  const packing=$('packing').value
  if(packing==='rows')$('rules').textContent=t('左夹右五')+' · '+t('按排序选常用，没标记则自动选。打开夹子点应用可换到外面。')
  if(packing==='pairs'||packing==='mixed')$('rules').textContent=(packing==='mixed'?t('五个常用可独占一行。')+' ':'')+t('每行两类，每类左夹右二。')+' '+t('按排序选常用，没标记则自动选。打开夹子点应用可换到外面。')
 }else if(widePad()&&!local&&mode!==3){
  const packing=$('packing').value
  if(packing==='rows')$('rules').textContent=t('左侧文件夹，右侧四个应用，常用优先。')
  if(packing==='pairs'||packing==='mixed')$('rules').textContent=(packing==='mixed'?t('四个常用可独占一行。')+' ':'')+t('左边一夹一图，右边一夹两图。两个以上常用优先放右边。')+' '+t('按排序选常用，没标记则自动选。打开夹子点应用可换到外面。')
 }
 $('markCounts').hidden=local
 $('markCounts').textContent=t('首屏 {0} · ★ 常用 {1} · 点击图标标记',draft.pins.length,fav.size)
 if([...draft.pins,...fav].some(k=>plan[0].includes(k)))$('markCounts').textContent+=t('（底栏标记移出后生效）')
 if(keepHome()&&(draft.pins.length||[...fav].some(k=>k.startsWith('1-'))))$('markCounts').textContent+=t('（保留原首屏时，首屏相关标记暂停）')
 const keys=sceneCandidates(),pages=sceneMembers(keys)
 $('targets').replaceChildren()
 draft.scenes.forEach((s,i)=>{
  const b=document.createElement('button')
  b.classList.toggle('active',i===target)
  b.innerHTML=esc(pageName(s))+'<span>'+esc(t('{0} 项',pages[i].keys.length))+' ›</span>'
  b.onclick=()=>edit(i);$('targets').append(b)
 })
 if(target!==null){
  const active=draft.scenes[target]
  $('pageGuide').textContent=t(active.custom?'点选应用会将它改为此分类。取消选择只移出专页，保留分类。':followsCategory(active)?'同类应用自动加入，包括常用。指定首屏优先。点击应用可调整归属。':'点击应用更改归属，空页自动跳过。VPN 只按名称推荐。')
  $('pickName').textContent=pageName(draft.scenes[target])+' · '+pages[target].keys.length
  choices(keys,pages)
 }
}
function sceneCandidates(){
 const dup=new Set(duplicateKeys())
 return candidates().filter(k=>!dup.has(k))
}
function choices(keys,pages=sceneMembers(keys)){
 const owners=new Map()
 pages.forEach((s,i)=>s.keys.forEach(k=>owners.set(k,i)))
 const box=$('choices')
 box.replaceChildren()
 const query=$('search').value.trim().toLowerCase()
 for(let k of keys){
  const a=app(k),folder=a.parent?app(a.parent).name:''
  if(!(a.name+' '+folder+' '+t(a.sceneCat)+' '+t(groupFor(k))).toLowerCase().includes(query))continue
  const current=owners.get(k)===target
  const owner=draft.pins.includes(k)?t('首屏'):pageName(draft.scenes[owners.get(k)])||(fav.has(k)?t('常用'):'')
  let b=document.createElement('button')
  b.title=a.name;b.classList.toggle('active',current)
  b.innerHTML=(pics[k]?'<img src="'+pics[k]+'">':'<i>'+esc(a.name.slice(0,1))+'</i>')+'<span>'+esc(a.name)+'<small>'+(current?'✓ ':owner?esc(t('移自'))+' ':'')+esc(owner||folder||t(groupFor(k)))+'</small></span>'
  b.onclick=async()=>{
   const dest=draft.scenes[target]
   if(!current&&dest.custom&&!matchesScene(dest,k)){
    const items=await call(t('正在更新分类…'),'remember',data.token,k,sceneKey(dest))
    if(!items)return
    data.items=items;translateItems()
   }
   setSceneMember(target,k,!current)
   dirty();render()
  }
  box.append(b)
 }
 if(!box.children.length)box.textContent=t('没有匹配的应用')
}
$('search').oninput=()=>choices(sceneCandidates())
$('finish').onclick=()=>{closePicker();render()}
$('clear').onclick=()=>{
 for(const k of sceneMembers(sceneCandidates())[target].keys)setSceneMember(target,k,false)
 dirty();refreshSettings()
}
$('remove').onclick=()=>{draft.scenes.splice(target,1);closePicker();dirty();render()}
$('newPage').onchange=()=>{
 const menu=$('newPage')
 menu.title=menu.selectedOptions[0].textContent
 $('sceneName').hidden=menu.value!=='自定义'
 if(!$('sceneName').hidden)$('sceneName').focus()
 rememberSettings()
}
$('sceneName').onkeydown=e=>{
 if(!e.isComposing&&e.key==='Enter'){e.preventDefault();$('addScene').click()}
}
$('addScene').onclick=()=>{
 const chosen=$('newPage').value
 const creating=chosen==='自定义'
 const custom=creating||chosen.startsWith('custom:')
 const name=creating?$('sceneName').value.trim():custom?chosen.slice(7):chosen
 if(!name){note(t('请输入页面名称'),true);$('sceneName').focus();return}
 if(/[\x00-\x1f]/.test(name)){note(t('分类无效'),true);return}
 const found=draft.scenes.findIndex(s=>s.name===name)
 if(found>=0){edit(found);return}
 const scene={name,custom,keys:[]}
 if(custom&&!data.groups.includes(sceneKey(scene)))data.groups.push(sceneKey(scene))
 if(followsCategory(scene))scene.excluded=[]
 else if(name==='VPN'){
  const used=new Set([...draft.pins,...fav,...sceneMembers(sceneCandidates()).flatMap(s=>s.keys)])
  scene.keys=sceneCandidates().filter(k=>app(k).hint===name&&!used.has(k))
 }
 draft.scenes.push(scene)
 $('sceneName').value=''
 pageOptions(sceneKey(scene))
 dirty();edit(draft.scenes.length-1)
}
for(const id of ['home','packing','firstColor','colorPacking','target','tops','limit','favoriteOrder'])$(id).onchange=()=>{dirty();refreshSettings()}
$('groupSystem').onclick=()=>{
 if(pageLocks.has(1)||mode===2)return
 $('home').value='auto'
 if(!$('tops').value||$('tops').value==='0')$('tops').value='3'
 $('home').dispatchEvent(new Event('change'))
 generate()
}
// The sample desktop draws solid tiles instead of loading device icons.
function demoTone(k){
 const hex=tileColor(k)
 const [r,g,b]=hex.slice(1).match(/../g).map(v=>parseInt(v,16))
 const max=Math.max(r,g,b),delta=max-Math.min(r,g,b)
 if(delta<max*.14||max<31)return 1000+Math.round(max*1000/255)
 const hue=max===r?(g-b)/delta:max===g?2+(b-r)/delta:4+(r-g)/delta
 return [Math.round(((hue/6+1.04)%1)*1000)%1000,Math.round((max-delta/2)*1000/255)]
}
async function generate(){
 if(!data)return
 const widgets=rows=>Object.fromEntries(rows.flatMap((row,i)=>row.flatMap((k,j)=>app(k).widgetSpan&&!app(k).storedWidget?[[k,[i,j]]]:[])))
 const current=widgets(plan),moved=JSON.stringify(current)!==JSON.stringify(widgets(data.pages))
 const keep=keepHome(),goal=Number($('target').value)
 if(mode===2){
  const dockChanged=moved||pageLocks.size>0||JSON.stringify(plan[0])!==JSON.stringify(data.pages[0])
  plan=clone(dockChanged||visibilityChanged()?plan:data.pages)
  for(let i=2;i<plan.length;i++){
   if(pageLocks.has(i))continue
   const keys=plan[i].filter(k=>!app(k).fixed).sort((a,b)=>groups().indexOf(groupFor(a))-groups().indexOf(groupFor(b)))
   plan[i]=plan[i].map(k=>app(k).fixed?k:keys.shift())
  }
  scenePlan=dockChanged||visibilityChanged()?{...visibility(),pages:plan,gridSlots:scenePlan?.gridSlots,keep:false,names:plan.map(()=>'')}:null
 }else{
  const excluded=new Set([...parked,...duplicateKeys().filter(k=>!keep||!k.startsWith('1-'))])
  const reserved=new Set(pageLocks)
  // A locally restored widget has no original device slot to anchor it to.
  plan.forEach((row,i)=>{if(i&&row.some(k=>app(k).storedWidget))reserved.add(i)})
  if(moved&&keep&&JSON.stringify(plan[1])!==JSON.stringify(data.pages[1]))reserved.add(1)
  const widgetPositions=moved?Object.fromEntries(Object.entries(current).filter(([,pos])=>!reserved.has(pos[0]))):{}
  const locks=[...reserved].map(index=>({index,row:plan[index],name:scenePlan?.names[index]||''}))
  const opts={...draft,landscape:landscape(),locks,widgetPositions,scenes:sceneMembers(candidates().filter(k=>!excluded.has(k))),categoryMode,...visibility(excluded),dock:plan[0],language:locale,keep,folders:Number($('tops').value),count:Number($('limit').value),
    fav:[...fav],favoriteOrder:$('favoriteOrder').value,freq,cats:{},target:goal,autoCompact:true,packing:mode===3?$('colorPacking').value:$('packing').value,
    firstColor:$('firstColor').value,priority:['category','frequent','','color'][mode],tones:mode===3?Object.fromEntries(candidates().map(k=>[k,tones[k]??(data.channel==='demo'?demoTone(k):3000)])):{}}
  const result=await call(t('正在重新排版…'),'arrange',data.token,opts)
  if(!result||!respectsLocks(result.pages))return
  if(excluded.size>parked.size)shelfOpen=true
  parked=excluded;scenePlan={...visibility(),...result};plan=result.pages
  if(bindFolderShortcuts(plan))rememberSettings()
 }
 closeFolder();focused=null;pending=false;closePicker();selected=swap=null;original=false
 page=pageLocks.size?Math.min(page,plan.length-1):1;multi=true;viewChosen=true;render()
 const count=visiblePages().length-1
 let msg=t('原 {0} 屏 → 预览 {1} 屏',data.pages.length-1,count)
 if(scenePlan&&goal&&count>goal){
  msg+=' · '+t('未达到 {0} 屏目标。',goal)+' '
  if(scenePlan.anchor>1)msg+=t('第 {0} 屏有固定项。',scenePlan.anchor)+' '
  if(scenePlan.dedicated)msg+=t('独立页占 {0} 屏。',scenePlan.dedicated)+' '
  if(scenePlan.overflow)msg+=t('同类常用已分屏。')
  else if(scenePlan.anchor<=1)msg+=keep?t('可尝试自定义首屏或增加收纳。'):t('当前容量不足，请调整收纳方式。')
 }else if(scenePlan&&scenePlan.packing!==$('packing').value&&mode!==3)msg+=' · '+t('已增加文件夹以减少屏数')
 const hiddenCount=visibility().parkedWidgets.length+visibility().hidden.filter(k=>!bundle.members.includes(k)).length
 if(hiddenCount)msg+=' · '+t('回收区')+' · '+hiddenCount
 note(msg,Boolean(scenePlan&&goal&&count>goal))
 return true
}
