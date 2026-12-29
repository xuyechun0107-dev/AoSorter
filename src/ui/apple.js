// Prepare the service after the local demo has rendered. Never auto-read a phone.
let serviceRequest=null, serviceState='', serviceDismissed=false
function renderService(){
 const bar=$('appleStatus')
 const messages={
  disabled:t('Apple 移动设备服务已禁用。启用后改为手动启动，可能需要两次授权。'),
  permission:t('启动 Apple 移动设备服务需要管理员授权。'),
  cancelled:t('已取消授权。仍可使用示例。'),
  open_devices:t('已安装 Apple 设备，但连接组件尚未就绪。请打开「Apple 设备」，稍后重试。'),
  missing:t('未找到 Apple 移动设备服务。请安装或修复 Apple 设备应用。'),
  paused:t('Apple 移动设备服务已暂停，请在 Windows 服务中恢复。'),
  pending:t('Apple 移动设备服务正在切换状态，请稍后重试。'),
  failed:t('无法启动 Apple 移动设备服务，请检查权限或修复 Apple 设备应用。')
 }
 const message=messages[serviceState]
 bar.hidden=!message||serviceDismissed
 if(bar.hidden)return
 $('appleMessage').textContent=message
 $('appleRetry').hidden=serviceState!=='missing'
 $('appleAction').textContent=serviceState==='missing'?t('安装 Apple 设备'):
  serviceState==='disabled'?t('启用并启动'):serviceState==='permission'?t('授权启动'):t('重试')
}
async function prepareService(action='check'){
 const api=window.pywebview?.api
 if(!api?.apple_service)return true
 if(serviceRequest)return serviceRequest
 serviceDismissed=false
 serviceRequest=(async()=>{
  $('appleAction').disabled=true
  try{serviceState=await api.apple_service(action)}
  catch{serviceState='failed'}
  finally{$('appleAction').disabled=false}
  renderService()
  return serviceState==='running'||serviceState==='skip'
 })().finally(()=>{serviceRequest=null})
 return serviceRequest
}
$('appleAction').onclick=async()=>{
 const action=({permission:'start',disabled:'enable',missing:'store'})[serviceState]||'check'
 if(await prepareService(action))note(t('服务已就绪，请点击「读取设备」。'))
}
$('appleRetry').onclick=()=>prepareService()
$('appleClose').onclick=()=>{serviceDismissed=true;renderService()}
