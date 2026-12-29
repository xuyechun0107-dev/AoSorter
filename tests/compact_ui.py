"""Exercise both category views with a synthetic phone and isolated preferences."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

from playwright.sync_api import sync_playwright

import classify, main, scenes
from i18n import LANGS, tr


def icon(i):
    return dict(displayName=f'App {i}', bundleIdentifier=f'example.synthetic.app{i}')


def open_page(browser, errors):
    api = main.API()
    # The desktop API owns its own asyncio loop, separate from Playwright's.
    with ThreadPoolExecutor(max_workers=1) as worker:
        response = worker.submit(api.load, 'USB').result()
    assert response['ok'], response
    page = browser.new_page(viewport=dict(width=1520, height=870), offline=True)
    page.set_default_timeout(6000)
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    for name in ('arrange', 'remember', 'save_settings', 'set_language', 'validate_edit'):
        page.expose_function('mock_' + name, getattr(api, name))
    page.set_content(main.html(api._language))
    page.evaluate("""d => {
        window.pywebview = {api: {
          arrange:mock_arrange, remember:mock_remember, save_settings:mock_save_settings,
          set_language:mock_set_language, validate_edit:mock_validate_edit,
          pictures:async ()=>({ok:true,data:{icons:{},tones:{}}})
        }}
        return show(d)
    }""", response['data'])
    return page


def check(page, lang, mode, expected):
    metrics = page.evaluate("""() => {
        const bar=$('categoryMode'), buttons=[...bar.children], [a,b]=buttons.map(v=>v.getBoundingClientRect())
        return {
            labels:buttons.map(v=>v.textContent),
            active:buttons.filter(v=>v.classList.contains('active')).map(v=>v.dataset.mode),
            pressed:buttons.filter(v=>v.getAttribute('aria-pressed')==='true').map(v=>v.dataset.mode),
            fits:a.top===b.top && a.bottom===b.bottom && a.right<=b.left && b.right<=innerWidth &&
                 a.width>0 && b.width>0 && [bar,...buttons].every(v=>v.scrollWidth<=v.clientWidth+1 && v.scrollHeight<=v.clientHeight+1),
            counts:[...document.querySelectorAll('#groups .group')].map(v=>[v.childNodes[1].textContent, Number(v.lastChild.textContent)])
        }
    }""")
    assert metrics['labels'] == [tr(lang, label) for label in ('精简分类', '详细分类')], metrics
    assert metrics['active'] == metrics['pressed'] == [mode], metrics
    assert metrics['fits'], (lang, page.viewport_size, metrics)
    counts = Counter(expected if mode == 'detailed' else [scenes.COMPACT[c] for c in expected])
    assert len(metrics['counts']) == (12 if mode == 'compact' else 28)
    assert dict(metrics['counts']) == {tr(lang, key): count for key, count in counts.items()}, metrics


def select_mode(page, mode):
    page.click(f'#categoryMode button[data-mode="{mode}"]')
    page.evaluate('saving')


def preview(page, mode):
    page.click('#generate')
    page.wait_for_function("!!scenePlan && !pending && $('busy').hidden")
    result = page.evaluate("""() => ({
        pages:plan.length-1, groups:plan.flat().filter(x=>x.autoName).map(x=>x.autoName),
        correct:plan.flat().filter(x=>x.members).every(x=>x.members.every(k=>groupFor(k)===x.autoName)),
        preserved:JSON.stringify(plan.slice(0,2))===JSON.stringify(data.pages.slice(0,2)),
        all:JSON.stringify(plan.flat().flatMap(x=>x.members||[x]).sort())===JSON.stringify(data.pages.flat().sort())
    })""")
    assert result['correct'] and result['preserved'] and result['all'], result
    expected = '医疗健康' if mode == 'detailed' else '生活服务'
    assert expected in result['groups']
    return result


with TemporaryDirectory() as tmp, ExitStack() as context, sync_playwright() as pw:
    home = Path(tmp) / 'Backups'
    context.enter_context(patch.object(main.device, 'HOME', home))
    phone = 'synthetic-compact-ui'
    categories = ['社交'] + classify.CATEGORIES * 6
    icons = [icon(i) for i in range(len(categories))]
    state = [[icon('dock')], icons[:1], *[icons[i:i + 24] for i in range(1, len(icons), 24)]]
    prefs = main.API()._prefs
    for entry, category in zip(icons, categories):
        prefs.set(phone, entry['bundleIdentifier'], category)
    for name, value in [('capture', (state, phone, '18', 'mock')), ('installed', {}), ('store_metadata', {})]:
        context.enter_context(patch.object(main.device, name, AsyncMock(return_value=value)))
    context.enter_context(patch.object(main.device, 'connect', side_effect=AssertionError('No device I/O')))
    context.enter_context(patch('urllib.request.urlopen', side_effect=AssertionError('No network I/O')))
    browser = pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome', headless=True)
    errors = []
    page = open_page(browser, errors)
    check(page, 'zh', 'compact', categories)
    for lang in LANGS:
        page.select_option('#language', lang)
        page.wait_for_function('lang=>locale===lang && !languagePicker.disabled', arg=lang)
        for width, height in ((1010, 720), (1520, 870)):
            page.set_viewport_size(dict(width=width, height=height))
            for selection in ('detailed', 'compact'):
                select_mode(page, selection)
                check(page, lang, selection, categories)

    select_mode(page, 'detailed')
    page.locator('#groups .group').first.click()
    # The first app stays on the preserved Home Screen. Change the next one.
    page.locator('#groups .chip').nth(1).click()
    assert page.input_value('#cat') == '社交'
    page.select_option('#cat', '医疗健康')
    page.wait_for_function("app('2-0').cat==='医疗健康' && $('busy').hidden")
    page.evaluate('saving')
    categories[1] = '医疗健康'
    check(page, lang, 'detailed', categories)
    select_mode(page, 'compact')
    assert page.input_value('#cat') == '医疗健康'
    assert page.locator('#cat optgroup').count() == 12
    check(page, lang, 'compact', categories)
    small = preview(page, 'compact')
    select_mode(page, 'detailed')
    assert page.evaluate("pending && $('apply').disabled")
    full = preview(page, 'detailed')
    assert small['pages'] < full['pages'] and len(small['groups']) < len(full['groups']), (small, full)
    page.close()

    for mode in ('detailed', 'compact'):
        page = open_page(browser, errors)
        check(page, lang, mode, categories)
        assert page.evaluate("app('2-0').cat==='医疗健康' && app('2-0').source==='手动指定'")
        if mode == 'detailed':
            select_mode(page, 'compact')
        page.close()
    # A saved configuration from before this setting existed should stay detailed.
    main.API()._settings.save(phone, state, dict(packing='pairs'))
    page = open_page(browser, errors)
    check(page, lang, 'detailed', categories)
    assert page.input_value('#packing') == 'pairs'
    browser.close()
    assert not errors, errors
    print('9 locales, 2 viewports, exclusive buttons, 28/12 groups, manual choice and restarts passed')
    print('Synthetic 169 apps, detailed/compact pages', full['pages'], small['pages'],
          'folders', len(full['groups']), len(small['groups']))
