import { get, post, fields, success, validate } from './session.js';

function search(entity, prefix, offset) {
    const name = 'search' + entity;
    const path = '/Orders/Search' + entity + '?term=' + prefix + '&offset=' + offset;
    const res = get(path, name, '"items"', false);
    const page = res.json();
    const correct = page.items.length === 20 && page.items.every((item, i) =>
        item.id && item.code === prefix + String(offset + i + 1).padStart(5, '0'));
    validate(correct && page.hasMore === true, name + 'Page', res.status);
    success(name, res.timings.duration);
    return page.items[(__VU + __ITER) % page.items.length];
}

export function capture(stopAfter) {
    const offset = ((__VU + __ITER) % 3) * 20;
    const customer = search('Customers', 'PC', offset);
    const product = search('Products', 'PP', offset);
    if (stopAfter === 'search') return;
    const form = get('/Orders/Create', 'newForm', 'id="order-lines"', false);
    const data = fields(form, ['DraftId', 'CatalogVersion', 'RequestedDate']);
    // Evitar que la fecha se venza entre el guardado y el envío a medianoche.
    const tomorrow = new Date(data.RequestedDate + 'T00:00:00Z');
    tomorrow.setUTCDate(tomorrow.getUTCDate() + 1);
    data.RequestedDate = tomorrow.toISOString().slice(0, 10);
    const id = data.DraftId;
    const target = '/Orders/Details/' + id;
    const line = { CustomerId: customer.id, CustomerProof: customer.proof,
        'Lines[0].Proof': product.proof, 'Lines[0].ProductId': product.id,
        'Lines[0].QuotedPrice': String(product.unitPrice), 'Lines[0].Quantity': '1' };
    if (!post('/Orders/Create', 'create', { ...data, ...line }, target)) return;
    if (stopAfter === 'create') {
        get(target, 'detail', 'Editar borrador');
        return;
    }

    const edit = get('/Orders/Edit/' + id, 'editForm', 'name="AcceptCurrentPrices"', false);
    const changes = fields(edit, ['DraftId', 'RowVersion', 'CatalogVersion', 'RequestedDate']);
    validate(edit.body.includes(product.code) && changes.DraftId === id, 'savedDraft', edit.status);
    if (!post('/Orders/Edit/' + id, 'edit', { ...changes, ...line,
        CustomerProof: edit.html().find('input[name="CustomerProof"]').attr('value'),
        'Lines[0].Proof': edit.html().find('input[name="Lines[0].Proof"]').attr('value'), 'Lines[0].Quantity': '2',
        AcceptCurrentPrices: 'true' }, target)) return;
    if (stopAfter === 'edit') {
        get(target, 'detail', 'Editar borrador');
        return;
    }
    const review = get('/Orders/Submit/' + id, 'review', 'name="ConfirmSubmission"', false);
    const submission = fields(review, ['Id', 'RowVersion']);
    validate(submission.Id === id && submission.RowVersion !== changes.RowVersion, 'savedEdit', review.status);
    if (post('/Orders/Submit/' + id, 'submit', { ...submission, ConfirmSubmission: 'true' }, target))
        get(target, 'detail', 'Historial de estados');
}

export function listOrders() {
    const orders = get('/Orders', 'orders', '/Orders/Details/');
    const match = orders.body.match(/\/Orders\/Details\/([\da-f-]{36})/i);
    validate(match, 'orderLink', orders.status);
    get('/Orders/Details/' + match[1], 'detail', 'Historial de estados');
}

export function monitor() {
    const page = get('/Integration', 'monitor', 'monitor-table', false);
    const match = page.body.match(/\/Integration\/Details\/([\da-f-]{36})/i);
    validate(match, 'messageLink', page.status);
    get('/Integration/Details/' + match[1], 'integration', 'Seguimiento de env');
}
