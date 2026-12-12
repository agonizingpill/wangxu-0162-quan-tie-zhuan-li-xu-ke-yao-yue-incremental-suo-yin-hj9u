"""权属登记。业务写入与关联状态变更共享一个事务。"""

from domain.patents import PatentsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'patents'
COMMAND = 'register'
TITLE = '权属登记'
INPUTS = {
    'patent': 'str',
    'holder': 'str',
    'regions': 'list',
    'valid_to': 'int',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    patent = check('patent', body['patent'], str)
    holder = check('holder', body['holder'], str)
    regions = check('regions', body['regions'], list)
    valid_to = check('valid_to', body['valid_to'], int)

    old = _u.one(TABLE, patent)
    require(':' not in patent and all((':' not in t for t in regions)), 'bad_partition')
    require(valid_to > 0 and regions, 'missing_rights')
    require(len(set(regions)) == len(regions), 'duplicate_region')
    if old:
        require(old['holder'] == holder, 'owner_change')
        require(old['valid_to'] <= valid_to, 'term_shortened')
    return _u.save(TABLE, {
        'patent': patent,
        'holder': holder,
        'regions': regions,
        'valid_to': valid_to,
    })
