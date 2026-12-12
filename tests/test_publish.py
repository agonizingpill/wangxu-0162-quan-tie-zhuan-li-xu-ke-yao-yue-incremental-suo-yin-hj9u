from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_publish_outcome(self):
        self.before(2)
        result = run(self.path, 'publish', {'segment': 'P:CN', 'offer': 'A', 'operation': 'list'})
        for column, expected in {'visible': 'A'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'segments', 'P:CN'))

    def test_segments_filter(self):
        self.before(3)
        items = query(self.path, 'segments', criteria={'segment': 'P:CN'})
        self.assertEqual(1, items['total'])
        self.assertEqual('P:CN', items['items'][0]['segment'])

    def test_publish_idempotent_retry(self):
        self.before(2)
        body = {'segment': 'P:CN', 'offer': 'A', 'operation': 'list'}
        result = run(self.path, 'publish', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'publish', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_publish_stale_write(self):
        self.before(3)
        self.denied('publish', {'segment': 'P:CN', 'offer': 'A', 'operation': 'list'}, 'outdated', expected=0)

    def test_segments_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'segments', 'P:CN')
        versions = query(self.path, 'segments', 'P:CN', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_segment(self):
        self.before(2)
        body = {'segment': 'P:CN', 'offer': 'A', 'operation': 'list'}
        del body['segment']
        self.denied('publish', body, 'missing')

    def test_partition_mismatch_after_2(self):
        self.before(2)
        self.denied('publish', {'segment': 'P:AU', 'offer': 'A', 'operation': 'list'}, 'partition_mismatch')

    def test_already_listed_after_3(self):
        self.before(3)
        self.denied('publish', {'segment': 'P:CN', 'offer': 'A', 'operation': 'list'}, 'already_listed')

    def test_already_listed_after_9(self):
        self.before(9)
        self.denied('publish', {'segment': 'P:CN', 'offer': 'B', 'operation': 'list'}, 'already_listed')

    def test_not_head_after_7(self):
        self.before(7)
        self.denied('publish', {'segment': 'P:CN', 'offer': 'A', 'operation': 'withdraw'}, 'not_head')
