"""洽谈转交。业务写入与关联状态变更共享一个事务。"""

from domain.approaches import ApproachesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'approaches'
COMMAND = 'introduce'
TITLE = '洽谈转交'
INPUTS = {
    'contact': 'str',
    'ticket': 'str',
    'offer': 'str',
    'day': 'int',
}
OUTPUTS = ['basis_points']


def apply(_u, body):
    shape(body, INPUTS)
    contact = check('contact', body['contact'], str)
    ticket = check('ticket', body['ticket'], str)
    offer = check('offer', body['offer'], str)
    day = check('day', body['day'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, contact)
    require(not old, 'contact_exists')
    q = one('shortlists', ticket)
    require(q and offer in q['matches'], 'not_selected')
    x = one('offers', offer)
    p = one('patents', x['patent'])
    s = one('segments', x['patent'] + ':' + x['region'])
    require(s['rev'] == q['stamps'][offer] and s['visible'] == offer, 'requery_offer')
    require(q['day'] <= day <= p['valid_to'] and p['rev'] == x['right_rev'], 'right_expired')
    require(not any((a['ticket'] == ticket and a['offer'] == offer for a in rows('approaches'))), 'already_introduced')
    basis_points = x['royalty']
    return _u.save(TABLE, {
        'contact': contact,
        'ticket': ticket,
        'offer': offer,
        'day': day,
        'basis_points': basis_points,
    })
