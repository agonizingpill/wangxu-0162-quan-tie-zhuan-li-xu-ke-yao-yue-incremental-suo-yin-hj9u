"""倒排增量切换的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class SegmentsRecord:
    segment: str
    offer: str
    operation: str
    postings: dict
    visible: str
    predecessor: str
    rev: int

    identity = 'segment'
    schema = """
CREATE TABLE IF NOT EXISTS "segments" (
    "segment" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("segment")) > 0),
    "offer" TEXT NOT NULL CHECK(length(trim("offer")) > 0),
    "operation" TEXT NOT NULL CHECK(length(trim("operation")) > 0),
    "postings" TEXT NOT NULL CHECK(json_valid("postings") AND json_type("postings") = 'object'),
    "visible" TEXT NOT NULL CHECK(length(trim("visible")) > 0),
    "predecessor" TEXT NOT NULL CHECK(length(trim("predecessor")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "segments_offer" ON "segments"("offer", "segment");
CREATE INDEX IF NOT EXISTS "segments_operation" ON "segments"("operation", "segment");
"""

    def __post_init__(self):
        self.segment = check('segment', self.segment, str)
        self.offer = check('offer', self.offer, str)
        self.operation = check('operation', self.operation, str)
        self.postings = check('postings', self.postings, dict)
        self.visible = check('visible', self.visible, str)
        self.predecessor = check('predecessor', self.predecessor, str)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.segment, 'different_record')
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
            self.segment,
            self.offer,
            self.operation,
            encode(self.postings),
            self.visible,
            self.predecessor,
            self.rev,
        )
        db.execute('''
            INSERT INTO "segments" ("segment", "offer", "operation", "postings", "visible", "predecessor", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("segment") DO UPDATE SET
                "offer" = excluded."offer",
                "operation" = excluded."operation",
                "postings" = excluded."postings",
                "visible" = excluded."visible",
                "predecessor" = excluded."predecessor",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            segment=row['segment'],
            offer=row['offer'],
            operation=row['operation'],
            postings=decode(row['postings']),
            visible=row['visible'],
            predecessor=row['predecessor'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "segments" WHERE "segment" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "segments" ORDER BY "segment"')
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
        source = ' FROM "segments" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "segment" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
