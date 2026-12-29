// Editing history never crosses a device read or a successful write.
let parked=new Set(),libraryKeys=[],shelfOpen=false
let parkedFolders=[],bundle={members:[],name:''}
let pageLocks=new Set(),storedWidgets=[]
function widgetView(k){
 const a=data.items[k],cut=!original&&scenePlan?.widgetCuts?.[k]
 if(!cut?.length)return a
 const keep=(_,n)=>!cut.includes(n)
 const children=a.children.filter(keep)
 return {...a,children,thumbs:a.thumbs.filter(keep),widgetTypes:a.widgetTypes.filter(keep),
         name:children.length===1?t(children[0]):a.name}
}
let past=[],future=[],lastLayout=null
function clearHistory(){
 past=[];future=[];lastLayout=null;shelfOpen=false
}
function resetShelf(){
 parkedFolders=[];bundle={members:[],name:''}
 libraryKeys=Object.keys(data.items).filter(k=>app(k).library)
 storedWidgets=Object.keys(data.items).filter(k=>data.items[k].storedWidget)
 parked=new Set([...libraryKeys,...storedWidgets])
}
function visibility(s=parked){
 return {hidden:[...s].filter(k=>!app(k).library&&!app(k).widgetSpan),added:libraryKeys.filter(k=>!s.has(k)),
  parkedWidgets:[...s].filter(k=>app(k).widgetSpan&&!app(k).storedWidget),
  restoredWidgets:storedWidgets.filter(k=>!s.has(k)),
  deletedWidgets:scenePlan?.deletedWidgets||[],widgetCuts:scenePlan?.widgetCuts||{}}
}
function visibilityChanged(){return Object.values(visibility()).some(v=>Object.keys(v).length>0)}
function snapshot(){
 const meta=scenePlan?{...scenePlan,pages:undefined}:null
 return {folderRules:clone(draft.folderRules||[]),locks:[...pageLocks],pages:clone(plan),meta:clone(meta),shelf:[...parked],folders:clone(parkedFolders),bundle:clone(bundle),page,pending,categoryMode}
}
function trackLayout(){
 const now=snapshot()
 const content=x=>JSON.stringify([x.folderRules,x.locks,x.pages,x.shelf,x.folders,x.bundle.members,x.meta?.widgetCuts||{}])
 if(lastLayout&&content(lastLayout)!==content(now)){
  past.push(lastLayout)
  if(past.length>80)past.shift()
  future=[]
 }
 lastLayout=now
 $('undo').disabled=!past.length
 $('redo').disabled=!future.length
}
function travel(back){
 const stack=back?past:future
 if(!stack.length||drag||!$('busy').hidden||document.querySelector('dialog[open]'))return
 ;(back?future:past).push(lastLayout)
 const target=stack.pop()
 if(JSON.stringify(draft.folderRules||[])!==JSON.stringify(target.folderRules)){
  draft.folderRules=clone(target.folderRules);rememberSettings()
 }
 pageLocks=new Set(target.locks)
 plan=clone(target.pages);parked=new Set(target.shelf);parkedFolders=clone(target.folders);bundle=clone(target.bundle)
 scenePlan=target.meta?{...clone(target.meta),pages:plan}:null
 pending=target.pending||target.categoryMode!==categoryMode;page=target.page;lastLayout=null
 selected=focused=swap=null;original=false;closeFolder();closePicker()
 render();note((back?t('已撤销上一步桌面编辑'):t('已恢复上一步桌面编辑'))+previewSuffix())
}
$('undo').onclick=()=>travel(true)
$('redo').onclick=()=>travel(false)
document.addEventListener('keydown',e=>{
 if(!(e.metaKey||e.ctrlKey)||e.altKey||e.isComposing||e.target.closest('input,textarea,select,[contenteditable],dialog')||document.querySelector('dialog[open]'))return
 const k=e.key.toLowerCase()
 if(k!=='z'&&k!=='y')return
 e.preventDefault()
 travel(k==='z'&&!e.shiftKey)
},true)
function duplicateKeys(){
 const protectedKeys=new Set([...pageLocks].flatMap(i=>plan[i].flatMap(k=>[k,...membersOf(k)])))
 const result=[]
 for(const group of data.duplicates||[]){
  const visible=group.filter(k=>!parked.has(k))
  const rank=k=>protectedKeys.has(k)?-1:plan[0].includes(k)?0:draft.pins.includes(k)?1:fav.has(k)?2:k.includes(':')?4:3
  visible.sort((a,b)=>rank(a)-rank(b))
  result.push(...visible.slice(1).filter(k=>!protectedKeys.has(k)))
 }
 return result
}
function syncWorkspace(){
 trackLayout()
 const dup=duplicateKeys()
 $('dedupe').hidden=!dup.length
 $('dedupe').disabled=original
 $('dedupe').textContent=t('收起重复图标')+' · '+dup.length
 renderBuilder()
 const grouped=new Set([...bundle.members,...parkedFolders.flatMap(f=>f.members)])
 const singles=[...parked].filter(k=>!grouped.has(k))
 const count=parkedFolders.length+singles.length
 $('shelfToggle').textContent=(shelfOpen?t('收起回收区'):t('展开回收区'))+' · '+count
 $('shelfToggle').disabled=original
 $('shelf').hidden=!shelfOpen||original
 document.body.classList.toggle('shelfOpen',shelfOpen&&!original)
 $('shelfInfo').textContent=data.libraryError?t('清单未读取'):t('不卸载')
 $('shelfList').replaceChildren()
 for(const group of parkedFolders){
  const b=document.createElement('button')
  b.dataset.parkedFolder=group.name
  b.title=group.name+' · '+t('{0} 个应用，拖回桌面或点击放到当前屏',group.members.length)
  b.innerHTML=art(group)+'<span>'+esc(group.name)+'</span>'
  b.onclick=()=>{if(!b.dataset.dragged)placeFolder(group,null,{group:true},page)}
  bindDrag(b,group,{shelf:true,group:true})
  $('shelfList').append(b)
 }
 for(const k of singles.reverse()){
  const b=document.createElement('button')
  b.title=app(k).name+' · '+(app(k).library?t('未在桌面'):app(k).widgetSpan?t('预览隐藏'):t('需手动隐藏'))+' · '+t('拖回桌面或点击放回当前屏')
  b.innerHTML=art(k)+'<span>'+esc(app(k).name)+'</span>'
  b.dataset.parked=k
  b.onclick=()=>{if(!b.dataset.dragged)unpark(k,null,page)}
  bindDrag(b,k,{shelf:true,widget:!!app(k).widgetSpan})
  $('shelfList').append(b)
 }
 if(!count)$('shelfList').textContent=t('移入回收区')
}
$('shelfToggle').onclick=()=>{shelfOpen=!shelfOpen;syncWorkspace()}
$('dedupe').onclick=()=>parkIcons(duplicateKeys())
async function parkIcons(keys){
 if(original||!keys.length)return
 const next=clone(plan),names=scenePlan?.names.slice()||plan.map(()=>''),s=new Set(parked)
 try{
  for(const k of keys){
   if(!app(k).canDock||s.has(k))throw Error(t('请选择普通应用'))
   takeIcon(next,k);s.add(k)
  }
  trimScreens(next,names)
 }catch(e){note(e.message,true);return}
 if(!await commitFolderEdit(next,names,s))return
 parked=s;shelfOpen=true;closeFolder();closePicker();render()
 note(t('已将 {0} 个图标放入回收区 · 仅预览，不卸载应用',keys.length))
}
async function unpark(k,dest,target){
 if(original||!parked.has(k)||dest===$('shelf'))return
 if(app(k).widgetSpan)return restoreWidget(k,dest,target)
 const slot=dest?.dataset.folder||dest?.dataset.slot
 const [i,j]=slot?slot.split(',').map(Number):[target||blankScreen(dest),null]
 if(!i&&!dest?.dataset.dock){note(t('请拖到桌面、文件夹或新建屏幕'));return}
 const next=clone(plan),names=scenePlan?.names.slice()||plan.map(()=>''),s=new Set(parked)
 s.delete(k)
 try{
  if(i===next.length){next.push([]);names.push('手动整理')}
  if(!i){
   if(next[0].length>=dockLimit())throw Error(t('底栏已满'))
   next[0].push(k)
  }else if(dest?.dataset.folder){
   const list=folderCopy(next[i],j).members
   if(list.length>=folderSize()*15)throw Error(t('文件夹已满'))
   list.push(k)
  }else insertOnScreen(next,i,j,k)
  while(names.length<next.length)names.push('手动整理')
 }catch(e){note(e.message,true);return}
 if(!await commitFolderEdit(next,names,s))return
 parked=s;page=i||page;closeFolder();render();note(t('已放回桌面')+previewSuffix())
}

// The shelf and the in-progress folder share the validation set, but a
// partial folder is never sent to the device as a visibility change.
function renderBuilder(){
 const el=$('bundleIcon'),n=bundle.members.length
 $('bundleName').value=bundle.name
 $('bundleName').disabled=original
 $('bundleHint').textContent=n?(n===1?t('1 个应用 · 再拖入一个'):t('{0} 个应用 · 拖到桌面',n)):t('逐个拖入应用')
 el.innerHTML=n?art(bundle):'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 7V5a2 2 0 0 1 2-2h5l3 4h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7h10M12 10v7m-3.5-3.5h7"/></svg>'
 el.disabled=original
 el.classList.toggle('ready',n>=2)
 $('bundleCount').hidden=!n
 $('bundleCount').textContent=n
 el.title=[bundle.name||t('新建文件夹'),$('bundleHint').textContent,bundle.members.map(k=>app(k).name).join(appSeparator())].filter(Boolean).join(' · ')
 if(original||!n)editBundleName(false)
 if(n>=2)bindDrag(el,bundle,{bundle:true})
 else el.onpointerdown=el.onpointermove=el.onpointerup=null
}
function editBundleName(open){
 $('bundleEditor').hidden=!open
 $('bundleIcon').setAttribute('aria-expanded',String(open))
 if(open){$('bundleName').focus();$('bundleName').select()}
}
$('bundleIcon').onclick=e=>{
 if(e.detail&&e.currentTarget.dataset.dragged)return
 editBundleName($('bundleEditor').hidden)
}
$('bundleIcon').addEventListener('pointerdown',e=>{delete e.currentTarget.dataset.dragged})
document.addEventListener('pointerdown',e=>{
 if(!$('bundleEditor').hidden&&!$('builder').contains(e.target))editBundleName(false)
},true)
$('bundleName').onkeydown=e=>{
 if(!e.isComposing&&['Enter','Escape'].includes(e.key)){
  e.preventDefault()
  e.stopPropagation()
  editBundleName(false)
  $('bundleIcon').focus()
 }
}
$('bundleName').oninput=e=>{
 bundle.name=e.target.value
 $('bundleIcon').title=(bundle.name||t('新建文件夹'))+' · '+$('bundleHint').textContent
 if(lastLayout)lastLayout.bundle.name=bundle.name
}
async function collectIcon(k){
 if(original||!app(k).canDock||bundle.members.includes(k))return
 if(bundle.members.length>=folderSize()*15){note(t('文件夹已满'),true);return}
 const next=clone(plan),names=scenePlan?.names.slice()||plan.map(()=>''),s=new Set(parked)
 if(!s.has(k)){
  try{takeIcon(next,k);trimScreens(next,names)}
  catch(e){note(e.message,true);return}
  s.add(k)
  if(!await commitFolderEdit(next,names,s))return
 }
 parked=s;bundle.members.push(k)
 closeFolder();closePicker();render()
 note(bundle.members.length===1?t('已放入新文件夹，再拖入一个应用即可成夹'):t('可继续添加应用，或将左下角文件夹拖到桌面'))
}
async function parkFolder({i,j}){
 if(original)return
 const next=clone(plan),names=scenePlan?.names.slice()||plan.map(()=>''),s=new Set(parked)
 const [item]=next[i].splice(j,1)
 const members=membersOf(item)
 if(!members.length||members.some(k=>!app(k).canDock)){note(t('这个文件夹含固定项目，无法整夹收起'),true);return}
 try{trimScreens(next,names)}catch(e){note(e.message,true);return}
 for(const k of members)s.add(k)
 if(!await commitFolderEdit(next,names,s))return
 // A category row stays on the desktop. Only its actual folder is parked.
 if(typeof item==='object')delete item.directCount
 parkedFolders.unshift({item,name:app(item).name,members})
 parked=s;shelfOpen=true;closeFolder();closePicker();render()
 $('shelfList').scrollTop=0
 note(t('已收起整个文件夹 · {0} 个应用，拖回桌面可还原',members.length))
}
async function placeFolder(group,dest,src,target){
 if(original||dest===$('shelf')||dest===$('builder'))return
 const slot=dest?.dataset.slot||dest?.dataset.folder
 const [i,j]=slot?slot.split(',').map(Number):[target||blankScreen(dest),null]
 if(!i){note(t('请拖到桌面或新建屏幕区域'));return}
 if(src.bundle&&group.members.length<2){note(t('请至少添加两个应用'));return}
 const item=src.group?group.item:{name:group.name.trim(),members:[...group.members]}
 if(src.bundle&&!item.name){item.autoName='新建文件夹';item.name=t(item.autoName)}
 const next=clone(plan),names=scenePlan?.names.slice()||plan.map(()=>''),s=new Set(parked)
 for(const k of group.members)s.delete(k)
 try{
  if(i===next.length)next.push([])
  insertOnScreen(next,i,j,item)
  while(names.length<next.length)names.push('手动整理')
 }catch(e){note(e.message,true);return}
 if(!await commitFolderEdit(next,names,s))return
 parked=s
 if(src.group)parkedFolders=parkedFolders.filter(f=>f!==group)
 else bundle={name:'',members:[]}
 page=i;closeFolder();closePicker();render()
 note((src.group?t('文件夹已放回桌面'):t('已新建文件夹，左下角可继续添加'))+previewSuffix())
}

const scrollTimers=new WeakMap()
document.addEventListener('scroll',e=>{
 const el=e.target
 if(!(el instanceof Element))return
 el.classList.add('scrolling')
 clearTimeout(scrollTimers.get(el))
 scrollTimers.set(el,setTimeout(()=>el.classList.remove('scrolling'),750))
},true)

function respectsLocks(next){
 for(const i of pageLocks)if(JSON.stringify(next[i])!==JSON.stringify(plan[i])){
  note(t('请先解锁此屏'),true)
  return false
 }
 return true
}
function lockControl(i){
 const holder=document.createElement('div')
 holder.className='lockControl'
 if(original||i>=plan.length)return holder
 const b=document.createElement('button'),on=pageLocks.has(i)
 b.title=t(on?'解锁第 {0} 屏':'锁定第 {0} 屏',i)
 b.setAttribute('aria-label',b.title)
 b.setAttribute('aria-pressed',String(on))
 b.innerHTML='<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><rect x="5" y="10" width="14" height="11" rx="3"/><path d="M12 14v3M8 10V6a4 4 0 0 1 8 0'+(on?'v4':'')+'"/></svg>'
 b.onclick=()=>{
  if(drag||original)return
  if(on)pageLocks.delete(i);else pageLocks.add(i)
  page=i;swap=selected=focused=null;closeFolder();render()
  note(t(on?'已解锁第 {0} 屏':'已锁定第 {0} 屏，重新生成时保持不变',i)+previewSuffix())
 }
 holder.append(b)
 return holder
}

async function editWidget(k,action,index){
 if(original||!app(k)?.widgetSpan)return
 const next=clone(plan),names=scenePlan?.names.slice()||next.map(()=>'')
 const i=next.findIndex(row=>row.includes(k))
 if(i<1||pageLocks.has(i))return
 const j=next[i].indexOf(k),s=new Set(parked)
 const edits={widgetCuts:clone(scenePlan?.widgetCuts||{}),deletedWidgets:[...(scenePlan?.deletedWidgets||[])]}
 if(action==='cut'){
  const cuts=edits.widgetCuts[k]??=[]
  const remaining=data.items[k].children.map((_,n)=>n).filter(n=>!cuts.includes(n))
  if(remaining.length<2||remaining[index]===undefined)return
  cuts.push(remaining[index])
 }else{
  next[i].splice(j,1)
  try{trimScreens(next,names)}catch(e){note(e.message,true);return}
  if(action==='park'||app(k).storedWidget)s.add(k)
  if(action==='delete')delete edits.widgetCuts[k]
  if(action==='delete'&&!app(k).storedWidget)edits.deletedWidgets.push(k)
 }
 if(!await commitFolderEdit(next,names,s,edits))return
 parked=s;page=Math.min(i,next.length-1)
 if(action==='park')shelfOpen=true
 if(action==='cut')selected=[i,j]
 render()
 note(t(action==='park'?'移入回收区':action==='cut'?'移出堆栈':'已从桌面移除')+previewSuffix())
}
async function restoreWidget(k,dest,target){
 const slot=dest?.dataset.widget||dest?.dataset.slot
 const [i,j]=slot?slot.split(',').map(Number):[target||blankScreen(dest),null]
 if(!i||dest?.dataset.folder){note(t('请拖到可调整的桌面区域'),true);return}
 if(pageLocks.has(i)){note(t('请先解锁此屏'),true);return}
 const next=clone(plan),names=scenePlan?.names.slice()||next.map(()=>''),s=new Set(parked)
 if(i===next.length){next.push([]);names.push('手动整理')}
 s.delete(k)
 const old=data.pages[i]?.indexOf(k)??-1
 const at=j??(old>=0?Math.min(old,next[i].length):next[i].length)
 next[i].splice(at,0,k)
 if(!await commitFolderEdit(next,names,s,{widgetPlacement:[i,at]}))return
 parked=s;page=i;selected=[i,next[i].indexOf(k)];render()
 note(t('已放回桌面')+previewSuffix())
}

// Display and write the same derived folder. Keep its members in the shelf
// during editing so undo, sorting and dragging back all work on the same keys.
function manualFolderPlan(){
 const skip=new Set()
 for(const group of data.duplicates||[]){
  const first=group.every(k=>parked.has(k))?group[0]:null
  for(const k of group)if(k!==first)skip.add(k)
 }
 const keys=visibility().hidden.filter(k=>!skip.has(k)&&!bundle.members.includes(k))
 if(!keys.length)return {pages:plan,remaining:parked}
 const pages=plan.slice(),remaining=new Set(parked),limit=folderSize()*15
 let last=pages.length-1
 pages[last]=pages[last].slice()
 for(let i=0;i<keys.length;i+=limit){
  if(pageLocks.has(last)||last===1&&scenePlan?.keep||pages[last].length>=screenSlots(last)){
   pages.push([]);last++
  }
  const members=keys.slice(i,i+limit)
  members.forEach(k=>remaining.delete(k))
  pages[last].push({name:t('需手动隐藏'),members,manualHide:true})
 }
 return {pages,remaining}
}
function visiblePages(){return original?data.pages:manualFolderPlan().pages}
function writePlan(){
 if(!scenePlan)return plan
 const {pages,remaining}=manualFolderPlan()
 return {style:'scenes',keep:scenePlan.keep,pages,...visibility(remaining)}
}
