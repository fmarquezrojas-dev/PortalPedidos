"""Conciliación SQL de la copia final. Los rechazos previstos tienen un recibo sin reserva."""
from laboratorio import ROOT, OUT, connect, d, write
import json

def load(name):
    return json.loads((OUT/(name+'.json')).read_text(encoding='utf8'))

def reconcile():
    connect('despues')
    sql=(ROOT/'performance/data/integrity.sql').read_text(encoding='utf8')
    target="IIF(o.Status='Draft' AND m.Id IS NULL AND r.Id IS NULL,0,"
    assert sql.count(target)==1
    sql=sql.replace(target,"""IIF((o.Status='Draft' AND m.Id IS NULL AND r.Id IS NULL) OR
        (o.Status='Rejected' AND m.Status='Rejected' AND r.Status='Rejected' AND
        m.IdempotencyKey=o.Id AND r.IdempotencyKey=o.Id AND m.PayloadHash=r.PayloadHash
        AND m.PayloadJson=r.RequestJson AND o.ExternalOrderId IS NULL),0,""")
    counts=json.loads(d.execute_sql("DECLARE @before bigint = 0;\n"+sql))
    assert not any(counts[key] for key in ['financialErrors','mismatches','stockErrors','excessReservations','duplicateReceipts','duplicateMessages']), counts
    assert counts['messages']==counts['receipts']
    counts['erp']=d.sql("""SELECT COUNT(*) decided, SUM(IIF(ResultCode='INSUFFICIENT_STOCK',1,0)) shortage
        FROM ErpSimulatorDockerDemo.dbo.ErpOrderReceipts WHERE Status IN ('Accepted','Rejected')""")[0]
    assert counts['erp']['decided']==counts['receipts']
    counts['portalMigrations']=d.sql('SELECT COUNT(*) n FROM __EFMigrationsHistory')[0]['n']
    counts['erpMigrations']=d.sql('SELECT COUNT(*) n FROM ErpSimulatorDockerDemo.dbo.__EFMigrationsHistory')[0]['n']
    write('conciliacion',counts)
    # Cohortes separadas. El intento de edición no incrementa el denominador de altas.
    pilot={}
    for stage in ('antes','despues'):
        sample=load(stage+'-mvc')
        saved=int(sample['create']['details'] and len(sample['create']['firstRows'])==1)
        pilot[stage]=dict(unrelatedReservation=dict(uniqueNewDrafts=1,firstSaves=saved,
            unnecessaryReviews=1-saved,edits=1,firstEdits=int(sample['edit']['details'])),
            shortageTest=dict(submissionAttempts=1,blockedBeforeQueue=int(sample['shortage']['status']==409)))
    pilot['despues']['allDecisions']=counts['erp']
    pilot['despues']['automatedCorrectionSeconds']=load('visual')['correctionSeconds']
    write('piloto',pilot)
    print(counts)
if __name__=='__main__':
    reconcile()
