// One connection dialog. Discard late results after closing or switching channels.
let usbEpoch=0,usbBusy=false
const usbPanel=$('usbPanel'),usbAction=$('usbAction')
function resetUsb(){
 usbEpoch++
 usbPanel.hidden=true
 usbAction.hidden=true
}
function checkUsb(issue){
 resetUsb()
 if(($('channel').value==='USB'&&data?.tablet)||!['guide','missing','transport','timeout'].includes(issue)||data?.mac||data?.recovery||
    !/^USB(?::(?:[a-f0-9]{64}:)?iPhone)?$/.test($('channel').value)||!window.pywebview?.api?.usb_driver||usbBusy)return
 runUsb('check')
}
async function runUsb(action){
 if(usbBusy)return
 usbBusy=true
 const epoch=usbEpoch
 const changing=action==='repair'
 const buttons=['connectionClose','connectionUSB','connectionRetry'].map(id=>$(id))
 if(changing)buttons.forEach(b=>b.disabled=true)
 usbPanel.hidden=false
 usbAction.hidden=true
 $('usbText').textContent=t('正在检查 USB 驱动…')
 let r
 try{r=await window.pywebview.api.usb_driver(action)}
 catch{r={status:'failed'}}
 finally{
  usbBusy=false
  if(changing)buttons.forEach(b=>b.disabled=false)
 }
 if(epoch!==usbEpoch||!connectionBox.open)return
 const messages={
  conflict:t('驱动冲突：{0} → Apple USB {1}',r.service,r.version),
  missing:t('没有匹配的 Apple USB 驱动，请安装或修复 Apple 设备。'),
  multiple:t('检测到多台设备，请只保留一台'),
  cancelled:t('已取消授权。仍可使用示例。'),
  connected:t('USB 已连接，请解锁并信任电脑后重试读取。'),
  installed:t('驱动已切换，请重新插拔数据线后重试。'),
  restart:t('Windows 提示需要重启电脑。'),
  pending:t('驱动安装中，请稍后重新检查。'),
  changed:t('设备或驱动已变化，请重新检查。'),
  unknown:t('请在设备管理器中检查 iPhone 驱动。'),
  failed:t('请在设备管理器中检查 iPhone 驱动。')
 }
 const text=messages[r.status]
 usbPanel.hidden=!text
 $('usbText').textContent=(text||'')+(r.reboot?' '+messages.restart:'')
 if(r.status==='conflict'||r.status==='missing'&&action!=='store'){
  usbAction.hidden=false
  usbAction.textContent=r.status==='conflict'?t('恢复 Apple 驱动'):t('安装 Apple 设备')
  usbAction.onclick=()=>runUsb(r.status==='conflict'?'repair':'store')
 }
 if(r.status==='connected'&&changing){
  $('connectionTitle').textContent=t('连接 iPhone')
  $('connectionCode').textContent=''
  $('connectionSteps').replaceChildren()
 }
}
connectionBox.addEventListener('cancel',e=>{if(usbBusy&&$('connectionClose').disabled)e.preventDefault()})
connectionBox.addEventListener('close',()=>{if(!connectionBox.open)resetUsb()})
