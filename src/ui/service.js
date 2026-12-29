const updateButton=$('checkRelease'),releaseBox=$('releaseBox'),feedbackBox=$('feedbackBox')
let release=null,checking=null,installing=false
// Session-only. Never persist dismissal across application launches.
let reminded=false,reminderTimer
function remindWhenIdle(){
 clearTimeout(reminderTimer)
 if(reminded||!release?.newer||installing||!releaseBox.hidden)return
 if(!data||!$('busy').hidden||drag||document.querySelector('dialog[open]')||document.hidden){
  reminderTimer=setTimeout(remindWhenIdle,500)
  return
 }
 reminded=true
 openRelease()
 displayRelease(release)
}
function refreshRelease(){
 if(checking)return checking
 checking=(async()=>{
  try{
   const result=await window.pywebview.api.release_info()
   if(!result?.version)throw Error()
   release=result
   updateButton.classList.toggle('hasUpdate',release.newer)
   remindWhenIdle()
   return result
  }catch{return null}
 })().finally(()=>checking=null)
 return checking
}
function hideRelease(){if(!installing&&!releaseBox.hidden){
 if(checking||release?.newer)reminded=true
 releaseBox.hidden=true;updateButton.setAttribute('aria-expanded','false')}}
document.addEventListener('pointerdown',e=>{
 if(!releaseBox.contains(e.target)&&!updateButton.contains(e.target))hideRelease()
},true)
document.addEventListener('keydown',e=>{if(e.key==='Escape')hideRelease()})
$('later').onclick=hideRelease
function openRelease(){
 releaseBox.hidden=false
 updateButton.setAttribute('aria-expanded','true')
 releaseBox.style.left=Math.max(12,updateButton.getBoundingClientRect().left-16)+'px'
}
updateButton.onclick=async()=>{
 if(installing||!$('busy').hidden)return
 if(!releaseBox.hidden){hideRelease();return}
 openRelease()
 $('releaseVersion').textContent=t('正在检查更新…')
 $('releaseNotes').textContent=''
 $('installNow').hidden=true
 $('updateHint').hidden=true
 const item=await refreshRelease()
 if(releaseBox.hidden)return
 if(!item){release=null;$('releaseVersion').textContent=t('连接失败，请稍后重试');return}
 displayRelease(item)
}
function displayRelease(item){
 if(item.newer)reminded=true
 $('releaseVersion').textContent=(item.newer?t('发现新版本'):t('已是最新版本'))+' · '+(item.newer?item.version:data.version)
 $('releaseNotes').textContent=item.notes[locale]||item.notes.en
 $('installNow').hidden=$('updateHint').hidden=!item.newer
}
async function runUpdate(){
 if(installing||!release?.newer||!$('busy').hidden||drag)return
 installing=true
 $('releaseVersion').textContent=t('正在更新，请稍候…')
 $('installNow').hidden=$('updateHint').hidden=$('later').hidden=true
 $('releaseNotes').textContent=''
 document.querySelector('main').inert=document.querySelector('header').inert=true
 try{if(await window.pywebview.api.install_release(release.version))return}catch{}
 document.querySelector('main').inert=document.querySelector('header').inert=false
 installing=false;release=null
 $('releaseVersion').textContent=t('更新失败，已保留原版本')
 $('later').hidden=false
}
$('installNow').onclick=runUpdate
const feedbackText=$('feedbackText')
function feedbackCount(){
 const n=Array.from(feedbackText.value.trim()).length
 $('feedbackCount').textContent=n+' / 2000'
 $('sendFeedback').disabled=n<10||n>2000
}
feedbackText.oninput=feedbackCount
$('feedbackBtn').onclick=()=>{
 hideRelease();feedbackCount();$('feedbackState').textContent=''
 feedbackBox.showModal();feedbackText.focus()
}
$('cancelFeedback').onclick=()=>feedbackBox.close()
feedbackBox.oncancel=e=>{if(feedbackText.disabled)e.preventDefault()}
$('sendFeedback').onclick=async()=>{
 feedbackCount()
 if($('sendFeedback').disabled||feedbackText.disabled)return
 $('sendFeedback').disabled=$('cancelFeedback').disabled=feedbackText.disabled=true
 try{
  if(!await window.pywebview.api.send_feedback(feedbackText.value.trim()))throw Error()
  feedbackText.value='';feedbackBox.close();note(t('反馈已提交，谢谢'))
 }catch{$('feedbackState').textContent=t('连接失败，请稍后重试')}
 finally{$('cancelFeedback').disabled=feedbackText.disabled=false;feedbackCount()}
}
window.addEventListener('pywebviewready',()=>{
 const api=window.pywebview.api
 if(api.release_info){refreshRelease();setInterval(()=>{if(releaseBox.hidden&&!installing)refreshRelease()},6*3600000)}
},{once:true})
