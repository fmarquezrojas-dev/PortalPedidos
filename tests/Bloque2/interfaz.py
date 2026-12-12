from casos import *
from capture_browser import chromium, login, choose, save as click_save, expect
from pathlib import Path

def run(stage):
    sync()
    errors=[]
    results=[]
    with chromium(d) as browser:
        page=login(browser,d,'vendedor',errors)
        for width,height in [(1440,960),(390,844)]:
            for theme in ('light','dark'):
                page.set_viewport_size(dict(width=width,height=height))
                page.evaluate("mode=>localStorage.setItem('portalpedidos.theme',mode)",theme)
                page.goto('/Orders/Create')
                expect(page.locator('html')).to_have_attribute('data-bs-theme',theme)
                choose(page,None,'TC0002')
                choose(page,0,'TP0003')
                quantity=page.locator('.line-quantity').first
                quantity.fill('1000')
                stock=page.locator('.line-stock').first
                expect(stock).to_contain_text('Disponibles 1000 UND')
                expect(stock).not_to_contain_text('Faltan')
                page.locator('#add-order-line').click()
                row=page.locator('.order-line').last
                row.locator('.capture-search').fill('TP0003')
                expect(row.locator('select option').last).to_contain_text('TP0003')
                row.locator('select').press('ArrowDown')
                expect(page.locator('.order-line')).to_have_count(1)
                expect(quantity).to_have_value('1001')
                expect(stock).to_contain_text('Faltan 1')
                page.locator('#add-order-line').click()
                choose(page,1,'TP0004')
                page.locator('.remove-line').last.click()
                expect(stock).to_contain_text('Faltan 1')
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                page.context.set_offline(True)
                page.locator('#save-draft').click()
                expect(quantity).to_have_value('1001')
                page.context.set_offline(False)
                oid=page.locator('#DraftId').input_value()
                assert click_save(page)==302
                page.goto('/Orders/Edit/'+oid)
                expect(stock).to_contain_text('Faltan 1')
                page.screenshot(path=str(lab.OUT/f'{stage}-{theme}-{width}.png'),full_page=True)
                page.goto('/Orders/Submit/'+oid)
                expect(page.get_by_role('button',name='Confirmar envío')).to_be_disabled()
                expect(page.locator('tbody')).to_contain_text('Faltan 1')
                assert effects(oid,'TP0003')['reserved']==0
                results.append(dict(width=width,theme=theme,shortage=1,duplicate=True,offline=True,
                    keyboard=True,remove=True,reopen=True,submitDisabled=True,reserved=0))
        assert not errors,errors
        write(stage+'-interfaz',dict(browser=browser.version,cases=results))
if __name__=='__main__':
    lab.connect(sys.argv[1])
    run(sys.argv[2])
