import sys
from playwright.sync_api import sync_playwright
import main
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge' if sys.platform=='win32' else 'chrome')
 p=b.new_page(viewport=dict(width=1010,height=720))
 p.set_default_timeout(5000)
 p.set_content(main.html())
 ev=p.evaluate
 ev("""()=>{window.sent=[];window.pywebview={api:{release_info:()=>({version:'0.0.32',newer:true,notes:{zh:'新版本说明'}}),send_feedback:s=>{sent.push(s);return true},install_release:v=>{sent.push(v);return false}}}}""")
 p.click('#feedbackBtn')
 p.fill('#feedbackText',' 123456789 ')
 assert p.is_disabled('#sendFeedback')
 p.click('#cancelFeedback')
 assert ev('sent.length')==0
 p.click('#feedbackBtn');p.fill('#feedbackText','一二三四五六七八九十')
 assert not p.is_disabled('#sendFeedback')
 p.click('#sendFeedback')
 assert ev('sent')==['一二三四五六七八九十']
 p.click('#checkRelease')
 assert p.inner_text('#releaseNotes')=='新版本说明'
 assert ev("updateButton.classList.contains('hasUpdate')")
 p.click('#installNow')
 assert ev('sent[1]')=='0.0.32' and not ev("document.querySelector('header').inert")
 b.close()
 print('feedback and update UI OK')
