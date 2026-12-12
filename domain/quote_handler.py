"""许可要约。业务写入与关联状态变更共享一个事务。"""
import unicodedata
from domain.offers import OffersRecord as Model
from runtime.validation import require, shape, check

TABLE = 'offers'
COMMAND = 'quote'
TITLE = '许可要约'
INPUTS = {
    'offer': 'str',
    'patent': 'str',
    'region': 'str',
    'terms': 'list',
    'royalty': 'int',
}
OUTPUTS = ['right_rev', 'status', 'ancestor']


def apply(_u, body):
    shape(body, INPUTS)
    offer = check('offer', body['offer'], str)
    patent = check('patent', body['patent'], str)
    region = check('region', body['region'], str)
    terms = check('terms', body['terms'], list)
    royalty = check('royalty', body['royalty'], int)
    one = _u.one
    old = _u.one(TABLE, offer)
    require(not old, 'immutable_offer')
    require(offer != '-', 'reserved_offer')
    p = one('patents', patent)
    require(p and region in p['regions'], 'no_territory')
    require(0 < royalty <= 10000, 'bad_basis_points')
    terms = sorted({unicodedata.normalize('NFKC', x).strip().casefold() for x in terms if x.strip()})
    require(terms, 'no_terms')
    right_rev = p['rev']
    status = 'draft'
    ancestor = '-'
    return _u.save(TABLE, {
        'offer': offer,
        'patent': patent,
        'region': region,
        'terms': terms,
        'royalty': royalty,
        'right_rev': right_rev,
        'status': status,
        'ancestor': ancestor,
    })
