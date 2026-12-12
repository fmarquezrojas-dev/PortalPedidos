"""Valida las evidencias del bloque sin Docker, acceso a datos ni escrituras."""
from resumen import OUT, read
from measure import consistent


def performance():
    for stage in ('antes', 'despues'):
        for profile in ('base', 'compacto'):
            for i in range(4):
                key = f'{stage}-{profile}-k6-{i}'
                r = read(key)
                m = r['metrics']
                assert r['round'] == i and r['exit'] == 0 and not m['checks']['fails'], key
                assert m['http_req_failed']['rate'] < 0.01, key
                for name in ('clientes', 'productos', 'nuevo', 'catalogo', 'pedidos', 'directorio'):
                    op = m['ms_'+name]
                    assert op['count'] == (75 if i else 3), (key, name)
                    limit = 500 if name in ('clientes', 'productos') else 800
                    assert not i or op['p(95)'] < limit, (key, name)
            rows = read(stage+'-repeticiones') if profile == 'base' else read(stage+'-grande')['repeat']
            assert len(rows) == 3
            for row in rows:
                assert row['before']['v'] == row['after']['v'] and row['before']['ok'] < row['after']['ok']
                probe, = [p for p in row['probes'] if p['op'] == 'sync']
                if stage == 'despues':
                    assert not any(row['updated'].values()) and probe['Saved'] == 1
                else:
                    assert all(row['updated'].values()) and probe['Saved'] > 1
        lines = read(stage+'-lineas')
        assert set(lines) == {'1','20','100'}
        assert len({r['commands']['max'] for r in lines.values()}) == 1
        for row in lines.values():
            assert row['commands']['count'] == 30 and row['commands']['avg'] == row['commands']['max']
            assert len(row['rounds']) == 3 and all(r['count'] == 10 for r in row['rounds'])
        writes = read(stage+'-escrituras')
        assert [r['round'] for r in writes] == [0, 1, 2, 3]
        for row in writes[1:]:
            for name, limit in [('saveAndDetails', 1000), ('queueAndDetails', 1500)]:
                assert row[name]['count'] == 10 and row[name]['p95'] < limit
            assert row['decision']['count'] == 10
    mixed = read('mixto')
    assert mixed['warmup']['round'] == 0 and [r['round'] for r in mixed['rounds']] == [1, 2, 3]
    for row in mixed['rounds']:
        assert not row['failed'] and row['unexpectedRate'] < 0.01 and not row['missed'] and row['exit'] == 0
        assert consistent(row['integrity']) and row['integrity']['confirmed'] == row['integrity']['created'] > 0
        for op, limit in [('searchCustomers',500), ('searchProducts',500), ('orders',800),
                          ('detail',800), ('create',1000), ('edit',1000), ('submit',1500)]:
            assert row['p95ms'][op] < limit, (row['round'], op)


def functional():
    for stage in ('antes', 'despues'):
        mvc = read(stage+'-mvc')
        for op in ('create', 'edit'):
            assert mvc[op]['details'] == (stage == 'despues')
        assert mvc['shortage']['status'] == 409 and not mvc['shortage']['messages']
        assert not mvc['shortage']['receipts'] and float(mvc['shortage']['reserved']) == 0
    review = read('final-revision')
    assert review['concurrentCreate'] == 1 and review['review']['blocked']
    assert review['review']['shortages'] == [2,4] and review['review']['delta'] == 10
    assert review['review']['acceptedSubtotal'] == 170 and review['review']['inactive'] == 1
    extra = read('regresiones')
    for issue in ('zero', 'fraction', 'missing', 'stale', 'inactiveCustomer', 'legacy', 'newPrice'):
        row = extra[issue]
        assert row['http'] == 409 and row['draftUnchanged'] and not row['messages'] and not row['receipts']
        assert float(row['reserved']) == 0
    exact = extra['exact']
    assert exact['posts'] == 2 and exact['messages'] == exact['receipts'] == 1
    assert float(exact['reserved']) == exact['quantity'] and exact['remaining'] == 0
    assert extra['secondChange'] == dict(initial=160, reviewed=170, beforeAcceptance=160, accepted=175)
    assert extra['reconciliation']['forced'] == dict(clients=510, products=530, inventory=530)
    assert not any(extra['reconciliation']['automatic'].values())
    assert consistent(extra['integrity']) and consistent(read('conciliacion'))
    comp = read('despues-competencia')
    assert comp['decisions'] == ['Confirmed','Rejected'] and not comp['negative'] and comp['reservedDelta'] == 2
    assert comp['changedDuringCopy'] == 409 and comp['originPreserved'] and comp['oneCopy']
    capture = read('despues-captura')
    assert capture['anonymousChecks'] == 8 and not capture['errors'] and capture['conflict'] == 409
    assert read('despues-acceso')['openFormDenied']
    assert all(v['http'] == 409 and not v['outbox'] for v in capture['portfolio'].values())
    lost = capture['lostResponse']
    assert lost['observedUncertain'] and float(lost['stockAfter']['Reserved']) - float(lost['stockBefore']['Reserved']) == 7
    assert all(lost['totalsAfter'][k] == v+1 for k,v in lost['totalsBefore'].items())
    visual = read('visual')
    assert not visual['errors'] and len(visual['checks']) == 8 and not any(c['internalOverflow'] for c in visual['checks'])
    cases = read('final-interfaz')['cases']
    assert {(c['width'], c['theme']) for c in cases} == {(w,t) for w in (390,1440) for t in ('light','dark')}
    assert all(c['keyboard'] and c['offline'] and c['reopen'] and c['submitDisabled'] for c in cases)


def catalog():
    before, after = read('antes-grande'), read('despues-grande')
    for sample in (before, after):
        assert len(sample['long']) == 2 and sample['compactBytes'] < 2097152 < sample['longBytes'] <= 4194304
        assert sample['compact']['exit'] == 0
    for r in before['long']:
        assert r['exit'] and r['before'] == r['after'] and 'HttpRequestException ConfigurationLimitExceeded' in r['exception']
    for r in after['long']:
        assert not r['exit'] and (r['after']['c'], r['after']['p'], r['after']['i']) == (5000, 10000, 10000)
    invalid = read('transporte')[1]
    assert 'CATALOG_INVALID' in invalid['codes'] and invalid['before'] == invalid['after']
    # Los dos cambios aditivos se aplican juntos al repetir desde el árbol terminado.
    migration = read('migracion-final' if (OUT/'migracion-final.json').exists() else 'migracion-transporte')
    assert migration['unchanged'] and len(migration['migrations']) == 11
    for name in ('antes-atomicidad', 'regresiones-atomicidad'):
        atomic = read(name)
        for key, code in [('olderTime','CATALOG_OLDER_SNAPSHOT'), ('olderVersion','CATALOG_OLDER_VERSION'),
                          ('incomplete','CATALOG_INVALID'), ('concurrentLock','CATALOG_SYNC_BUSY'),
                          ('outage409','ERP_CONNECTION_FAILED')]:
            r = atomic[key]
            assert code in r['codes'] and r['exit'] and r['before'] == r['after'] and not any(r['updated'].values()), key
        recovered = atomic['recovered']
        assert recovered['receipts'] == recovered['messages'] == 1 and float(recovered['reserved']) == 2


if __name__ == '__main__':
    for check in (performance, functional, catalog):
        check()
        print(check.__name__, 'OK')
