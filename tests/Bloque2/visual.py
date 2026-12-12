"""Comprueba el ancho de cada contenedor y la corrección explícita en la UI desplegada."""
from revision import *
from capture_browser import save as click_save

def fit(page):
    assert page.locator('table.order-review-table').count()==1
    assert page.evaluate("""() => document.documentElement.scrollWidth<=innerWidth &&
        [...document.querySelectorAll('.table-responsive')].every(el=>el.scrollWidth<=el.clientWidth+1)""")

def run():
    change("""UPDATE ErpItems SET UnitPrice=34 WHERE Code='TP0060';
        UPDATE ErpCustomers SET Active=1 WHERE Code='TC0060'""")
    rows=d.sql("""SELECT TOP(1) o.Id FROM SalesOrders o JOIN SalesOrderLines l ON l.OrderId=o.Id
          WHERE o.Status='Draft' AND o.CustomerCode='TC0060' AND o.Subtotal=480 AND l.ItemCode='TP0060'
          ORDER BY o.PublicNumber DESC""")
    oid=str(uuid.UUID(rows[0]['Id']))
    errors=[]
    visual=[]
    with chromium(d) as browser:
        page=login(browser,d,'vendedor',errors)
        for width,height in [(1440,960),(390,844)]:
            for theme in ('light','dark'):
                page.set_viewport_size(dict(width=width,height=height))
                page.evaluate("mode=>localStorage.setItem('portalpedidos.theme',mode)",theme)
                for action in ('Submit','Edit'):
                    page.goto('/Orders/'+action+'/'+oid)
                    expect(page.locator("tbody")).to_contain_text("Faltan 2")
                    expect(page.locator("tbody")).to_contain_text("Faltan 4")
                    expect(page.locator("tbody")).to_contain_text("+10.00")
                    fit(page)
                    if action=='Submit':
                        expect(page.locator('tbody [autofocus]')).to_be_focused()
                        expect(page.get_by_role('button',name='Confirmar envío')).to_be_disabled()
                    page.screenshot(path=str(lab.OUT/f'verificado-{action}-{theme}-{width}.png'),full_page=True)
                    visual.append(dict(width=width,theme=theme,action=action,internalOverflow=False))
        # No aplicar ningún ajuste de oficio. El vendedor retira dos líneas y reduce una.
        start=time.perf_counter()
        page.locator('.remove-line').last.click()
        page.locator('.remove-line').last.click()
        page.locator('.line-quantity').last.fill('3')
        expect(page.locator('#order-subtotal')).to_have_text('266.00')
        assert not page.locator('#AcceptCurrentPrices').is_checked()
        assert click_save(page)==302
        corrected=round(time.perf_counter()-start,3)
        assert d.order_state(oid)[0]['Subtotal']==266
        page.goto('/Orders/Submit/'+oid)
        expect(page.get_by_role('button',name='Confirmar envío')).to_be_enabled()
        assert not errors
    write('visual',dict(checks=visual,correctionSeconds=corrected,correctedSubtotal=266,errors=errors))

if __name__=='__main__':
    lab.connect('despues')
    run()
