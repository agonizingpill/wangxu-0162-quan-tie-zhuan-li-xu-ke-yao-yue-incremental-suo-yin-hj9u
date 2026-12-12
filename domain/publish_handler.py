"""倒排增量切换。业务写入与关联状态变更共享一个事务。"""

from domain.segments import SegmentsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'segments'
COMMAND = 'publish'
TITLE = '倒排增量切换'
INPUTS = {
    'segment': 'str',
    'offer': 'str',
    'operation': 'str',
}
OUTPUTS = ['postings', 'visible', 'predecessor']


def apply(_u, body):
    shape(body, INPUTS)
    segment = check('segment', body['segment'], str)
    offer = check('offer', body['offer'], str)
    operation = check('operation', body['operation'], str)
    one = _u.one
    save = _u.save
    old = _u.one(TABLE, segment)
    x = one('offers', offer)
    require(x, 'unknown_offer')
    require(segment == x['patent'] + ':' + x['region'], 'partition_mismatch')
    visible = old['visible'] if old else '-'
    if operation == 'list':
        require(x['status'] == 'draft', 'already_listed')
        require(one('patents', x['patent'])['rev'] == x['right_rev'], 'rights_changed')
        predecessor = visible
        x['status'] = 'live'
        x['ancestor'] = predecessor
        if old and visible != '-':
            previous = one('offers', visible)
            previous['status'] = 'superseded'
            save('offers', previous)
        visible = offer
    else:
        require(operation == 'withdraw' and visible == offer, 'not_head')
        x['status'] = 'withdrawn'
        visible = old['predecessor']
        predecessor = '-'
        if visible != '-':
            restored = one('offers', visible)
            restored['status'] = 'live'
            predecessor = restored['ancestor']
            save('offers', restored)
    save('offers', x)
    active = one('offers', visible) if visible != '-' else None
    postings = {term: visible for term in active['terms']} if active else {}
    return _u.save(TABLE, {
        'segment': segment,
        'offer': offer,
        'operation': operation,
        'postings': postings,
        'visible': visible,
        'predecessor': predecessor,
    })
