"""交集检索的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ShortlistsRecord:
    ticket: str
    region: str
    keywords: list
    ceiling: int
    day: int
    matches: list
    stamps: dict
    rev: int

    identity = 'ticket'
    schema = """
CREATE TABLE IF NOT EXISTS "shortlists" (
    "ticket" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("ticket")) > 0),
    "region" TEXT NOT NULL CHECK(length(trim("region")) > 0),
    "keywords" TEXT NOT NULL CHECK(json_valid("keywords") AND json_type("keywords") = 'array'),
    "ceiling" INTEGER NOT NULL,
    "day" INTEGER NOT NULL,
    "matches" TEXT NOT NULL CHECK(json_valid("matches") AND json_type("matches") = 'array'),
    "stamps" TEXT NOT NULL CHECK(json_valid("stamps") AND json_type("stamps") = 'object'),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "shortlists_region" ON "shortlists"("region", "ticket");
"""

    def __post_init__(self):
        self.ticket = check('ticket', self.ticket, str)
        self.region = check('region', self.region, str)
        self.keywords = check('keywords', self.keywords, list)
        self.ceiling = check('ceiling', self.ceiling, int)
        self.day = check('day', self.day, int)
        self.matches = check('matches', self.matches, list)
        self.stamps = check('stamps', self.stamps, dict)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.ticket, 'different_record')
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
            self.ticket,
            self.region,
            encode(self.keywords),
            self.ceiling,
            self.day,
            encode(self.matches),
            encode(self.stamps),
            self.rev,
        )
        db.execute('''
            INSERT INTO "shortlists" ("ticket", "region", "keywords", "ceiling", "day", "matches", "stamps", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("ticket") DO UPDATE SET
                "region" = excluded."region",
                "keywords" = excluded."keywords",
                "ceiling" = excluded."ceiling",
                "day" = excluded."day",
                "matches" = excluded."matches",
                "stamps" = excluded."stamps",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            ticket=row['ticket'],
            region=row['region'],
            keywords=decode(row['keywords']),
            ceiling=row['ceiling'],
            day=row['day'],
            matches=decode(row['matches']),
            stamps=decode(row['stamps']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "shortlists" WHERE "ticket" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "shortlists" ORDER BY "ticket"')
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
        source = ' FROM "shortlists" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "ticket" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
