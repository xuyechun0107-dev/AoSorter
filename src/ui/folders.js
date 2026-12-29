function previewSuffix(){return ' · '+t('仅修改预览')}
function appSeparator(){return ['zh','zh-Hant','ja'].includes(locale)?'、':', '}
let folderView=null
function membersOf(k){
 if(k?.members)return k.members
 if(!k||app(k)?.kind!=='folder')return []
 return Object.keys(data.items).filter(id=>app(id).parent===k)
}
function closeFolder(){
 folderView=null
 $('folderLayer').hidden=true
 $('folderGrid').replaceChildren()
}
function openFolder(i,j){
 swap=null
 folderView={i,j,index:0}
 if(original){renderFolder();return}
 $('inspector').parentElement.scrollTop=0
 choose(i,j)
}
document.addEventListener('pointerdown',e=>{
 if(folderView&&!$('folderPanel').contains(e.target))closeFolder()
},true)
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){cancelDrag();closeFolder()}
})
function turnFolderPage(index){
 if(!folderView||drag||index===folderView.index||index<0||index>=$('folderPages').childElementCount)return
 folderView.index=index
 renderFolder(true)
}
const desktopPaging={}
$('phone').closest('section').addEventListener('wheel',e=>{
 if(e.ctrlKey||e.metaKey||!data||!$('busy').hidden)return
 if(folderView?!$('folderPanel').contains(e.target):multi&&(showAllScreens||overview.children.length<=4))return
 e.preventDefault()
 e.stopPropagation()
 if(drag||(folderView&&$('folderPages').childElementCount<2))return
 const delta=Math.abs(e.deltaY)>=Math.abs(e.deltaX)?e.deltaY:e.deltaX
 if(!delta)return
 const now=performance.now(),dir=Math.sign(delta)
 const wheel=(folderView||desktopPaging).wheel??={dir,last:0,amount:0,until:0}
 if(dir!==wheel.dir||now-wheel.last>150){
  wheel.dir=dir;wheel.amount=wheel.until=0
 }
 wheel.last=now
 // Combine small trackpad events and damp the tail of a single swipe.
 if(now<wheel.until)return
 wheel.amount+=Math.abs(delta)
 if(!e.deltaMode&&wheel.amount<8)return
 wheel.amount=0
 wheel.until=now+220
 if(folderView)turnFolderPage(folderView.index+dir)
 else if(multi)scrollOverview(dir)
 else $(dir>0?'next':'prev').click()
},{passive:false})
function renderFolder(paging=false){
 if(!folderView)return
 const {i,j,index}=folderView
 const k=(original?data.pages:plan)[i]?.[j]
 if(!k||app(k).kind!=='folder'){closeFolder();return}
 const members=membersOf(k)
 const preview=original||!members.length
 const keys=members.length?members:app(k).children.map((_,n)=>k+':'+n)
 const editable=!preview&&i>0&&!pageLocks.has(i)
 $('folderLayer').hidden=false
 if(!paging)$('folderTitle').value=app(k).name
 $('folderTitle').readOnly=!editable
 $('renameFolder').hidden=!editable
 $('folderHelp').textContent=preview?t('此位置受保护'):editable?t('拖动换位 · 拖到夹外移出 · 点空白收起'):pageLocks.has(i)?t('请先解锁此屏'):t('首屏已保留 · 点空白收起')
 const grid=$('folderGrid')
 grid.replaceChildren()
 const sizes=tablet()&&typeof k==='string'&&app(k).pageSizes
 const offset=sizes?sizes.slice(0,index).reduce((a,b)=>a+b,0):index*folderSize()
 const total=sizes?sizes.length:Math.ceil(keys.length/folderSize())
 keys.slice(offset,offset+(sizes?sizes[index]:folderSize())).forEach((id,n)=>{
  const pos=offset+n,b=document.createElement('button')
  b.className='member'+(focused===id?' current':'')
  if(preview){
   b.disabled=true
   b.title=data.items[id]?.name||app(k).children[pos]
   b.innerHTML='<div class="art">'+(pics[id]?'<img draggable="false" src="'+pics[id]+'">':esc(b.title.slice(0,1)))+'</div><span>'+esc(b.title)+'</span>'
   grid.append(b)
   return
  }
  b.title=app(id).name;b.dataset.member=pos
  b.innerHTML=art(id)+'<span>'+esc(app(id).name)+'</span>'+(fav.has(id)?'<b>★</b>':draft.pins.includes(id)?'<b>'+esc(t('首屏'))+'</b>':'')
  b.onclick=()=>{if(!b.dataset.dragged)choose(i,j,id)}
  if(editable)bindDrag(b,id,{i,j,pos})
  grid.append(b)
 })
 const quick=$('quickSlots')
 quick.replaceChildren()
 if(editable&&[1,2,3,4,5].includes(k.directCount)){
  for(let n=1;n<=k.directCount;n++){
   const at=j+n,id=plan[i][at]
   if(!id||!app(id).canDock)break
   const b=document.createElement('button')
   b.textContent=t('替换 {0}',app(id).name)
   b.title=b.textContent
   b.disabled=!keys.includes(focused)
   b.onclick=async()=>{
    const pos=keys.indexOf(focused)
    if(pos<0)return
    const next=clone(plan)
    next[i][at]=focused
    next[i][j].members[pos]=id
    if(!await commitFolderEdit(next))return
    closeFolder();page=i;selected=[i,at];render()
    note(t('已更换桌面应用，常用标记不变 · 仅修改预览'))
   }
   quick.append(b)
  }
  if(quick.childElementCount)$('folderHelp').textContent=t('选中夹内应用，再点下方按钮替换桌面应用')
 }
 const pages=$('folderPages')
 pages.replaceChildren()
 if(total>1)for(let n=0;n<total;n++){
  const b=document.createElement('button')
  b.className=n===index?'current':''
  b.title=t('夹内第 {0} 页',n+1);b.dataset.folderPage=n
  b.onclick=()=>turnFolderPage(n)
  pages.append(b)
 }
}
function dropTarget(ev){
 const x=ev.clientX,y=ev.clientY
 if(folderView){
  const r=$('folderPanel').getBoundingClientRect()
  // After leaving, keep hit-testing the desktop until this drag ends.
  if(x<r.left||x>r.right||y<r.top||y>r.bottom)$('folderLayer').classList.add('outside')
 }
 return document.elementFromPoint(x,y)?.closest('[data-widget],[data-builder],[data-shelf],[data-member],[data-folder-page],[data-slot],[data-app-slot],[data-folder],[data-dock],[data-new-screen],[data-page],#folderPanel')
}
// Measure the rendered neighbours so zoom, scrolling and widgets don't
// change the width of the insertion zone or create gaps across rows.
function insertionGap(ev,src,dest){
 const grid=dest?.closest('.grid,.dock,#folderGrid')||(dest?.id==='folderPanel'?$('folderGrid'):null)
 if(!grid)return
 const inside=grid.id==='folderGrid',dock=grid.classList.contains('dock')
 if(src.widget&&dock)return
 if(inside&&src.pos===undefined||dock&&(src.folder||src.bundle||src.group||src.shelf||src.i&&plan[0].length>=dockLimit()))return
 const x=ev.clientX,y=ev.clientY
 let prev
 for(const el of grid.children){
  const slot=el.dataset.slot||el.dataset.folder||el.dataset.widget
  if(!slot&&!inside){prev=null;continue}
  const r=el.getBoundingClientRect()
  if(prev&&Math.abs(prev.top-r.top)<2&&y>=r.top&&y<=Math.min(prev.bottom,r.bottom)){
   const mid=(prev.right+r.left)/2
   if(Math.abs(x-mid)<=10){
    const [p,q]=inside?[src.i,Number(el.dataset.member)]:slot.split(',').map(Number)
    return {p,q,inside,mid,top:r.top,height:el.querySelector('.art')?.getBoundingClientRect().height||r.height}
   }
  }
  prev=r
 }
}
function showInsertion(gap){
 if(!gap){
  if(drag.line){drag.line.remove();drag.line=null;delete drag.ghost.dataset.action}
  return
 }
 clearRowHighlight()
 drag.target?.classList.remove('over');drag.target=null
 if(!drag.line){
  drag.line=document.createElement('div')
  drag.line.className='insertLine'
  document.body.append(drag.line)
 }
 Object.assign(drag.line.style,{left:gap.mid+'px',top:gap.top+'px',height:gap.height+'px'})
 drag.ghost.dataset.action=t('插入此处')
}
async function insertBetween(src,key,{p,q,inside}){
 // Treat the right-hand neighbour as a slot even when it's a folder.
 const dest={dataset:{slot:p+','+q}}
 if(src.bundle||src.group)return placeFolder(key,dest,src)
 if(src.shelf)return unpark(key,dest)
 const {i,j,pos}=src
 const next=clone(plan),names=scenePlan?.names.slice()||plan.map(()=>'')
 try{
  if(inside){
   const list=folderCopy(next[i],j).members
   if(q>pos)q--
   if(q===pos)return
   list.splice(pos,1);list.splice(q,0,key)
   if(!await commitFolderEdit(next,names))return
   folderView={i,j,index:Math.floor(q/folderSize())};selected=[i,j];focused=key
  }else{
   const target=next[p]
   let block=[key]
   if(pos!==undefined){
    const list=folderCopy(next[i],j).members
    list.splice(pos,1)
    if(list.length===1)next[i][j]=list[0]
    if(!list.length){next[i].splice(j,1);if(i===p&&j<q)q--}
   }else{
    const width=src.folder?blockWidth(i,j):1
    if(i===p&&q>=j&&q<=j+width)return
    block=next[i].splice(j,width)
    if(i===p&&j<q)q-=width
   }
   if(!p)target.splice(q,0,...block)
   else{
    if(block.length>1&&q+block.length>screenSlots(p))
     throw Error(t('组件后没有完整行，请选择其他屏幕'))
    target.splice(q,0,...block)
    carryOverflow(next,p,q)
   }
   trimScreens(next,names)
   while(names.length<next.length)names.push('手动整理')
   p=next.indexOf(target)
   if(!await commitFolderEdit(next,names))return
   closeFolder();closePicker();page=p||Math.min(page,next.length-1);selected=[p,q]
  }
  render();note(t('已插入')+previewSuffix())
 }catch(err){note(err.message,true)}
}
function bindDrag(e,key,src){
 e.onpointerdown=ev=>{
  if(pageLocks.has(src.i))return
  if(ev.button!==0||!ev.isPrimary)return
  delete e.dataset.dragged
  drag={...src,x:ev.clientX,y:ev.clientY,source:e,id:ev.pointerId}
  e.setPointerCapture(ev.pointerId)
 }
 e.ondragstart=ev=>ev.preventDefault()
 e.onpointermove=ev=>{
  if(!drag||drag.id!==ev.pointerId||!e.hasPointerCapture(ev.pointerId))return
  if(!drag.ghost&&Math.hypot(ev.clientX-drag.x,ev.clientY-drag.y)<5)return
  if(!drag.ghost){
   const ghost=document.createElement('div')
   ghost.className='ghost';ghost.innerHTML=art(key)
   const pair=src.folder&&pairStart(src.i,src.j)===src.j
   if(pair||(src.folder&&rowStart(src.i,src.j)===src.j)){
    document.body.classList.add('draggingRow')
    ghost.innerHTML=plan[src.i].slice(src.j,src.j+blockWidth(src.i,src.j)).map(art).join('')
   }
   if(!src.shelf&&!src.bundle)document.body.classList.add('shelfDrag')
   document.body.append(ghost);drag.ghost=ghost;e.classList.add('moving')
  }
  drag.ghost.style.left=ev.clientX+'px';drag.ghost.style.top=ev.clientY+'px'
  if(multi){
   const box=overview.getBoundingClientRect()
   if(ev.clientX>box.right-24)overview.scrollLeft+=16
   if(ev.clientX>=box.left&&ev.clientX<box.left+24)overview.scrollLeft-=16
  }
  const dest=dropTarget(ev)
  const gap=insertionGap(ev,src,dest)
  showInsertion(gap)
  if(gap)return
  if(src.widget||dest?.dataset.widget){
   clearRowHighlight()
   const hit=dest?.dataset
   drag.ghost.dataset.action=src.widget&&dest===$('shelf')?t('移入回收区'):src.widget&&src.shelf?t('放回桌面'):hit?.widget||(hit?.appSlot||hit?.folder)&&src.widget?t('交换图标'):blankScreen(dest)?t('移到桌面'):t('请拖到可调整的桌面区域')
  }else if(dest===$('builder')||dest===$('shelf')){
   clearRowHighlight()
   if(dest===$('builder'))drag.ghost.dataset.action=src.folder||src.group||src.bundle?t('请拖入单个应用'):t('加入新文件夹')
   else drag.ghost.dataset.action=src.folder?t('仅收起文件夹'):src.shelf?t('留在回收区'):t('从桌面隐藏')
  }
  else if(src.group||src.bundle)drag.ghost.dataset.action=t('放到桌面')
  else if(src.shelf)drag.ghost.dataset.action=t('放回桌面')
  else if(src.folder)highlightExchange(src,dest)
  else if(src.pos!==undefined){
   const d=dest?.dataset
   delete drag.ghost.dataset.action
   if(d?.appSlot||d?.member!==undefined&&dest!==e)drag.ghost.dataset.action=t('交换图标')
   else if(d?.folder&&d.folder!==src.i+','+src.j)drag.ghost.dataset.action=t('移入文件夹')
   else if(d?.dock)drag.ghost.dataset.action=t('加入底栏')
   else if(d?.page)drag.ghost.dataset.action=t('移到桌面')
  }
  else if(!src.i||dest?.dataset.dock){
   drag.ghost.dataset.action=dest?.dataset.appSlot?t('交换图标'):dest?.dataset.dock?t('加入底栏'):dest?.dataset.folder?t('移入文件夹'):t('移到桌面')
  }
  else if(src.pos===undefined){
   clearRowHighlight()
   const target=blankScreen(dest)
   if(target&&target!==src.i){
    ;(dest.closest('.phone')||dest).classList.add('dropScreen')
    drag.ghost.dataset.action=t('移到第 {0} 屏',target)
   }else delete drag.ghost.dataset.action
  }
  if(drag.target===dest)return
  drag.target?.classList.remove('over')
  drag.target=dest
  if(dest!==e)dest?.classList.add('over')
 }
 e.onpointerup=ev=>{
  if(!drag||drag.id!==ev.pointerId)return
  const moved=drag.ghost||Math.hypot(ev.clientX-drag.x,ev.clientY-drag.y)>=5
  // A quick drop can arrive without an intermediate pointermove on WKWebView.
  if(moved&&!src.shelf&&!src.bundle)document.body.classList.add('shelfDrag')
  const dest=dropTarget(ev)
  const gap=moved&&insertionGap(ev,src,dest)
  if(moved&&folderView&&$('folderLayer').classList.contains('outside'))closeFolder()
  cancelDrag()
  if(!moved)return
  e.dataset.dragged='1'
  if(gap)return insertBetween(src,key,gap)
  if(dest!==e){
   if(src.widget&&src.shelf)return unpark(key,dest)
   if(src.widget&&dest===$('shelf'))return editWidget(key,'park')
   if(src.widget||dest?.dataset.widget)return dropWidget(src,dest)
   if(dest===$('builder')){
    if(!src.folder&&!src.group&&!src.bundle)return collectIcon(key)
    return
   }
   if(src.bundle||src.group)return placeFolder(key,dest,src)
   if(src.shelf)return unpark(key,dest)
   if(dest===$('shelf'))return src.folder?parkFolder(src):parkIcons([key])
   if(src.folder)exchangeFolder(src,dest)
   else dropIcon(src,key,dest,ev)
  }
 }
 e.onlostpointercapture=e.onpointercancel=cancelDrag
}
function folderCopy(row,j){
 const k=row[j]
 if(typeof k==='string')row[j]={origin:k,name:app(k).name,members:membersOf(k)}
 return row[j]
}
function trimScreens(next,names){
 for(let n=next.length-1;n>0;n--)if(!next[n].length){
  if(next.length===2)throw Error(t('桌面至少保留一个图标'))
  next.splice(n,1);names.splice(n,1)
 }
}
function takeIcon(next,key){
 const found=locateIcon(next,key)
 if(!found)throw Error(t('未找到此应用'))
 const [row,n]=found
 row.splice(n,1)
 if(row.length<=1)for(const screen of next.slice(1)){
  const j=screen.findIndex(k=>k.members===row)
  if(j>=0)screen.splice(j,1,...row)
 }
}
// Keep overflow out of locked screens and avoid splitting existing groups.
function carryOverflow(pages,start,gap){
 let n=start
 while(n<pages.length){
  const row=pages[n]
  let cut=screenSlots(n)
  if(cut>=row.length)return
  for(let a=Math.max(0,cut-groupWidth()+1);a<cut;a++){
   if(row[a].directCount&&a+row[a].directCount>=cut&&!(n===start&&a<gap&&gap<=a+row[a].directCount)){
    cut=a;break
   }
  }
  const tail=row.splice(cut)
  let at=0
  do{
   if(++n>15)throw Error(t('已达到 15 屏上限'))
   if(!pages[n])pages.push([])
   if(pageLocks.has(n))continue
   at=0
   pages[n].forEach((k,j)=>{
    if(!app(k).canDock&&!membersOf(k).length)at=j+1
   })
   if(fitsLine(n,at,(tail[0]?.directCount||0)+1))break
  }while(true)
  pages[n].splice(at,0,...tail)
 }
}
function insertOnScreen(pages,i,j,key){
 const row=pages[i]
 if(!row||i>15)throw Error(t('没有可用屏幕'))
 const gap=j??row.length
 row.splice(gap,0,key)
 carryOverflow(pages,i,gap)
}
function blankScreen(dest){
 if(!dest)return 0
 return dest.hasAttribute('data-new-screen')?plan.length:Number(dest.dataset.page)||0
}
async function dropWidget(src,dest){
 const {i,j}=src
 if(!i||src.pos!==undefined||src.bundle||src.group||src.shelf)return
 if(blankScreen(dest))return moveSingle(src,blankScreen(dest))
 const slot=dest?.dataset.widget||dest?.dataset.appSlot||dest?.dataset.folder
 if(!slot){note(t('请拖到可调整的桌面区域'),true);return}
 const [p,q]=slot.split(',').map(Number)
 if(!p){note(t('请拖到可调整的桌面区域'),true);return}
 const next=clone(plan)
 ;[next[i][j],next[p][q]]=[next[p][q],next[i][j]]
 if(await commitFolderEdit(next)){page=p;selected=[p,q];render();note(t('已交换两个图标，可继续调整或重置'))}
}
async function moveSingle({i,j},p){
 if(!p)return
 const next=clone(plan),names=scenePlan?.names.slice()||plan.map(()=>'')
 if(p===next.length){
  if(p>15&&(!i||next[i].length>1)){note(t('已达到 15 屏上限'),true);return}
  next.push([]);names.push('手动整理')
 }
 const target=next[p]
 if(i!==p&&target.length>=screenSlots(p)){
  note(t('目标屏已满，请拖到图标上交换或新建一屏'),true);return
 }
 const [key]=next[i].splice(j,1)
 target.push(key)
 if(i&&!next[i].length){
  next.splice(i,1);names.splice(i,1)
  if(i<p)p--
 }
 const placement=app(key).widgetSpan?{widgetPlacement:[p,target.length-1]}:{}
 if(!await commitFolderEdit(next,names,parked,placement))return
 closeFolder();closePicker();page=p;selected=[p,target.indexOf(key)];render()
 note(t('已移到第 {0} 屏',p)+previewSuffix())
}
async function dropIcon(src,key,dest,ev){
 const {i,j,pos}=src
 const inside=pos!==undefined
 const slot=dest?.dataset.appSlot||dest?.dataset.slot||dest?.dataset.folder
 const [p,q]=slot?slot.split(',').map(Number):[Number(dest?.dataset.page),undefined]
 if(!inside&&blankScreen(dest))return moveSingle(src,blankScreen(dest))
 if(dest?.dataset.dock||!i&&!dest?.dataset.appSlot){
  if(!dest||!i&&dest.dataset.dock)return
  const next=clone(plan),names=scenePlan?.names.slice()||plan.map(()=>'')
  let where=page
  try{
   if(dest.dataset.dock){
    if(next[0].length>=dockLimit())throw Error(t('底栏已满，拖到图标上可交换位置'))
    takeIcon(next,key)
    next[0].push(key)
   }else{
    if(!dest.dataset.folder)return
    where=p
    const list=folderCopy(next[where],q).members
    if(list.length>=folderSize()*15)throw Error(t('文件夹已满'))
    list.push(key)
    next[0].splice(j,1)
   }
   trimScreens(next,names)
   if(await commitFolderEdit(next,names)){
    closeFolder();page=Math.min(where,next.length-1);render()
    note((i?t('已加入底栏'):t('已从底栏移到第 {0} 屏',page))+previewSuffix())
   }
  }catch(err){note(err.message,true)}
  return
 }
 // Gap drops are already handled by insertBetween. A member dropped
 // on an app replaces it and takes it back into the same folder slot.
 if(inside&&dest?.dataset.folder&&p===i&&q===j)return
 if(!i||p===0||((inside||scenePlan?.keep&&(i===1||p===1))&&dest?.dataset.appSlot)){
  if(!dest?.dataset.appSlot){note(t('请拖到另一个应用图标上交换位置'),true);return}
  const next=clone(plan)
  const from=inside?folderCopy(next[i],j).members:next[i]
  from[inside?pos:j]=next[p][q];next[p][q]=key
  if(await commitFolderEdit(next)){
   closeFolder();page=p||page;selected=p?[p,q]:inside?null:[i,j];render();note(t('已交换应用')+previewSuffix())
  }
  return
 }
 if(!inside&&dest?.dataset.slot){swap=[i,j];choose(p,q);return}
 const next=clone(plan),names=scenePlan?.names.slice()||plan.map(()=>''),source=next[i]
 const intoFolder=dest?.dataset.folder&&!(inside&&p===i&&q===j)
 let stay=false,at=0,where=p
 try{
  if(inside&&(dest?.dataset.member!==undefined||dest?.dataset.folderPage!==undefined)){
   const list=folderCopy(source,j).members
   if(dest.dataset.member!==undefined){
    const n=Number(dest.dataset.member)
    ;[list[pos],list[n]]=[list[n],list[pos]]
    at=Math.floor(n/folderSize())
   }else{
    at=Number(dest.dataset.folderPage)
    list.splice(pos,1);list.splice(at*folderSize(),0,key)
   }
   stay=true;where=i
  }else{
   if(dest?.closest('#folderPanel'))return
   if(intoFolder){
    const list=folderCopy(next[p],q).members
    if(list.length>=folderSize()*15)throw Error(t('文件夹已满'))
    list.push(key)
   }else if(inside){
    const r=document.querySelector('section').getBoundingClientRect()
    if(!where&&ev.clientX>=r.left&&ev.clientX<=r.right&&ev.clientY>r.top&&ev.clientY<r.bottom)where=i
    if(!where)throw Error(t('请拖到可调整的桌面区域'))
   }else return
   if(inside){
    const list=folderCopy(source,j).members
    list.splice(pos,1)
    if(list.length===1)source[j]=list[0]
    if(!list.length)source.splice(j,1)
    if(!intoFolder)insertOnScreen(next,where,q,key)
   }else source.splice(j,1)
   if(!source.length){next.splice(i,1);names.splice(i,1);if(where>i)where--}
   while(names.length<next.length)names.push('手动整理')
  }
  if(!await commitFolderEdit(next,names))return
  selected=swap=focused=null;page=where
  if(stay){folderView={i,j,index:at};selected=[i,j];focused=key}
  else closeFolder()
  render()
  note((stay?t('夹内位置已调整'):intoFolder?t('已移入文件夹'):t('已移出文件夹'))+' · '+t('仅修改预览，重新生成会覆盖手动调整'))
 }catch(err){note(err.message,true)}
}

// Use the actual slot map for both full rows and asymmetric pairs.
function pairStart(i,j){
 const keys=plan[i]
 if(!i||!keys||j==null)return -1
 for(let n=j;n>=Math.max(0,j-5);n--){
  const d=keys[n]?.directCount
  // A short last row or a gap insertion may wrap a contiguous bound block.
  if(d>0&&d<groupWidth()&&j<=n+d&&n+d<keys.length&&
     (d<groupWidth()-1||!fitsLine(i,n,d+1))&&
     keys.slice(n+1,n+d+1).every(k=>app(k).canDock))return n
 }
 return -1
}
function rowStart(i,j){
 const keys=plan[i],width=groupWidth()
 if(!i||!keys||j==null)return -1
 const start=j-slotAt(i,j)[0]
 if(start<0||j>=start+width||start+width>keys.length||!fitsLine(i,start,width))return -1
 const head=keys[start]
 if(head?.folderRule==='plain'||!membersOf(head).length||head.directCount&&head.directCount!==width-1||tablet()&&!head.directCount)return -1
 return keys.slice(start+1,start+width).every(k=>app(k).canDock)?start:-1
}
function blockWidth(i,j){
 return pairStart(i,j)===j?1+plan[i][j].directCount:rowStart(i,j)===j?groupWidth():1
}
// A folder surrounded by independent cells can exchange an equal-width
// span. Prefer its right neighbours, then slide left at a row boundary.
function looseFolderSpan(i,j,width){
 const row=plan[i]
 if(!membersOf(row[j]).length)return -1
 for(let start=j;start>j-width;start--){
  if(start<0||start+width>row.length||!fitsLine(i,start,width))continue
  if(row.slice(start,start+width).every((k,n)=>pairStart(i,start+n)<0&&rowStart(i,start+n)<0&&
     (membersOf(k).length||app(k).canDock)))return start
 }
 return -1
}
function wholeRowExchange(i,j,p,q){
 const count=pageColumns(i)
 if(count!==pageColumns(p))return null
 // Compact screens have no blank placeholders. Keep a wrapped trailing
 // group together when exchanging it back with the preceding short row.
 function span(page,index){
  const row=plan[page],pair=pairStart(page,index)
  let start=index-slotAt(page,index)[0]
  if(start<0||!fitsLine(page,start,count)||slotAt(page,start)[0]!==0)return
  let end=Math.min(start+count,row.length)
  if(pair>=0&&!fitsLine(page,pair,blockWidth(page,pair))){
   start=pair;end=pair+blockWidth(page,pair)
  }else{
   const next=pairStart(page,end-1)
   if(next>=0&&next+blockWidth(page,next)>end)end=next
   const prev=pairStart(page,start)
   if(prev>=0&&prev<start)start=prev+blockWidth(page,prev)
  }
  const cells=row.slice(start,end)
  if(!cells.length||cells.some(k=>!membersOf(k).length&&!app(k).canDock))return
  return [start,end-start]
 }
 const source=span(i,j),dest=span(p,q)
 if(!source||!dest)return null
 const [from,a]=source,[to,b]=dest
 if(i===p&&from<to+b&&to<from+a)return null
 return {p,q:to,from,count,whole:true,sourceSize:a,targetSize:b}
}
function exchangeTarget({i,j},dest){
 if(!dest||dest.dataset.dock||dest.closest('.dock'))return null
 const slot=dest.dataset.folder||dest.dataset.slot||dest.dataset.appSlot
 const [p,q]=slot?slot.split(',').map(Number):[dest.hasAttribute('data-new-screen')?plan.length:Number(dest.dataset.page),null]
 if(!p||pageLocks.has(p)||pageLocks.has(i))return null
 const pair=pairStart(p,q),width=blockWidth(i,j)
 if(slot&&width>1){
  const other=pair>=0?pair:rowStart(p,q)
  if(other>=0&&blockWidth(p,other)!==width)return wholeRowExchange(i,j,p,q)
 }
 if(pairStart(i,j)===j){
  if(!slot)return p===i?null:{p,q,count:width,insert:true}
  if(pair<0){
   const start=looseFolderSpan(p,q,width)
   if(start>=0)return {p,q:start,count:width}
   return membersOf(plan[p][q]).length?wholeRowExchange(i,j,p,q):null
  }
  if(i===p&&j===pair)return null
  return {p,q:pair,count:width,whole:width===pageColumns(i)&&width===pageColumns(p)}
 }
 const start=rowStart(p,q)
 if(rowStart(i,j)===j){
  if(slot){
   const row=plan[p]
   const offset=slotAt(p,q)[0]
   const first=start>=0?start:q-offset
   if(!fitsLine(p,first,width)||q>=first+width)return null
   if(i===p&&Math.abs(first-j)<width)return null
   const cells=row.slice(first,first+width)
   if(first<0||!cells.length||cells.some(k=>!app(k).canDock&&!membersOf(k).length))return null
   if(i===p&&j===first)return null
   return {p,q:first,count:width,partial:cells.length<width}
  }
  return {p,q,count:width,insert:true}
 }
 if(!slot)return p===i?null:{p,q:null,count:1,insert:true}
 if(pair===q){
  const count=blockWidth(p,pair),from=looseFolderSpan(i,j,count)
  return from<0?wholeRowExchange(i,j,p,q):{p,q,count,from}
 }
 if(start===q||pair===q)return null
 return {p,q,count:1}
}
function clearRowHighlight(){
 document.querySelectorAll('.exchange,.dropScreen').forEach(el=>el.classList.remove('exchange','dropScreen'))
}
function highlightExchange(src,dest){
 clearRowHighlight()
 const target=exchangeTarget(src,dest)
 if(!target){delete drag.ghost.dataset.action;return}
 const {p,q,count,insert}=target
 const ranges=[[src.i,target.from??src.j,target.sourceSize??count]]
 if(insert)(dest.closest('.phone')||dest).classList.add('dropScreen')
 else ranges.push([p,q,target.targetSize??count])
 for(const [i,start,size] of ranges){
  for(let n=start;n<start+size;n++){
   document.querySelector('[data-folder="'+i+','+n+'"],[data-slot="'+i+','+n+'"]')?.classList.add('exchange')
  }
 }
 drag.ghost.dataset.action=insert?t('移到第 {0} 屏',p):(target.whole||count===groupWidth())?t('交换整行'):count>1?t('交换两组'):t('交换位置')
}
async function commitFolderEdit(next,names=scenePlan?.names||next.map(()=>''),shelf=parked,edits={}){
 if(!respectsLocks(next))return false
 const keep=!!scenePlan?.keep&&JSON.stringify(next[1])===JSON.stringify(data.pages[1])
 const request={style:'scenes',keep,pages:next,...visibility(shelf),...edits}
 const checked=await call(t('检查图标和页面…'),'validate_edit',data.token,request)
 if(!checked)return false
 if(request.widgetPlacement){
  const [i,j]=request.widgetPlacement
  if(Number.isInteger(checked.placement))next[i].splice(checked.placement,0,next[i].splice(j,1)[0])
  delete request.widgetPlacement
 }
 if(checked.gridSlots)request.gridSlots=checked.gridSlots
 if(bindFolderShortcuts(next,true))rememberSettings()
 plan=next
 scenePlan={...scenePlan,...request,names}
 swap=focused=selected=null
 return true
}
// Keep grouped slots contiguous. Insert before an incomplete last row. If the
// destination is full, its trailing row takes the space freed on the source.
function moveRow(next,names,i,j,p,q,width){
 if(p===next.length){
  if(p>15)throw Error(t('已达到 15 屏上限'))
  next.push([]);names.push('手动整理')
 }
 const source=next[i],line=source.splice(j,width),dest=next[p]
 if(p===i&&q!==null&&q>j)q-=width
 const capacity=screenSlots(p),full=width===groupWidth()
 if(!full&&dest.length+width>capacity)throw Error(t('目标屏已满，请拖到图标上交换或新建一屏'))
 const starts=[]
 for(let n=0;n<=dest.length&&n+width<=capacity;n++){
  const x=slotAt(p,n)[0]
  // A short block can follow another block of any width, never split it.
  const startsHere=full ? x===0 : !dest.slice(Math.max(0,n-5),n).some((k,index,a)=>
   k?.directCount>=a.length-index)
  if(startsHere&&fitsLine(p,n,width)
      &&!dest.slice(n,n+width).some(k=>!app(k).canDock&&!membersOf(k).length))starts.push(n)
 }
 const at=starts.filter(n=>n<=(q??dest.length)).pop()
 if(at===undefined)throw Error(t('组件后没有完整行，请选择其他屏幕'))
 dest.splice(at,0,...line)
 if(dest.length>capacity){
  const tail=dest.splice(capacity)
  if(tail.length===width)source.splice(j,0,...tail)
  else source.push(...tail)
 }
 if(!source.length){
  next.splice(i,1);names.splice(i,1)
  if(i<p)p--
 }
 return [p,at]
}
async function exchangeFolder(src,dest){
 const target=exchangeTarget(src,dest)
 if(!target){note(t('整组不能拆开，请拖到另一屏或另一组'));return}
 const {i}=src,j=target.from??src.j,{p,q,count,insert}=target
 if(insert&&count===1)return moveSingle(src,p)
 const next=clone(plan),names=scenePlan?.names.slice()||plan.map(()=>'')
 let position=[p,q+src.j-j]
 if(insert){
  try{position=moveRow(next,names,i,j,p,q,count)}
  catch(e){note(e.message,true);return}
 }else if(target.whole){
  const a=next[i].slice(j,j+(target.sourceSize??count)),b=next[p].slice(q,q+(target.targetSize??count))
  if(i===p&&j<q){
   next[p].splice(q,b.length,...a)
   next[i].splice(j,a.length,...b)
   position[1]+=b.length-a.length
  }else{
   next[i].splice(j,a.length,...b)
   next[p].splice(q,b.length,...a)
  }
 }else if(target.partial){
  const line=next[i].slice(j,j+count),tail=next[p].splice(q,count,...line)
  next[i].splice(j,count)
  // Keep later full rows aligned if only part of a row comes back.
  if(i===p){next[i].push(...tail);position=[p,q-count]}
  else if(next[i].slice(j).some(k=>membersOf(k).length))next[i].push(...tail)
  else next[i].splice(j,0,...tail)
 }else for(let n=0;n<count;n++){
  const a=next[i][j+n]
  next[i][j+n]=next[p][q+n]
  next[p][q+n]=a
 }
 if(!await commitFolderEdit(next,names))return
 selected=position;page=position[0];render()
 note((insert?t('已整组移到第 {0} 屏',page):(target.whole||count===groupWidth())?t('已交换两行，夹内和右侧顺序不变'):count>1?t('已交换两组'):t('已交换两个位置'))+previewSuffix())
}
function locateIcon(next,id){
 for(const row of next){
  for(let j=0;j<row.length;j++){
   if(row[j]===id)return [row,j]
   const index=membersOf(row[j]).indexOf(id)
   if(index!==-1)return [folderCopy(row,j).members,index]
  }
 }
}
async function setDock(system){
 const next=clone(plan),missing=[]
 const labels=[t('电话'),'Safari',t('信息'),t('音乐')]
 const desired=system?labels.map((_,n)=>next[0].find(k=>app(k).systemSlot===n)||
   Object.keys(data.items).find(k=>app(k).systemSlot===n)):data.pages[0]
 const names=scenePlan?.names.slice()||plan.map(()=>'')
 if(system&&desired.some(k=>!k)){
  note(t('当前桌面缺少 {0}，未更改底栏',labels.filter((_,n)=>!desired[n]).join(appSeparator())),true);return
 }
 for(const [n,id] of desired.entries()){
  if(!id){missing.push(labels[n]);continue}
  if(next[0][n]===id)continue
  if(n>=next[0].length){
   try{takeIcon(next,id)}catch(err){note(err.message,true);return}
   next[0].push(id);continue
  }
  const found=locateIcon(next,id)
  if(!found||!app(next[0][n]).canDock){note(t('底栏含不可替换的项目'),true);return}
  const [row,j]=found
  row[j]=next[0][n];next[0][n]=id
 }
 try{
  while(next[0].length>desired.length){
   let p=next.findIndex((row,i)=>i&&row.length<screenSlots(i))
   if(p<0){p=next.length;next.push([]);names.push('手动整理')}
   next[p].push(next[0].pop())
  }
  trimScreens(next,names)
 }catch(err){note(err.message,true);return}
 // Avoid synthetic changes when a restored app returns to an untouched folder.
 for(const row of next)row.forEach((k,j)=>{
  if(k.origin&&k.name===app(k.origin).name&&JSON.stringify(k.members)===JSON.stringify(membersOf(k.origin)))row[j]=k.origin
 })
 if(!await commitFolderEdit(next,names))return
 closeFolder();render()
 note((system?t('系统底栏 · 电话、Safari、信息、音乐'):t('已还原读取时的底栏'))+
   (missing.length?' · '+t('未找到 {0}',missing.join(appSeparator())):'')+previewSuffix(),!!missing.length)
}
$('systemDock').onclick=()=>setDock(true)
$('readDock').onclick=()=>setDock(false)
$('folderForm').onsubmit=async ev=>{
 ev.preventDefault()
 if(!folderView||$('folderTitle').readOnly)return
 const {i,j}=folderView
 const name=$('folderTitle').value.trim()
 if(!name){$('folderTitle').focus();note(t('请输入文件夹名称'),true);return}
 if(name===app(plan[i][j]).name&&!plan[i][j]?.autoName)return
 const next=clone(plan)
 const item=folderCopy(next[i],j)
 item.name=name
 delete item.autoName
 if(!await commitFolderEdit(next))return
 const rule=folderRuleFor(item.members)
 if(rule){rule.name=name;rememberSettings()}
 selected=[i,j];render()
 note(t('文件夹已改名')+' · '+t('仅修改预览，重新生成会覆盖手动调整'))
}

// Match by member identities, not a translated or user-edited folder name.
// Match by members so identical display names remain independent.
function bindFolderShortcuts(pages,edited=false){
 const rules=draft.folderRules||[]
 if(!rules.length)return false
 const before=JSON.stringify(rules)
 const changes=[]
 for(const row of pages)row.forEach((head,j)=>{
  if(!head?.folderRule||!head.directCount)return
  const direct=row.slice(j+1,j+1+head.directCount)
  if(direct.length!==head.directCount||!direct.every(k=>app(k).canDock))return
  const rule=folderRuleFor(head.members)
  if(!rule)return
  const prev=rule.direct||[]
  if(edited&&direct.some(k=>!rule.keys.includes(k))){
   const displaced=prev.slice(0,direct.length).filter(k=>!head.members.includes(k))
   changes.push({rule,keys:[...new Set([...rule.keys.filter(k=>!displaced.includes(k)),...direct])]})
  }
  rule.direct=[...direct,...prev.slice(direct.length).filter(k=>!direct.includes(k))].slice(0,5)
 })
 for(const {rule,keys} of changes){
  rule.keys=keys
 }
 for(const {rule} of changes){
  for(const other of rules)if(other!==rule)other.keys=other.keys.filter(k=>!rule.direct.includes(k))
 }
 return before!==JSON.stringify(rules)
}
async function applyFolderRules(rules,keys){
 const old=draft.folderRules,overview=multi
 draft.folderRules=rules
 if(!await generate()){
  draft.folderRules=old;render();return
 }
 rememberSettings()
 multi=overview
 for(let i=1;i<plan.length;i++){
  const j=plan[i].findIndex(k=>k.folderRule&&k.members.some(m=>keys.includes(m)))
  if(j>=0){choose(i,j);return}
 }
 render()
}
function folderRuleFor(keys){
 return (draft.folderRules||[]).find(r=>keys.length&&keys.every(k=>r.keys.includes(k)))
}
function rowStyleName(){
 return t(groupWidth()===6?'左夹右五':groupWidth()===5?'左夹右四':'左夹右三')
}
function ruleLabel(layout){
 const names={row1:'左夹右一',row2:'左夹右二',row3:'左夹右三',row4:'左夹右四',row5:'左夹右五',plain:'普通文件夹',auto:'跟随全局'}
 return layout==='row'?rowStyleName():t(names[layout])
}
function showFolderRule(box,item,inside){
 const [i,j]=selected
 const rules=draft.folderRules??=[]
 const match=folderRuleFor(inside)
 const outside=plan[i].slice(j+1,j+1+(item.directCount||0)).filter(k=>app(k).canDock)
 const keys=[...new Set([...inside,...outside,...(match?.keys||[])])]
 const selectedRule=match?.layout==='row'&&tablet()?'row'+(groupWidth()-1):match?.layout||'auto'
 const layouts=tablet()?['auto','plain','row1','row2','row3','row4','row5']:['auto','plain','row1','row2','row']
 const active=mode<2&&['rows','pairs','mixed'].includes($('packing').value)
 const unavailable=pageLocks.has(i)||!i||original||inside.some(k=>!app(k).canDock)
 const section=document.createElement('div')
 section.id='folderRule'
 const label=document.createElement('strong')
 label.textContent=t('文件夹排布')
 section.append(label)
 const buttons=document.createElement('div')
 const hint=document.createElement('small')
 const used=new Set([...plan[0],...parked,...sceneMembers(candidates()).flatMap(s=>s.keys)])
 if(!keepHome())for(const key of draft.pins)used.add(key)
 const available=keys.filter(k=>!used.has(k)).length
 for(const value of layouts){
  const name=ruleLabel(value)
  const n=value==='row'?3:Number(value.slice(3))||0
  const missing=n?Math.max(0,n+2-available):0
  const b=document.createElement('button')
  b.type='button';b.dataset.layout=value;b.textContent=name
  b.setAttribute('aria-pressed',String(selectedRule===value))
  const needsLandscape=value==='row5'&&!landscape()
  b.disabled=needsLandscape||unavailable||(value!=='auto'&&(!active||!!missing))
  if(needsLandscape)b.title=t('左夹右五仅可在横屏设置。')
  else if(missing)b.title=t('还差 {0} 个应用，夹内至少保留两个。',missing)
  b.onclick=()=>{
   if(b.disabled||selectedRule===value)return
   const next=rules.filter(r=>!r.keys.some(k=>keys.includes(k)))
   if(value!=='auto')next.push({name:app(item).name,keys,layout:value,direct:match?.direct||outside})
   return applyFolderRules(next,keys)
  }
  buttons.append(b)
 }
 hint.textContent=unavailable?(pageLocks.has(i)?t('请先解锁此屏'):t('此位置受保护')):
  !active?t('收纳方式选「{0}」后生效。',rowStyleName()):
  i===1&&keepHome()?t('首屏已保留 · 改为自定义首屏后生效。'):
  available<3?t('还差 {0} 个应用，夹内至少保留两个。',3-available):
  tablet()?t('按每页列数拼行，放不下的常用留在夹内。'):t('右一优先并排，普通文件夹放在末尾。')
 if(tablet()&&!landscape())hint.textContent+=' '+t('左夹右五仅可在横屏设置。')
 section.append(buttons,hint)
 box.append(section)
}
function renderFolderRules(){
 const rules=draft.folderRules||[],list=$('folderRules')
 list.hidden=!rules.length
 list.replaceChildren()
 if(!rules.length)return
 const title=document.createElement('summary')
 title.textContent=t('文件夹排布')+' · '+rules.length
 list.append(title)
 for(const r of rules){
  const line=document.createElement('div'),clear=document.createElement('button')
  clear.textContent='×';clear.title=t('跟随全局');clear.setAttribute('aria-label',r.name+' · '+clear.title)
  clear.onclick=()=>applyFolderRules(rules.filter(x=>x!==r),r.keys)
  line.append(r.name+' · '+ruleLabel(r.layout),clear)
  list.append(line)
 }
}
