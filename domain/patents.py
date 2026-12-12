"""权属登记的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class PatentsRecord:
    patent: str
    holder: str
    regions: list
    valid_to: int
    rev: int

    identity = 'patent'
    schema = """
CREATE TABLE IF NOT EXISTS "patents" (
    "patent" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("patent")) > 0),
    "holder" TEXT NOT NULL CHECK(length(trim("holder")) > 0),
    "regions" TEXT NOT NULL CHECK(json_valid("regions") AND json_type("regions") = 'array'),
    "valid_to" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "patents_holder" ON "patents"("holder", "patent");
"""

    def __post_init__(self):
        self.patent = check('patent', self.patent, str)
        self.holder = check('holder', self.holder, str)
        self.regions = check('regions', self.regions, list)
        self.valid_to = check('valid_to', self.valid_to, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.patent, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.patent,
            self.holder,
            encode(self.regions),
            self.valid_to,
            self.rev,
        )
        db.execute('''
            INSERT INTO "patents" ("patent", "holder", "regions", "valid_to", "rev")
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT("patent") DO UPDATE SET
                "holder" = excluded."holder",
                "regions" = excluded."regions",
                "valid_to" = excluded."valid_to",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            patent=row['patent'],
            holder=row['holder'],
            regions=decode(row['regions']),
            valid_to=row['valid_to'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "patents" WHERE "patent" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "patents" ORDER BY "patent"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "patents" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "patent" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
