// Only bind the initial template. Device labels and names entered later are data.
function t(key,...args){
 if(typeof key==='string'&&key.startsWith('custom:'))return key.slice(7)
 const value=lexicon[key]?.[localeKeys.indexOf(locale)-1]??key
 return args.length?value.replace(/\{(\d+)\}/g,(_,i)=>String(args[i])):value
}
const languagePicker=document.getElementById('language')
const staticLabels=[]
for(const el of document.body.querySelectorAll('*')){
 if(el.closest('script,style,#language option,svg'))continue
 for(const node of el.childNodes){
  if(node.nodeType!==Node.TEXT_NODE)continue
  const value=node.nodeValue,key=value.trim()
  if(/[\u3400-\u9fff]/.test(key))staticLabels.push(()=>{node.nodeValue=value.replace(key,()=>t(key))})
 }
 for(const attr of ['title','placeholder','aria-label']){
  const key=el.getAttribute(attr)
  if(key)staticLabels.push(()=>el.setAttribute(attr,t(key)))
 }
}
function translateTemplate(){
 document.documentElement.lang=locale==='zh'?'zh-CN':locale
 languagePicker.value=locale
 for(const update of staticLabels)update()
}
function translateLayout(pages,folders){
 function update(item){
  if(item?.autoName)item.name=(locale==='zh'?zhFolders[item.autoName]??item.autoName:t(item.autoName))
 }
 for(const row of pages)for(const item of row)update(item)
 for(const group of folders){
  if(group.item?.autoName){update(group.item);group.name=group.item.name}
 }
}
function translateItems(){
 for(const item of Object.values(data.items))if(item.nameKey)item.name=t(item.nameKey)
}
translateTemplate()
languagePicker.onchange=async()=>{
 const next=languagePicker.value
 if(next===locale)return
 languagePicker.disabled=true
 try{
  const api=window.pywebview?.api
  if(api?.set_language){
   const result=await api.set_language(next)
   if(!result.ok)throw Error(result.error)
  }
 }catch(e){
  languagePicker.value=locale
  note(t('语言设置未保存'),true)
  return
 }finally{languagePicker.disabled=false}
 locale=next
 translateTemplate()
 renderService()
 if(!data)return
 if(frequencyState==='failed')frequencyError=''
 translateItems()
 translateLayout(plan,parkedFolders)
 for(const snapshot of [...past,...future,lastLayout]){
  if(snapshot)translateLayout(snapshot.pages,snapshot.folders)
 }
 render()
 note(t('已切换语言'))
}
