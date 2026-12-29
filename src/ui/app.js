const $=id=>document.getElementById(id), clone=x=>JSON.parse(JSON.stringify(x)), colors=['#198e67','#ca5265','#437ccc','#da8344','#3999ac','#b28a39','#8465b3','#63a348','#506076','#687b85']
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
let multi=false,viewChosen=false,showAllScreens=false
let data,plan,page=1,selected=null,mode=0,original=false,pics={},tones={},freq={},fav=new Set(),openGroup='',swap=null
let categoryMode='compact'
const tablet=()=>data?.tablet
let padLandscape=false
const landscape=()=>!!tablet()&&padLandscape
const frameRatio=()=>landscape()?1/0.72:tablet()?0.72:0.505
const dockLimit=()=>tablet()?.dock||4
const folderSize=()=>tablet()?tablet().fc*tablet().fr:9
const gridColumns=()=>landscape()?tablet().rows:tablet()?.cols||4
const gridRows=()=>landscape()?tablet().cols:data.gridRows||tablet()?.rows||6
const activeGrid=()=>original?data.gridSlots:scenePlan?.gridSlots??data.gridSlots
function pageSlots(i,view){
 const grids=view?view.gridSlots:activeGrid()
 return (landscape()?grids?.landscape?.[i]:null)??grids?.[i]
}
function pageRows(i,view){
 const slots=pageSlots(i,view)
 return landscape()&&slots?.length?Math.max(...slots.map(([x,y,w,h])=>y+h)):gridRows()
}
function pageColumns(i,view){
 const slots=pageSlots(i,view)
 return slots?.length?Math.max(...slots.map(([x,y,w])=>x+w)):gridColumns()
}
const widePad=()=>!!tablet()&&gridColumns()>=5
const groupWidth=()=>landscape()&&gridColumns()===6?6:widePad()?5:4
const screenSlots=i=>activeGrid()?.[i]?.length??gridColumns()*gridRows()
const slotAt=(i,j)=>pageSlots(i)?.[j]??[j%gridColumns(),Math.floor(j/gridColumns()),1,1]
function gridPosition(el,cell){
 if(!cell)return
 const [x,y,w,h]=cell
 el.style.gridArea=(y+1)+' / '+(x+1)+' / span '+h+' / span '+w
 el.style.setProperty('--spanX',w)
 el.style.setProperty('--spanY',h)
}
function fitsLine(i,j,n){
 if(j<0||j+n>screenSlots(i))return false
 const [x,y]=slotAt(i,j)
 for(let k=0;k<n;k++){
  const [u,v,w,h]=slotAt(i,j+k)
  if(u!==x+k||v!==y||w!==1||h!==1)return false
 }
 return true
}
function setGeometry(){
 const m=tablet(),style=document.body.style
 document.body.classList.toggle('tablet',!!m)
 for(const key of ['cols','rows','fc','fr'])style.setProperty('--'+key,m?.[key]||4)
 updateOrientation()
 $('rotatePad').hidden=!m
 $('limit').replaceChildren()
 for(let i=1;i<=(gridColumns()*gridRows());i++)$('limit').add(new Option(i,i))
 $('systemDock').hidden=!!m
 requestAnimationFrame(fitPhone)
}
const compactGroups=[...new Set(Object.values(compactLabels))]
const customKeys=()=>data.groups.filter(c=>c.startsWith('custom:'))
const groups=()=>categoryMode==='compact'?[...compactGroups,...customKeys()]:data.groups
const groupFor=k=>categoryMode==='compact'?(compactLabels[app(k).cat]??app(k).cat):app(k).cat
const app=k=>typeof k==='string'?widgetView(k):{name:k.name,kind:'folder',fixed:true,children:k.members.map(m=>data.items[m].name)}
const ids=()=>Object.keys(data.items).filter(k=>app(k).canDock&&!plan[0].includes(k)&&!parked.has(k))
let focused=null,allReviews=false
const changed=()=>Object.keys(scenePlan?.widgetCuts||{}).length+Array.from({length:Math.max(plan.length,data.pages.length)},(_,i)=>{let a=plan[i]||[],b=data.pages[i]||[];return Math.max(a.length,b.length)-a.filter((k,j)=>k===b[j]).length}).reduce((a,b)=>a+b,0)
function note(t,bad=false){$('note').textContent=t;$('note').className=bad?'error':''}
async function call(title,method,...args){
 $('msg').textContent=title;$('busy').hidden=false
 try{let r=await window.pywebview.api[method](...args);if(!r.ok){if(r.issue)explainConnection(r.issue,r.detail);throw Error(r.error)}return r.data}
 catch(e){note(e.message,true);return null}finally{$('busy').hidden=true}
}
function reset(){pageLocks.clear();resetShelf();closeFolder();focused=null;pending=false;closePicker();scenePlan=null;plan=clone(data.pages);page=1;selected=null;swap=null;original=false;render()}
let frequencyState='',frequencyError=''
const channelPicker=$('channel')
let explicitTransport=false,disconnected=false,scanning=false,chosenChannel=channelPicker.value
function wrongDevice(){return !!data&&data.channel!=='demo'&&(disconnected||(data.selection||data.channel)!==channelPicker.value)}
function addDevice(value,name){
 const [kind,key,family]=value.split(':')
 const suffix=kind==='USB'?'USB':'Wi-Fi'
 const option=new Option((name||family)+' · '+suffix,value)
 option.dataset.device=name||family
 channelPicker.insertBefore(option,channelPicker.querySelector(':not([data-device])'))
 return option
}
function selectDevice(value,name){
 if(!Array.from(channelPicker.options).some(o=>o.value===value))addDevice(value,name)
 channelPicker.value=chosenChannel=value
 channelPicker.title=channelPicker.selectedOptions[0].text
 const named=!!channelPicker.selectedOptions[0].dataset.device
 channelPicker.classList.toggle('named',named)
 if(named){
  explicitTransport=false
  const ctx=document.createElement('canvas').getContext('2d')
  const css=getComputedStyle(channelPicker)
  ctx.font=css.fontWeight+' '+css.fontSize+' '+css.fontFamily
  channelPicker.style.width=Math.ceil(ctx.measureText(channelPicker.title).width+parseFloat(css.paddingLeft)+parseFloat(css.paddingRight)+8)+'px'
 }else channelPicker.style.removeProperty('width')
}
async function refreshDevices(){
 const api=window.pywebview?.api
 if(!api?.device_choices||scanning)return
 scanning=true
 try{
  const snapshot=data
  const list=await api.device_choices()
  if(snapshot!==data||!Array.isArray(list))return
  if(data?.selection&&!list.some(o=>o.value===data.selection))disconnected=true
  const old=channelPicker.value
  for(const o of [...channelPicker.options])if(o.dataset.device)o.remove()
  for(const entry of list){
   const [kind,key]=entry.value.split(':')
   const others=list.filter(o=>o.name===entry.name).map(o=>o.value.split(':')[1]).filter(k=>k!==key)
   let length=6
   while(length<key.length&&others.some(k=>k.slice(0,length)===key.slice(0,length)))length++
   addDevice(entry.value,entry.name+(others.length?' · '+key.slice(0,length):''))
  }
  const keep=list.some(o=>o.value===old)||old==='demo'||explicitTransport&&['USB','Network'].includes(old)
  selectDevice(keep?old:list[0]?.value||'Network')
  if(data){
   render()
   if(wrongDevice())note(t('请读取当前设备'))
  }
 }catch{}finally{scanning=false}
}
window.addEventListener('focus',()=>{
 if(data&&!data.recovery&&$('busy').hidden&&!document.querySelector('dialog[open]'))refreshDevices()
})
channelPicker.onchange=()=>{
 if(channelPicker.value==='refresh'){channelPicker.value=chosenChannel;refreshDevices();return}
 explicitTransport=['USB','Network'].includes(channelPicker.value)
 selectDevice(channelPicker.value)
 if(data){render();if(wrongDevice())note(t('请读取当前设备'))}
}
function refreshStatus(){
 const option=Array.from(channelPicker.options).find(o=>o.value===data.selection)
 const name=option?.dataset.device||data.deviceName||(tablet()?'iPad':'iPhone')
 $('status').textContent=data.channel==='demo'?t('示例桌面 · 未连接'):name+' · '+(data.channel.startsWith('Network')?'Wi-Fi':'USB')
 $('status').title=$('status').textContent+(data.ios?' · '+(tablet()?'iPadOS ':'iOS ')+data.ios:'')
 if(tablet()){
  const sizes=new Set((original?data.pages:plan).slice(1).map((_,j)=>pageColumns(j+1)+'×'+pageRows(j+1)))
  $('status').textContent+=' · '+[...sizes].join(' / ')
 }
 const n=Object.keys(freq).length
 let message
 if(frequencyState==='denied')message=t('本机活动记录访问被拒绝')+' · '+t(n?'沿用上次估算':'未读取频率')
 else if(frequencyState==='failed')message=t(n?'沿用上次估算':'未读取频率')+(frequencyError?' · '+frequencyError:'')
 else if(n)message=t('近 28 天匹配 {0} 个应用，含 {1} 个常用 · 同步来源仅供参考',n,[...fav].filter(k=>freq[k]).length)
 else message=t(Object.keys(data.settings||{}).length?'已恢复标记和设置 · 本次未读取频率':'首屏和常用可在图标详情里指定。')
 $('freqHint').textContent=message
 $('tabletHint').hidden=!tablet()
 if(tablet())$('tabletHint').textContent=t('小组件按设备网格预览，空位可拖入图标。')
}
async function show(d){
 if(!d)return
 disconnected=false
 if(d.selection){
  const selected=Array.from(channelPicker.options).find(o=>o.value===d.selection)
  if(selected&&d.deviceName&&!selected.dataset.device.startsWith(d.deviceName+' · ')){
   selected.dataset.device=d.deviceName
   selected.textContent=d.deviceName+' · '+(d.channel.startsWith('Network')?'Wi-Fi':'USB')
  }
  selectDevice(d.selection,d.deviceName)
 }
 if(!d.tablet)padLandscape=false
 $('backupLabel').value='';clearHistory();allReviews=false;data=d;setGeometry();translateItems();initSettings();if(!viewChosen)multi=d.channel!=="demo"&&d.pages.length>2;pics={};tones={};freq={};openGroup='';$('ver').textContent='v'+d.version
 frequencyState=frequencyError=''
 $('freqHelp').hidden=true
 reset()
 if(d.channel!=='demo'){
  let photos=await call(t('正在读取应用图标…'),'pictures',d.token)
  if(photos){pics=photos.icons;tones=photos.tones;render();note(t('已读取 {0} 页 · {1} 张图标',plan.length-1,Object.keys(pics).length))}
  if(d.preview){
   scenePlan=d.preview;plan=scenePlan.pages;translateLayout(plan,parkedFolders);multi=true;render()
   note(t('已恢复手动预览，尚未写入手机'))
  }else if(d.previewUnavailable)note(t('预览与读取的布局不匹配，已显示当前桌面'),true)
  if(d.libraryError&&!connectionBox.open)explainConnection('library')
 }else if(d.recovery)explainConnection('storage')
 else note(t('首次连接请用 USB，解锁并信任电脑。无线设置见「连接帮助」。'))
}
// Use the same sample swatches for drawing and local color analysis.
function tileColor(k){
 const base=colors[groups().indexOf(groupFor(k))]||'#68938b'
 if(data.channel!=='demo')return base
 const shade=Number(k.split('-').pop())%3
 if(shade!==0&&shade!==2)return base
 return '#'+base.slice(1).match(/../g).map(hex=>{
  const v=parseInt(hex,16)
  return Math.round(shade===0?v*.48+255*.52:v*.49).toString(16).padStart(2,'0')
 }).join('')
}
function art(k){
 if(k.members)return '<div class="art mini">'+k.members.slice(0,9).map(m=>art(m)).join('')+'</div>'
 let a=app(k)
 if(a.thumbs?.length){
  let icons=a.thumbs.map((ref,n)=>'<span class="art">'+(pics[ref]?'<img draggable="false" src="'+pics[ref]+'">':esc(a.children[n].slice(0,1)))+'</span>').join('')
  if(a.kind==='folder')return '<div class="art mini">'+icons+'</div>'
  return '<div class="art stack"><div>'+icons+'</div><small>'+esc(a.children.slice(0,3).map(v=>t(v)).join(' · '))+'</small></div>'
 }
 let s=a.kind==='widget'?t('小组件'):a.kind==='folder'?'⠿':a.name.slice(0,1)
 return '<div class="art" style="background-color:' +tileColor(k)+'">'+(pics[k]?'<img draggable="false" src="'+pics[k]+'">':esc(s))+'</div>'
}
function choose(i,j,focus=null){
 focused=focus
 let k=plan[i][j]
 if(swap&&locked(i,k)){note(t('请选择普通应用，或取消交换'),true);return}
 if(swap&& !locked(i,k)){
  let [p,n]=swap
  if(pageLocks.has(p)){swap=null;note(t('请先解锁此屏'),true);return}
  if(scenePlan?.keep&&(p===1||i===1))scenePlan.keep=false
  ;[plan[p][n],plan[i][j]]=[k,plan[p][n]]
  note(t('已交换两个图标，可继续调整或重置'));swap=null
 }
 closePicker();if(i)page=i
 selected=[i,j];render()
}
function tiles(node,i){
 node.innerHTML=''
 if(i){node.dataset.page=i;node.style.setProperty('--cols',pageColumns(i));node.style.setProperty('--rows',pageRows(i))}
 else {
  node.dataset.dock='1'
  const count=(original?data.pages:plan)[0].length
  node.style.setProperty('--dockCount',Math.max(4,Math.min(dockLimit(),count+(original?0:1))))
 }
 ;visiblePages()[i].forEach((k,j)=>{
  let a=app(k),e=document.createElement('div')
  e.className='tile '+a.kind+(!original&&selected?.[0]===i&&selected[1]===j?' selected':'')
  if(a.kind==='widget'&&['medium','large'].includes(a.size))e.classList.add(a.size)
  if(i)gridPosition(e,pageSlots(i)?.[j])
  e.title=a.name;e.innerHTML=art(k)+'<span class="label">'+esc(a.name)+'</span>'+(i&&draft.pins.includes(k)?'<span class="badge pinned">'+esc(t('首屏'))+'</span>':i&&fav.has(k)?'<span class="badge">★</span>':'')
  if(k.manualHide){
   e.dataset.manualHide='1'
   e.title=k.name+' · '+k.members.map(id=>app(id).name).join(appSeparator())
   e.onclick=()=>{shelfOpen=true;syncWorkspace();note(t('写入后请在设备上打开「需手动隐藏」，逐个选择「从主屏幕移除」。'))}
   node.append(e);return
  }
  const members=membersOf(k)
  e.onclick=()=>{
   if(e.dataset.dragged)return
   if(a.kind==='folder'){openFolder(i,j);return}
   if(original)return
   choose(i,j)
  }
  if(!original&&i&&a.widgetSpan){
   e.dataset.widget=i+','+j
   e.title=[a.name,...a.children.map((v,n)=>t(a.widgetTypes[n]||v))].join(' · ')
   bindDrag(e,k,{i,j,widget:true})
  }else if(!original&&a.canDock){
   e.dataset.appSlot=i+','+j
   e.dataset.slot=i+','+j
   bindDrag(e,k,{i,j})
  }else if(!original&&i&&members.length){
   e.dataset.folder=i+','+j
   if(pairStart(i,j)===j){
    e.classList.add('rowAnchor')
    e.title+=' · '+t('拖动夹子与右侧应用，打开夹子可更换右侧应用')
   }else if(rowStart(i,j)===j){
    e.classList.add('rowAnchor')
    e.title+=' · '+t('拖到图标上交换整行，拖到空白处移动整行')
   }else e.title+=' · '+t('拖到空白处移动，拖到图标上交换')
   bindDrag(e,k,{i,j,folder:true})
  }
  if(!original&&pageLocks.has(i)){
   e.title=a.name+' · '+t('请先解锁此屏')
   e.classList.remove('rowAnchor')
  }
  node.append(e)
 })
 if(!original&&!i)for(let n=plan[0].length;n<Math.min(dockLimit(),tablet()?plan[0].length+1:4);n++){
  const hole=document.createElement('span')
  hole.className='dockHole';hole.dataset.dock='1';hole.textContent='+'
  hole.title=t('拖动应用到此处加入底栏')
  node.append(hole)
 }
}
function categoryOptions(){
 const option=c=>'<option value="'+esc(c)+'">'+esc(t(c))+'</option>'
 if(categoryMode==='detailed')return data.groups.map(option).join('')
 const builtins=compactGroups.map(g=>'<optgroup label="'+esc(t(g))+'">'+data.groups.filter(c=>compactLabels[c]===g).map(option).join('')+'</optgroup>').join('')
 const extra=customKeys()
 return builtins+(extra.length?'<optgroup label="'+esc(t('自定义'))+'">'+extra.map(option).join('')+'</optgroup>':'')
}
function details(){
 let box=$('details')
 if(!selected){box.innerHTML='<p>'+esc(t('选择图标可修改分类、标记常用或交换位置。可拖入文件夹。点击文件夹可改名。拖左夹到其他屏移动整行，拖到另一组交换整行。底栏可拖到桌面空白处，拖回 ＋ 补入。单个应用、独立夹拖到其他屏空白处可移动，拖到图标上可交换。'))+'</p>';return}
 let k=focused??plan[selected[0]][selected[1]],a=app(k)
 const keptHome=scenePlan?.keep&&selected[0]===1&&!a.fixed
 box.innerHTML='<div class="card">'+art(k)+'<div>'+esc(a.name)+'<small>'+(a.canDock&&selected[0]===0?t('底栏可调整'):keptHome?t('已选择保留首屏'):membersOf(k).length&&!keptHome?t('拖到空白处移动或拖到图标上交换'):locked(selected[0],k)?t('本次排版固定'):freq[k]?t('28 天前台估算 · {0} 次',freq[k]):t('普通应用'))+'</small></div></div>'
 if(a.widgetSpan){
  const [w,h]=a.widgetSpan
  box.querySelector('small').textContent=w+' × '+h+' · '+(pageLocks.has(selected[0])?t('请先解锁此屏'):t('拖到空白处移动或拖到图标上交换'))
  a.children.forEach((name,n)=>{
   const row=document.createElement('div'),pic=pics[a.thumbs[n]]
   row.className='widgetMember'
   if(pic){const img=document.createElement('img');img.src=pic;row.append(img)}
   row.append(t(name)+(a.widgetTypes[n]?' · '+t(a.widgetTypes[n]):''))
   if(a.children.length>1&&!pageLocks.has(selected[0])){
    const remove=document.createElement('button')
    remove.className='cutWidget';remove.textContent='−';remove.title=t('移出堆栈')+' · '+t(name)
    remove.setAttribute('aria-label',remove.title)
    remove.onclick=()=>editWidget(k,'cut',n)
    row.append(remove)
   }
   box.append(row)
  })
  if(selected[0]&&!pageLocks.has(selected[0])){
   for(const [action,label] of [['park','移入回收区'],['delete',a.children.length>1?'删除堆栈':'删除组件']]){
    if(action==='delete'&&a.storedWidget)continue
    const button=document.createElement('button')
    button.id=action+'Widget';button.className='wide';button.textContent=t(label)
    button.onclick=()=>editWidget(k,action)
    box.append(button)
   }
   const help=document.createElement('p')
   help.textContent=t('回收区保留配置。删除只移除桌面组件，不卸载应用。')
   box.append(help)
  }
  return
 }
 if(a.canDock&&selected[0]===0){
  box.innerHTML+='<p>'+esc(t('拖到桌面空白处移出底栏，拖到应用上互换，拖回 ＋ 补入底栏。所有屏幕共用同一底栏。'))+'</p>'
  return
 }
 if(a.fixed){
  const keys=membersOf(k)
  if(keys.length){
   showFolderRule(box,k,keys)
   const tip=document.createElement('p');tip.textContent=t('点击夹内应用可修改分类和标记')
   box.append(tip)
   for(const m of keys)chip(box,m)
  }else box.innerHTML+='<p>'+esc(a.children?.join(' · ')||t('此位置受保护'))+'</p>'
  return
 }
 if(keptHome){
  box.innerHTML+='<button class="wide" id="reflowHome">'+esc(t('改为自定义首屏并重新预览'))+'</button><p>'+esc(t('会从原布局重新排列，覆盖预览中的手动交换。'))+'</p>'
 }
 const movable=!focused&&!locked(selected[0],k)
 box.innerHTML+='<p>'+(categoryMode==='compact'?esc(t(groupFor(k)))+' · ':'')+esc(t(a.source))+(a.review?' · '+t('待确认'):'')+(data.channel==='demo'?' · '+t('示例不保存'):' · '+t('修改自动记住'))+'</p>'+
 '<select id="cat" class="wide">'+categoryOptions()+'</select>'+
 (a.review?'<button class="wide" id="accept">'+esc(t('确认并记住此分类'))+'</button>':'')+
 (a.source==='手动指定'?'<button class="wide" id="forget">'+esc(t('恢复自动分类'))+'</button>':a.canLookup?'<button class="wide" id="lookup">'+esc(t('联网补充商店介绍'))+'</button>':'')+
 '<div class="row marks"><button id="pin" aria-pressed="'+draft.pins.includes(k)+'">'+esc(t('⌂ 首屏'))+'</button>'+
 '<button id="fav" aria-pressed="'+fav.has(k)+'">'+esc(t('★ 常用'))+'</button></div>'+
 (movable?'<button class="wide" id="swap">'+esc(t('交换位置'))+'</button>':'')
 async function update(method,...args){
  const items=await call(t('正在更新分类…'),method,data.token,k,...args)
  if(!items){render();return}
  data.items=items;translateItems()
  if(method==='remember'&&a.sceneCat!==app(k).sceneCat){
   // A new classification takes precedence over earlier page overrides.
   for(const s of draft.scenes){
    s.keys=s.keys.filter(id=>id!==k)
    if(s.excluded)s.excluded=s.excluded.filter(id=>id!==k)
   }
  }
  dirty();render()
  note((method==='supplement'?t('已核对商店介绍'):args[0]===null?t('已恢复自动分类'):data.channel==='demo'?t('示例分类仅本次有效'):t('已在本机记住分类'))+' · '+t('生成预览后更新排列'))
 }
 if(keptHome)$('reflowHome').onclick=()=>{
  if(mode===2)mode=0
  $('home').value='auto';dirty();render();generate()
 }
 $('cat').value=a.cat;$('cat').onchange=e=>update('remember',e.target.value)
 if($('accept'))$('accept').onclick=()=>update('remember',a.cat)
 if($('forget'))$('forget').onclick=()=>update('remember',null)
 if($('lookup'))$('lookup').onclick=()=>update('supplement')
 function mark(home){
  const active=home?draft.pins.includes(k):fav.has(k)
  draft.pins=draft.pins.filter(id=>id!==k);fav.delete(k)
  if(!active){
   if(home){
    for(const scene of draft.scenes)scene.keys=scene.keys.filter(id=>id!==k)
    draft.pins.push(k)
   }
   else fav.add(k)
   if(home||k.startsWith('1-'))$('home').value='auto'
   if(mode===2||mode===3)mode=1
  }
  dirty();render()
  note((active?t('已取消标记'):home?t('已指定首屏'):t('已标记为常用'))+' · '+t('生成预览后生效'))
 }
 $('pin').onclick=()=>mark(true)
 $('fav').onclick=()=>mark(false)
 if(movable)$('swap').onclick=()=>{swap=swap?null:selected;render();note(swap?t('请选择另一个普通图标，可翻页'):t('已取消交换'))}
}
function chip(box,k){
 const button=document.createElement('button');button.className='chip';button.textContent=(draft.pins.includes(k)?'⌂ ':fav.has(k)?'★ ':'')+app(k).name
 if(app(k).source==='未识别'){button.dataset.unknown='1';button.textContent='? '+app(k).name}
 button.title=t(app(k).cat)+' · '+t(app(k).source)
 button.onclick=()=>{
  original=false;swap=null
  for(let i=1;i<plan.length;i++){
   let j=plan[i].findIndex(x=>x===k||x.members?.includes(k)||app(k).parent===x)
   if(j>=0){page=i;choose(i,j,plan[i][j]===k?null:k);$('inspector').parentElement.scrollTop=0;break}
  }
 }
 box.append(button)
}
for(const button of $('categoryMode').children)button.onclick=()=>{
 if(categoryMode===button.dataset.mode)return
 categoryMode=button.dataset.mode
 openGroup='';dirty();render()
}
const needsStore=k=>app(k).canComplete&&(app(k).review||app(k).source==='未识别')
function renderStore(demo,queue){
 const toggle=$('autoStore'),status=$('autoStoreStatus'),r=data.storeReport
 toggle.hidden=demo
 toggle.setAttribute('aria-checked',String(data.storeAuto===true))
 $('completeStore').hidden=demo||data.storeAuto===true||!queue.some(needsStore)
 const summary=r?.matched?t('自动补全 {0} 款',r.matched):r&&!r.offline?t('暂未匹配，已保留原分类'):''
 const warning=data.storeWarning?t(data.storeWarning):r?.offline?t('商店连接失败，请稍后再试'):r?.cacheError?t('分类缓存未保存'):''
 status.textContent=[summary,warning].filter(Boolean).join(' · ')
 status.hidden=demo||!status.textContent
 status.classList.toggle('error',!!warning)
}
$('autoStore').onclick=async()=>{
 const enable=!data.storeAuto
 const r=await call(enable?t('正在查询 App Store…'):t('正在更新分类…'),'set_store_auto',data.token,enable)
 if(!r)return
 data.storeAuto=r.storeAuto;data.storeReport=r.storeReport;data.storeWarning=''
 if(r.storeReport?.matched){
  data.items=r.items;translateItems();pending=true
 }
 render()
 const message=enable&&!r.storeAuto?t('操作已取消'):r.storeAuto?t('已开启 App Store 自动补全'):t('已关闭 App Store 自动补全')
 note(message+(r.storeReport?.matched?' · '+t('生成预览后更新排列'):''))
}
$('completeStore').onclick=async()=>{
 const r=await call(t('正在查询 App Store…'),'complete_store',data.token,ids().filter(needsStore))
 if(!r)return
 if(r.matched){
  data.items=r.items;translateItems();dirty();render()
 }
 const message=t('已从商店补全 {0} 款，保留原分类 {1} 款',r.matched,r.kept)
 note([message,r.offline?t('商店连接失败，请稍后再试'):'',r.cacheError?t('分类缓存未保存'):'',r.matched?t('生成预览后更新排列'):''].filter(Boolean).join(' · '),r.offline||r.cacheError)
}
function render(){
 for(const button of $('categoryMode').children){
  const active=button.dataset.mode===categoryMode
  button.classList.toggle('active',active)
  button.setAttribute('aria-pressed',String(active))
 }
 refreshStatus()
 let demo=data.channel==='demo'
 $('modes').innerHTML=['分区整理','常用优先','保留页面','色彩渐变'].map((n,i)=>'<button class="'+(mode===i?'active':'')+'">'+esc(t(n))+'</button>').join('')
 Array.from($('modes').children).forEach((e,i)=>e.onclick=()=>{mode=i;dirty();render()})
 refreshSettings()
 $('changes').textContent=original?t('原始布局'):t('{0} 个位置变化',changed())
 $('compare').textContent=original?t('返回预览'):t('查看原图')
 $('apply').textContent=t('写入 iPhone').replace('iPhone',tablet()?'iPad':'iPhone')
 $('apply').disabled=demo||wrongDevice()||original||pending||!!bundle.members.length||!changed()
 $('systemDock').disabled=original
 $('readDock').disabled=original||JSON.stringify(plan[0])===JSON.stringify(data.pages[0])
 $('reset').disabled=!changed()&&!swap&&!bundle.members.length&&!pageLocks.size
 $('freq').hidden=!data.mac
 $('freq').disabled=demo||!data.mac
 $('backupLabel').disabled=$('save').disabled=demo||wrongDevice()
 $('history').disabled=demo||wrongDevice()
 $('history').textContent=t('预览与管理')+' · '+data.backups.length
 const length=visiblePages().length
 page=Math.min(page,length-1)
 $('screenCount').textContent=t('{0} 屏',scenePlan?(data.pages.length-1)+' → '+(length-1):data.pages.length-1)
 $('prev').disabled=page===1;$('next').disabled=page===length-1
 $('pos').textContent=t('第 {0} 屏',page+' / '+(length-1))+subtitle(page)
 drawPages();details();renderFolder();syncWorkspace()
 const all=ids(),unknown=all.filter(k=>app(k).source==='未识别'),review=all.filter(k=>app(k).review)
 $('total').textContent=t('{0} 个应用',all.length)
 $('stats').textContent=t('已分类 {0} · 待确认 {1} · 未识别 {2}',all.length-unknown.length-review.length,review.length,unknown.length)
 $('review').replaceChildren()
 if(data.storeError)$('review').textContent=t('商店资料读取失败，已使用本地规则。')
 const queue=[...unknown,...review]
 renderStore(demo,queue)
 for(const k of queue.slice(0,allReviews?queue.length:8))chip($('review'),k)
 if(queue.length>8){
  const b=document.createElement('button');b.className='chip'
  b.textContent=allReviews?t('收起'):t('展开其余 {0} 项',queue.length-8)
  b.onclick=()=>{allReviews=!allReviews;render()};$('review').append(b)
 }
 let box=$('groups');box.innerHTML=''
 groups().forEach((c,i)=>{
  let list=all.filter(k=>groupFor(k)===c);if(!list.length&&!systemCategories.includes(c))return
  let b=document.createElement('button');b.className='group';b.innerHTML='<i style="background:'+colors[i%colors.length]+'"></i>'+esc(t(c))+'<span>'+list.length+'</span>';b.onclick=()=>{openGroup=openGroup===c?'':c;render()};box.append(b)
  if(c===openGroup)list.forEach(k=>chip(box,k))
 })
}
$('next').onclick=()=>{page++;render()};$('prev').onclick=()=>{page--;render()}
$('reset').onclick=()=>{reset();note(t('已重置排列，保留本次常用和分类设置'))}
$('generate').onclick=generate
$('compare').onclick=()=>{original=!original;selected=swap=null;render()}
$('channel').addEventListener('change',()=>{if(data)render()})
$('load').onclick=async()=>{
 const channel=$('channel').value
 if(channel!=='demo' && data?.recovery)return explainConnection('storage')
 if(channel!=='demo' && !await prepareService())return
 await saving
 if(channel!==$('channel').value)return
 const next=await call(t('正在读取布局并核对分类…'),'load',channel,true)
 if(!next||channel!==channelPicker.value){disconnected=true;if(data)render();return}
 await show(next)
}
$('freqHelp').onclick=()=>$('freqDialog').showModal()
$('freqSkip').onclick=()=>$('freqDialog').close()
$('freqSettings').onclick=async()=>{
 $('freqDialog').close()
 if(await call(t('正在打开系统设置…'),'open_frequency_settings'))note(t('请在系统设置中确认授权，保留手动调整后再重启 AoSorter。'))
}
$('freq').onclick=async()=>{
 const r=await call(t('正在估算使用频率…'),'frequency',data.token)
 if(!r){
  frequencyState='failed';frequencyError=$('note').textContent;refreshStatus()
  return
 }
 if(r.permissionRequired){
  frequencyState='denied';refreshStatus()
  $('freqHelp').hidden=false
  $('freqDialog').showModal()
  return
 }
 $('freqHelp').hidden=true
 frequencyState='';freq=r
 mode=1;dirty();render()
 note(t('读取完成 · 生成预览后按新估算排序'))
}
$('save').onclick=async()=>{let r=await call(t('校验备份…'),'backup',data.token,$('backupLabel').value);if(r){$('backupLabel').value='';data.backups=r;render();note(t('已备份读取时的原布局'))}}
async function write(restore){
 if(data.channel==='demo')return false
 if(wrongDevice()){note(t('请读取当前设备'),true);return false}
 if(!restore&&bundle.members.length){note(t('请先将左下角的新文件夹拖到桌面'),true);return false}
 const token=data.token
 await saving
 if(wrongDevice()||token!==data.token)return false
 const r=await call(t('请确认操作，保持设备解锁…'),'apply',data.token,restore?null:writePlan(),restore)
 if(!r)return false
 if(restore)$('archive').close()
 await show(r)
 note(r.cleanupWarning?t(r.cleanupWarning):t('已核对布局，写入前后两份备份均已保存'),!!r.cleanupWarning)
 return true
}
$('apply').onclick=()=>write(null)
window.addEventListener('pywebviewready',async()=>{
 await show(await call(t('载入示例…'),'load','demo'))
 if(document.querySelector('.tile')){
  window.pywebview.api.window_ready?.()
  if(!data?.recovery&&await prepareService())refreshDevices()
 }
},{once:true})

// Size the frame from the available stage, independently of its contained grid.
const stage=document.querySelector('.stage')
function fitPhone(){
 const h=Math.floor(Math.min(stage.clientHeight-40,stage.clientWidth/frameRatio(),770))
 if(h>0){
  $('phone').style.width=Math.round(h*frameRatio())+'px'
  $('phone').style.height=h+'px'
 }
}
new ResizeObserver(fitPhone).observe(stage)
fitPhone()

let drag=null
function cancelDrag(){
 if(!drag)return
 document.body.classList.remove('shelfDrag');document.body.classList.remove('draggingRow');clearRowHighlight();$('folderLayer').classList.remove('outside');drag.line?.remove();drag.ghost?.remove();drag.source.classList.remove('moving');drag.target?.classList.remove('over');drag=null
}
window.addEventListener('blur',cancelDrag)
const overview=$('overview')
function switchView(value){
 multi=value;viewChosen=true;render()
}
function updateOrientation(){
 document.body.classList.toggle('landscape',landscape())
 document.body.style.setProperty('--rows',gridRows())
 document.body.style.setProperty('--cols',gridColumns())
}
$('rotatePad').onclick=()=>{
 if(!tablet()||!$('busy').hidden)return
 padLandscape=!padLandscape
 updateOrientation()
 render()
}
$('one').onclick=()=>switchView(false)
$('many').onclick=()=>{showAllScreens=false;switchView(true)}
$('allScreens').onclick=()=>{showAllScreens=true;switchView(true)}
function scrollOverview(dir){
 const cards=overview.children,count=cards.length
 const step=cards[1].offsetLeft-cards[0].offsetLeft
 if(!step)return
 const start=Math.round(overview.scrollLeft/step)
 const next=Math.max(0,Math.min(count-4,start+dir))
 overview.scrollLeft=next*step
 if(next===start)return
 // Preserve the active column without rebuilding the cards under the pointer.
 cards[page-1]?.classList.remove('current')
 page=Math.max(next+1,Math.min(next+4,page+next-start))
 cards[page-1].classList.add('current')
 $('prev').disabled=page===1;$('next').disabled=page===count
 $('pos').textContent=t('第 {0} 屏',page+' / '+count)+subtitle(page)
}
function fitOverview(){
 if(!multi||!overview.clientWidth||!overview.children.length)return
 const count=overview.children.length
 const room=overview.clientWidth-20,height=overview.clientHeight
 const all=overview.classList.contains('allScreens')
 const oldWidth=parseInt(overview.style.getPropertyValue('--width'))
 const first=oldWidth?Math.round(overview.scrollLeft/(oldWidth+16)):0
 let columns=Math.min(4,count)
 let w=Math.min(342,Math.floor((height-100)*frameRatio()),Math.floor((room-16*(columns-1))/columns))
 if(all){
  // Choose the largest uniform scale that fits every row and its controls.
  w=0
  for(let c=1;c<=count;c++){
   const rows=Math.ceil(count/c)
   const size=Math.floor(Math.min((room-12*(c-1))/c,((height-12*(rows-1))/rows-66)*frameRatio(),342))
   if(size>w){columns=c;w=size}
  }
  overview.style.setProperty('--columns',columns)
 }
 w=Math.max(44,w)
 overview.style.setProperty('--width',w+'px')
 overview.style.setProperty('--height',Math.round(w/frameRatio())+'px')
 if(all){overview.scrollLeft=overview.scrollTop=0;return}
 overview.scrollLeft=Math.max(0,page-columns,Math.min(first,page-1,count-columns))*(w+16)
}
function drawPages(){
 const rotate=$('rotatePad')
 rotate.title=t(landscape()?'切换到竖屏':'切换到横屏')
 rotate.setAttribute('aria-label',rotate.title)
 rotate.setAttribute('aria-pressed',String(landscape()))
 document.body.classList.toggle('multi',multi)
 const count=visiblePages().length-1
 const all=showAllScreens&&count>4
 overview.classList.toggle('allScreens',all||landscape()&&count>=3&&count<=4)
 $('allScreens').hidden=count<=4
 $('many').textContent=count>4?t('四屏并排'):t('多屏并排')
 $('many').title=count>4?t('滚动鼠标滚轮，前后移动一屏'):''
 for(let id of ['one','many','allScreens']){
  let active=id===(multi?(all?'allScreens':'many'):'one')
  $(id).classList.toggle('active',active)
  $(id).setAttribute('aria-pressed',String(active))
 }
 stage.querySelector('.lockControl')?.remove()
 stage.hidden=multi;overview.hidden=!multi
 let pages=visiblePages()
 let dots=i=>pages.slice(1).map((_,n)=>n+1===i?'<b>●</b>':'●').join('')
 if(!multi){
  overview.replaceChildren()
  stage.append(lockControl(page))
  $('dots').innerHTML=dots(page)
  $('phone').dataset.page=page;tiles($('grid'),page);tiles($('dock'),0);fitPhone()
  return
 }
 $('grid').replaceChildren();$('dock').replaceChildren()
 const frames=document.createDocumentFragment()
 for(let i=1;i<pages.length;i++){
  const card=document.createElement('div')
  card.dataset.page=i
  card.className='screen'+(i===page?' current':'')
  const title=document.createElement('button')
  title.textContent=t('第 {0} 屏',i)+subtitle(i)
  title.title=t('单屏查看第 {0} 屏',i)
  if(!original&&i<plan.length)bindPageTab(title,i)
  title.onclick=e=>{if(e.detail&&title.dataset.dragged)return;page=i;switchView(false)}
  const frame=$('phone').cloneNode(true)
  frame.dataset.page=i;frame.removeAttribute('id');frame.removeAttribute('style')
  frame.querySelectorAll('[id]').forEach(el=>el.removeAttribute('id'))
  tiles(frame.querySelector('.grid'),i);tiles(frame.querySelector('.dock'),0)
  frame.querySelector('.dots').innerHTML=dots(i)
  card.append(title,frame,lockControl(i));frames.append(card)
 }
 const offset=overview.scrollLeft
 overview.replaceChildren(frames)
 overview.scrollLeft=offset
 fitOverview()
}
new ResizeObserver(fitOverview).observe(overview)

// Keep a click for single-page viewing. Only a deliberate drag swaps pages.
function bindPageTab(tab,i){
 const hint=i===1?t('首屏固定，不能交换'):t('拖到其他页签交换整页')
 tab.title+=' · '+hint
 tab.classList.add('pageTab')
 tab.onpointerdown=e=>{
  if(e.button!==0||!e.isPrimary||drag)return
  delete tab.dataset.dragged
  drag={source:tab,id:e.pointerId,x:e.clientX,y:e.clientY}
  tab.setPointerCapture(e.pointerId)
 }
 const locate=e=>{
  const target=document.elementFromPoint(e.clientX,e.clientY)?.closest('.pageTab')
  const j=Number(target?.parentElement.dataset.page)
  const frozen=pageLocks.has(i)||pageLocks.has(j)
  const locked=frozen||i===1||j===1
  const valid=!locked&&j&&j!==i
  const message=frozen?t('请先解锁此屏'):locked?t('首屏固定，不能交换'):valid?t('松开交换第 {0} 屏与第 {1} 屏',i,j):hint
  return {j:valid?j:0,target,locked,message}
 }
 function update(e){
  if(!drag||drag.source!==tab||drag.id!==e.pointerId)return
  if(!drag.ghost){
   if(Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<5)return
   tab.dataset.dragged='1'
   drag.ghost=document.createElement('div')
   drag.ghost.className='pageHint'
   document.body.append(drag.ghost)
  }
  const box=overview.getBoundingClientRect()
  if(e.clientX>box.right-20)overview.scrollLeft+=18
  if(e.clientX<box.left+20)overview.scrollLeft-=18
  const hit=locate(e)
  drag.target?.classList.remove('over')
  drag.target=hit.j?hit.target:null
  drag.target?.classList.add('over')
  drag.ghost.textContent=hit.message
  drag.ghost.classList.toggle('blocked',hit.locked)
  drag.ghost.style.left=Math.max(165,Math.min(innerWidth-165,e.clientX))+'px'
  drag.ghost.style.top=(e.clientY+18)+'px'
  return hit
 }
 tab.onpointermove=update
 tab.onpointerup=async e=>{
  if(drag?.source!==tab)return
  const hit=update(e)
  cancelDrag()
  if(!hit)return
  const {j}=hit
  if(!j){if(hit.locked)note(hit.message);return}
  const next=clone(plan),names=scenePlan?.names.slice()||plan.map(()=>'')
  for(const list of [next,names])[list[i],list[j]]=[list[j],list[i]]
  if(!await commitFolderEdit(next,names))return
  page=j;render()
  note(t('已交换第 {0} 屏与第 {1} 屏',i,j)+previewSuffix())
 }
 tab.onlostpointercapture=tab.onpointercancel=()=>{if(drag?.source===tab)cancelDrag()}
}
