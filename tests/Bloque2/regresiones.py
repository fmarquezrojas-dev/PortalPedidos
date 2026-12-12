"""Aísla cada causa de bloqueo con un borrador válido y el POST de un formulario abierto."""
from concurrent.futures import ThreadPoolExecutor
from html import unescape
import json

import laboratorio as lab
from casos import change, data, d, effects, option, save, session, submission, submit, sync, wait_order
from measure import consistent


def run():
    lab.connect('regresiones')
    seller = session()
    code = 'TP0080'
    change("""UPDATE ErpStocks SET OnHand=5 WHERE ItemCode='TP0080';
              UPDATE ErpItems SET UnitPrice=32 WHERE Code='TP0080';""")
    oid = save(seller, data(seller, [(code, 5)]))
    original = d.order_state(oid)
    assert original[0]['Subtotal'] == 160
    post = submission(seller, oid)
    results = {}

    def blocked(reason, message, status, available):
        stock = option(seller, 'Products', code)['stock']
        assert stock['status'] == status and stock.get('available') == available
        http, _, html = submit(seller, oid, post)
        assert http == 409 and message in unescape(html), (reason, http)
        assert d.order_state(oid) == original
        ledger = effects(oid, code)
        assert ledger == dict(messages=0, receipts=0, reserved=0)
        results[reason] = dict(http=http, status=status, available=available,
                               draftUnchanged=True, **ledger)

    change("UPDATE ErpStocks SET OnHand=0 WHERE ItemCode='TP0080'")
    blocked('zero', 'Faltan 5', 'fresh', 0)
    change("UPDATE ErpStocks SET OnHand=3.9 WHERE ItemCode='TP0080'")
    blocked('fraction', 'Faltan 2', 'fresh', 3)
    change("UPDATE ErpStocks SET OnHand=5 WHERE ItemCode='TP0080'")
    # Simular una fila local perdida y otra antigua sin tocar el reloj del equipo.
    where = " WHERE ProductId=(SELECT Id FROM Products WHERE ExternalCode='TP0080')"
    d.execute_sql("DELETE FROM InventorySnapshots" + where)
    blocked('missing', 'Sin registro de inventario', 'missing', None)
    sync()
    d.execute_sql("UPDATE InventorySnapshots SET ObservedAtUtc=DATEADD(minute,-6,SYSUTCDATETIME())" + where)
    blocked('stale', 'Lectura vencida', 'stale', None)
    sync()

    change("UPDATE ErpCustomers SET Active=0 WHERE Code='TC0002'")
    blocked('inactiveCustomer', 'Cliente no disponible', 'fresh', 5)
    change("UPDATE ErpCustomers SET Active=1 WHERE Code='TC0002'")
    # Un borrador previo a RecordReviewedUnit carece de unidad acreditada.
    d.execute_sql(f"UPDATE SalesOrderLines SET UnitCode=NULL WHERE OrderId='{oid}'")
    blocked('legacy', 'unidad sin verificar', 'fresh', 5)
    save(seller, data(seller, [(code, 5)], edit=oid), edit=True)
    assert d.sql(f"SELECT UnitCode FROM SalesOrderLines WHERE OrderId='{oid}'") == [{'UnitCode': 'UND'}]
    post = submission(seller, oid)

    change("UPDATE ErpItems SET UnitPrice=34 WHERE Code='TP0080'")
    blocked('newPrice', '+10.00', 'fresh', 5)
    editing = data(seller, [(code, 5)], edit=oid)
    assert editing['AcceptCurrentPrices'] == 'true'
    change("UPDATE ErpItems SET UnitPrice=35 WHERE Code='TP0080'")
    path = '/Orders/Edit/' + oid
    http, url, html = seller.request(path, editing)
    assert http == 200 and path in url and '+5.00' in unescape(html)
    assert d.order_state(oid) == original
    refreshed = d.Form(html)
    for key in ('CatalogVersion', 'CustomerProof', 'Lines[0].Proof', 'RowVersion'):
        editing[key] = refreshed.inputs[key]
    editing.pop('AcceptCurrentPrices')
    assert path in seller.request(path, editing)[1] and d.order_state(oid) == original
    editing['AcceptCurrentPrices'] = 'true'
    save(seller, editing, edit=True)
    assert d.order_state(oid)[0]['Subtotal'] == 175
    results['secondChange'] = dict(initial=160, reviewed=170, beforeAcceptance=160, accepted=175)

    # Dos sesiones del mismo propietario confirman el mismo pedido con la misma RowVersion.
    sessions = [seller, session()]
    forms = [submission(s, oid) for s in sessions]
    assert forms[0]['RowVersion'] == forms[1]['RowVersion']
    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(submit, s, oid, fields) for s, fields in zip(sessions, forms)]
        for job in jobs:
            assert '/Orders/Details/' in job.result()[1]
    assert wait_order(oid) == 'Confirmed'
    final = effects(oid, code)
    assert final == dict(messages=1, receipts=1, reserved=5)
    sync()
    assert option(seller, 'Products', code)['stock']['available'] == 0
    results['exact'] = dict(posts=2, quantity=5, remaining=0, **final)

    # El interruptor de reversión debe materializar una foto equivalente una sola vez.
    full = sync(full=True)
    normal = sync()
    assert full['before']['v'] == normal['after']['v']
    assert full['updated'] == dict(clients=510, products=530, inventory=530)
    assert not any(normal['updated'].values())
    results['reconciliation'] = dict(forced=full['updated'], automatic=normal['updated'])
    query = (lab.ROOT/'performance/data/integrity.sql').read_text(encoding='utf8')
    counts = json.loads(d.execute_sql("DECLARE @before bigint = 0;\n" + query))
    assert consistent(counts) and counts['confirmed'] == counts['orders'] == 1
    results['integrity'] = counts
    lab.write('regresiones', results)
    print('Regresiones verificadas', list(results))


if __name__ == '__main__':
    run()
