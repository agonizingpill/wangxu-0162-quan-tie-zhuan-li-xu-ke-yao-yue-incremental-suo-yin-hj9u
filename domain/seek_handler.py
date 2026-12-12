"""交集检索。业务写入与关联状态变更共享一个事务。"""
import unicodedata
from domain.shortlists import ShortlistsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'shortlists'
COMMAND = 'seek'
TITLE = '交集检索'
INPUTS = {
    'ticket': 'str',
    'region': 'str',
    'keywords': 'list',
    'ceiling': 'int',
    'day': 'int',
}
OUTPUTS = ['matches', 'stamps']


def apply(_u, body):
    shape(body, INPUTS)
    ticket = check('ticket', body['ticket'], str)
    region = check('region', body['region'], str)
    keywords = check('keywords', body['keywords'], list)
    ceiling = check('ceiling', body['ceiling'], int)
    day = check('day', body['day'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, ticket)
    require(not old, 'ticket_frozen')
    require(ceiling > 0 and day > 0, 'bad_filters')
    needle = {unicodedata.normalize('NFKC', t).strip().casefold() for t in keywords if t.strip()}
    require(needle, 'empty_query')
    candidates = []
    stamps = {}
    for s in rows('segments'):
        if not needle.issubset(s['postings']):
            continue
        x = one('offers', s['visible'])
        p = one('patents', x['patent'])
        if x['region'] != region or x['royalty'] > ceiling or p['valid_to'] < day:
            continue
        if x['right_rev'] == p['rev'] and x['status'] == 'live':
            candidates.append((x['royalty'], x['offer']))
            stamps[x['offer']] = s['rev']
    matches = [item for fee, item in sorted(candidates)]
    return _u.save(TABLE, {
        'ticket': ticket,
        'region': region,
        'keywords': keywords,
        'ceiling': ceiling,
        'day': day,
        'matches': matches,
        'stamps': stamps,
    })
