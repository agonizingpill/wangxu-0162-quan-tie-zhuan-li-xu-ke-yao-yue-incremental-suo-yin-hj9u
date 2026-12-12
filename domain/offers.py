"""许可要约的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class OffersRecord:
    offer: str
    patent: str
    region: str
    terms: list
    royalty: int
    right_rev: int
    status: str
    ancestor: str
    rev: int

    identity = 'offer'
    schema = """
CREATE TABLE IF NOT EXISTS "offers" (
    "offer" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("offer")) > 0),
    "patent" TEXT NOT NULL CHECK(length(trim("patent")) > 0),
    "region" TEXT NOT NULL CHECK(length(trim("region")) > 0),
    "terms" TEXT NOT NULL CHECK(json_valid("terms") AND json_type("terms") = 'array'),
    "royalty" INTEGER NOT NULL,
    "right_rev" INTEGER NOT NULL,
    "status" TEXT NOT NULL CHECK(length(trim("status")) > 0),
    "ancestor" TEXT NOT NULL CHECK(length(trim("ancestor")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "offers_patent" ON "offers"("patent", "offer");
CREATE INDEX IF NOT EXISTS "offers_region" ON "offers"("region", "offer");
"""

    def __post_init__(self):
        self.offer = check('offer', self.offer, str)
        self.patent = check('patent', self.patent, str)
        self.region = check('region', self.region, str)
        self.terms = check('terms', self.terms, list)
        self.royalty = check('royalty', self.royalty, int)
        self.right_rev = check('right_rev', self.right_rev, int)
        self.status = check('status', self.status, str)
        self.ancestor = check('ancestor', self.ancestor, str)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.offer, 'different_record')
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
            self.offer,
            self.patent,
            self.region,
            encode(self.terms),
            self.royalty,
            self.right_rev,
            self.status,
            self.ancestor,
            self.rev,
        )
        db.execute('''
            INSERT INTO "offers" ("offer", "patent", "region", "terms", "royalty", "right_rev", "status", "ancestor", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("offer") DO UPDATE SET
                "patent" = excluded."patent",
                "region" = excluded."region",
                "terms" = excluded."terms",
                "royalty" = excluded."royalty",
                "right_rev" = excluded."right_rev",
                "status" = excluded."status",
                "ancestor" = excluded."ancestor",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            offer=row['offer'],
            patent=row['patent'],
            region=row['region'],
            terms=decode(row['terms']),
            royalty=row['royalty'],
            right_rev=row['right_rev'],
            status=row['status'],
            ancestor=row['ancestor'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "offers" WHERE "offer" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "offers" ORDER BY "offer"')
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
        source = ' FROM "offers" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "offer" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
