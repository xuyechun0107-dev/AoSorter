// Read-only archive view. Never replace the live plan, selection or picture map.
const archive=$('archive'), statusLine=$('archiveStatus')
const archiveStrip=$('archivePages')
function fitArchive(){
 const count=archiveStrip.childElementCount
 if(!archive.open||!count||!archiveStrip.clientHeight)return
 const ratio=frameRatio(),gap=parseFloat(getComputedStyle(archiveStrip).columnGap)
 const columns=Math.min(count,Math.max(1,Math.floor((archiveStrip.clientWidth+gap)/((landscape()?440:tablet()?255:186)+gap))))
 const width=Math.floor(Math.min((archiveStrip.clientHeight-6)*ratio,(archiveStrip.clientWidth+gap)/columns-gap))
 for(const card of archiveStrip.children){
  card.style.width=width+'px'
  card.style.height=Math.floor(width/ratio)+'px'
 }
}
new ResizeObserver(fitArchive).observe(archiveStrip)
archiveStrip.addEventListener('wheel',event=>{
 if(event.ctrlKey||event.shiftKey||Math.abs(event.deltaX)>=Math.abs(event.deltaY)||archiveStrip.scrollWidth<=archiveStrip.clientWidth)return
 event.preventDefault()
 archiveStrip.scrollLeft+=event.deltaY*(event.deltaMode===1?30:event.deltaMode===2?archiveStrip.clientWidth:1)
},{passive:false})
let previewName=null,archiveBusy=false,archiveLabels={},archiveSelection=null
function backupKind(name){
 if(name.includes('_auto_before_'))return '写入前'
 if(name.includes('_auto_after_'))return '写入后'
 return name.includes('_auto_')?'自动':name.includes('_manual_')?'手动':'历史'
}
function backupTitle(name){
 return name.slice(0,19).replace(/-(\d\d)-(\d\d)$/,':$1:$2')+' · '+t(backupKind(name))
}
async function archiveTask(fn){
 if(archiveBusy)return
 archiveBusy=true
 archive.inert=true
 try{await fn()}finally{archiveBusy=false;archive.inert=false}
}
archive.oncancel=e=>{if(archiveBusy)e.preventDefault()}
$('archiveClose').onclick=()=>archive.close()
function backupTile(k,view){
 const a=view.items[k],el=document.createElement('div')
 el.className='backupTile'
 const icon=(id,label)=>{
  const img=pics[view.refs[id]]
  return img?'<img src="'+esc(img)+'" alt="">':esc(label.slice(0,1))
 }
 if(a.kind==='widget')el.classList.add('archiveWidget',['medium','large'].includes(a.size)?a.size:'small')
 const folder=a.kind==='folder'
 const art=folder?a.thumbs.map((id,i)=>'<div class="art">'+icon(id,a.children[i])+'</div>').join(''):icon(k,a.name)
 el.innerHTML='<div class="art'+(folder?' mini':'')+'">'+art+'</div><span>'+esc(a.name)+'</span>'
 el.title=a.name;el.setAttribute('aria-label',a.name)
 if(a.children.length){
  el.tabIndex=0;el.setAttribute('role','button')
  el.onclick=()=>$('archiveChildren').textContent=a.name+' · '+a.children.join(appSeparator())
  el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();el.click()}}
 }
 return el
}
async function previewArchive(name){
 archiveSelection=name
 $('archiveNaming').hidden=!name
 $('archiveRename').textContent=t('保存名称')
 $('archiveLabel').value=archiveLabels[name]||''
 $('archiveRename').disabled=true
 previewName=null
 $('restore').disabled=true
 $('archivePages').replaceChildren()
 $('archiveChildren').textContent=''
 $('archiveDate').textContent=name?backupTitle(name):t('暂无备份')
 $('archiveInfo').textContent=''
 statusLine.textContent=name?t('正在校验备份…'):t('写入前和写入核对成功后各自动备份一份。')
 for(const b of $('archiveList').querySelectorAll('button'))b.classList.toggle('chosen',b.value===name)
 if(!name)return
 const v=await call(t('读取备份…'),'preview_backup',data.token,name)
 if(!v){statusLine.textContent=$('note').textContent;return}
 $('archiveInfo').textContent=(data.deviceName?data.deviceName+' · '+(data.channel.startsWith('Network')?'Wi-Fi':'USB'):(tablet()?'iPad':'iPhone'))+' · '+t('共 {0} 屏',v.pages.length-1)+' · '+(v.dockChanged?t('底栏将变化'):t('底栏未变化'))+' · '+t('点击文件夹查看成员')
 for(const [i,row] of v.pages.entries()){
  if(!i)continue
  const screen=document.createElement('div')
  screen.className='backupScreen'
  screen.innerHTML='<strong>'+esc(t('第 {0} 屏',i))+'</strong><div class="backupGrid"></div><div class="backupDock"></div>'
  const cols=pageColumns(i,v),rows=pageRows(i,v)
  screen.style.setProperty('--cols',cols)
  screen.style.setProperty('--rows',rows)
  screen.style.setProperty('--dockCount',Math.max(4,v.pages[0].length))
  screen.firstElementChild.textContent+=' · '+cols+' × '+rows
  row.forEach((k,j)=>{
   const el=backupTile(k,v)
   gridPosition(el,pageSlots(i,v)?.[j])
   screen.children[1].append(el)
  })
  for(const k of v.pages[0])screen.children[2].append(backupTile(k,v))
  $('archivePages').append(screen)
 }
 fitArchive()
 $('archivePages').scrollLeft=0
 statusLine.textContent=v.reason||v.notice||t('仅预览 · 恢复前将再次确认并自动备份当前布局')
 if(!v.reason){previewName=name;$('restore').disabled=false}
}
const checkedBackups=()=>Array.from($('archiveList').querySelectorAll('input:checked'),e=>e.value)
function updateSelection(){
 const n=checkedBackups().length
 $('archiveDelete').disabled=!n
 $('archiveDelete').textContent=n?t('删除 {0} 份',n):t('删除所选')
}
function labelRow(b){
 const name=b.value,label=archiveLabels[name]
 const title=(label?label+' · ':'')+backupTitle(name)
 b.title=title
 b.textContent=label||backupTitle(name)
 if(label){
  const detail=document.createElement('small')
  detail.textContent=backupTitle(name);b.append(detail)
 }
 b.previousElementSibling.setAttribute('aria-label',t('选择 {0}',title))
}
$('archiveLabel').oninput=()=>{
 $('archiveRename').textContent=t('保存名称')
 $('archiveRename').disabled=$('archiveLabel').value.trim()===(archiveLabels[archiveSelection]||'')
}
$('archiveNaming').onsubmit=e=>{
 e.preventDefault()
 if(!archiveSelection||$('archiveRename').disabled)return
 archiveTask(async()=>{
  const labels=await call(t('保存名称'),'rename_backup',data.token,archiveSelection,$('archiveLabel').value)
  if(!labels){statusLine.textContent=$('note').textContent;return}
  archiveLabels=labels
  $('archiveLabel').value=labels[archiveSelection]||''
  $('archiveRename').disabled=true
  labelRow($('archiveList').querySelector('.chosen'))
  updateOlder()
  $('archiveRename').textContent=t('已保存')
 })
}
const oldAuto=(name,i)=>i>0&&!archiveLabels[name]&&['自动','写入前','写入后'].includes(backupKind(name))
function updateOlder(){
 $('archiveOlder').disabled=!data.backups.some(oldAuto)
}
async function listArchive(names){
 data.backups=names
 $('history').textContent=t('预览与管理')+' · '+names.length
 $('archiveCount').textContent=t('本机 · {0} 份',names.length)
 $('archiveList').replaceChildren()
 for(const name of names){
  const row=document.createElement('div'),box=document.createElement('input'),b=document.createElement('button')
  box.type='checkbox';box.value=name;box.setAttribute('aria-label',t('选择 {0}',backupTitle(name)));box.onchange=updateSelection
  b.value=name;b.textContent=backupTitle(name)
  b.onclick=()=>archiveTask(()=>previewArchive(name))
  row.append(box,b);labelRow(b);$('archiveList').append(row)
 }
 updateOlder()
 updateSelection()
 await previewArchive(names[0])
}
$('history').onclick=()=>archiveTask(async()=>{
 const r=await call(t('获取备份列表…'),'backup_list',data.token)
 if(!r)return
 archiveLabels=r.labels||{}
 $('archiveLimit').value=r.limit
 $('archiveLimit').defaultLimit=r.limit
 archive.showModal()
 await listArchive(r.names)
})
$('archiveLimit').onchange=()=>archiveTask(async()=>{
 const el=$('archiveLimit')
 if(await call(t('保存保留设置…'),'backup_limit',data.token,Number(el.value))){
  el.defaultLimit=el.value
  statusLine.textContent=t('已保存')+' · '+(Number(el.value)?t('下次写入核对成功后保留最近 {0} 份自动备份',el.value):t('保留全部自动备份'))
 }else{el.value=el.defaultLimit;statusLine.textContent=$('note').textContent}
})
$('archiveOlder').onclick=()=>{
 $('archiveList').querySelectorAll('input').forEach((box,i)=>box.checked=oldAuto(box.value,i))
 updateSelection()
 statusLine.textContent=t('已跳过最新和已命名的备份，仅勾选旧的自动备份。')
}
$('archiveDelete').onclick=()=>archiveTask(async()=>{
 const names=await call(t('确认删除…'),'remove_backups',data.token,checkedBackups())
 if(names)await listArchive(names)
 else statusLine.textContent=$('note').textContent
})
$('restore').onclick=()=>archiveTask(async()=>{
 if(previewName&&!await write(previewName))statusLine.textContent=$('note').textContent
})
