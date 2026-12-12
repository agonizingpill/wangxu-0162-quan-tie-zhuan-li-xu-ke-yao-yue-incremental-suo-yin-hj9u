"""洽谈转交的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ApproachesRecord:
    contact: str
    ticket: str
    offer: str
    day: int
    basis_points: int
    rev: int

    identity = 'contact'
    schema = """
CREATE TABLE IF NOT EXISTS "approaches" (
    "contact" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("contact")) > 0),
    "ticket" TEXT NOT NULL CHECK(length(trim("ticket")) > 0),
    "offer" TEXT NOT NULL CHECK(length(trim("offer")) > 0),
    "day" INTEGER NOT NULL,
    "basis_points" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "approaches_ticket" ON "approaches"("ticket", "contact");
CREATE INDEX IF NOT EXISTS "approaches_offer" ON "approaches"("offer", "contact");
"""

    def __post_init__(self):
        self.contact = check('contact', self.contact, str)
        self.ticket = check('ticket', self.ticket, str)
        self.offer = check('offer', self.offer, str)
        self.day = check('day', self.day, int)
        self.basis_points = check('basis_points', self.basis_points, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.contact, 'different_record')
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
            self.contact,
            self.ticket,
            self.offer,
            self.day,
            self.basis_points,
            self.rev,
        )
        db.execute('''
            INSERT INTO "approaches" ("contact", "ticket", "offer", "day", "basis_points", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("contact") DO UPDATE SET
                "ticket" = excluded."ticket",
                "offer" = excluded."offer",
                "day" = excluded."day",
                "basis_points" = excluded."basis_points",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            contact=row['contact'],
            ticket=row['ticket'],
            offer=row['offer'],
            day=row['day'],
            basis_points=row['basis_points'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "approaches" WHERE "contact" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "approaches" ORDER BY "contact"')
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
        source = ' FROM "approaches" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "contact" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
