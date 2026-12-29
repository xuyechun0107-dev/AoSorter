// A retry only repeats a read. No failure path retries a write.
const connectionBox=$('connectionBox')
function explainConnection(issue='guide',detail=''){
 const recovery=!!data?.recovery
 const mac=data?.mac
 const usb=t('用数据线连接一台 iPhone，解锁并保持亮屏。在电脑和手机上确认信任，输入手机锁屏密码。')
 const wifi=mac?t('在访达侧边栏选择 iPhone → 通用，勾选「接入 Wi-Fi 时显示此 iPhone」，点击「应用」。两台设备连接同一 Wi-Fi 后再拔线。'):t('在 Apple 设备或 iTunes 中开启 Wi-Fi 同步并应用。电脑和手机连接同一 Wi-Fi 后再拔线。')
 const service=mac?t('确认访达能看到 iPhone，退出主屏幕编辑，再拔插数据线。仍失败时重启手机和 Mac。'):t('在 Apple 设备或 iTunes 中确认能看到手机。检查 Apple Mobile Device Service 是否运行，缺失时修复或重新安装 Apple 设备。')
 const titles={
  guide:t('连接 iPhone'), missing:t('未找到 iPhone'), multiple:t('检测到多台设备，请按名称选择后读取'),
  locked:t('请先解锁 iPhone'),trust:t('尚未获得 iPhone 的信任'), timeout:t('读取超时'),
  transport:t('设备连接已中断'),service:t('无法启动 iPhone 桌面服务'),access:t('设备访问被拒绝'),
  library:t('未能读取应用清单，回收区可能不完整'),read:t('读取设备失败'),storage:t('本地数据无法读写')
 }
 if(issue==='multiple')refreshDevices()
 const storage=issue==='storage'
 $('connectionTitle').textContent=titles[issue]||titles.read
 const steps=storage?[t('退出其他 AoSorter 窗口，检查用户目录的写入权限和剩余空间。请保留原数据，仍失败时联系支持。'),recovery?t('已进入安全模式，只能试排示例。修复后重试，原设置和备份不会被覆盖。'):'']:
  [usb,...(['guide','missing','multiple','trust','locked'].includes(issue)?[]:[service]),
   ...($('channel').value.startsWith('Network')||issue==='guide'?[wifi]:[]),
   t('选择与连接方式一致的 USB 或 Wi-Fi，再读取设备。重新读取会替换当前预览。')]
 $('connectionSteps').replaceChildren(...steps.filter(Boolean).map(text=>{const li=document.createElement('li');li.textContent=text;return li}))
 if($('channel').value.endsWith(':iPad')||!$('channel').value.includes(':')&&data?.tablet){
  for(const el of [$('connectionTitle'),...$('connectionSteps').children])el.textContent=el.textContent.replaceAll('iPhone','iPad')
 }
 $('connectionCode').textContent=detail
 $('connectionUSB').hidden=storage||$('channel').value.startsWith('USB')
 $('connectionRetry').hidden=storage&&!recovery
 $('connectionRetry').textContent=storage?t('重试'):t('读取设备')+' · '+($('channel').value.startsWith('USB')?'USB':'Wi-Fi')
 $('connectionRetry').onclick=async()=>{
   connectionBox.close()
   if(storage){
     const lang=await call(t('重试'),'retry_storage')
     if(!lang)return explainConnection('storage')
     locale=lang;translateTemplate()
     await show(await call(t('载入示例…'),'load','demo'))
     if(!data?.recovery)prepareService()
     return
   }
   if(channelPicker.value==='demo')selectDevice(channelPicker.querySelector('[data-device]')?.value||'Network')
   $('load').click()
 }
 if(!connectionBox.open)connectionBox.showModal()
 checkUsb(issue)
}
$('connectionUSB').onclick=async()=>{
 connectionBox.close()
 const target=channelPicker.value.replace('Network','USB').replace('demo','USB')
 await refreshDevices()
 if(target.includes(':')&&!Array.from(channelPicker.options).some(o=>o.value===target)){
  note(t('请读取当前设备'));return
 }
 // Keep a generic USB request generic. The backend rejects ambiguous reads.
 explicitTransport=target==='USB'
 selectDevice(target)
 if(data)render()
 $('load').click()
}
$('connectionClose').onclick=()=>connectionBox.close()
$('connectionHelp').onclick=()=>explainConnection(data?.recovery?'storage':data?.libraryError?'library':'guide')
