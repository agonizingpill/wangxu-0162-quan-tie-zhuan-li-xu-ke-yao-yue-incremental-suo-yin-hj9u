from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_seek_outcome(self):
        self.before(5)
        result = run(self.path, 'seek', {'ticket': 'T', 'region': 'CN', 'keywords': ['轴承'], 'ceiling': 100, 'day': 80})
        for column, expected in {'matches': ['B']}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'shortlists', 'T'))

    def test_shortlists_filter(self):
        self.before(6)
        items = query(self.path, 'shortlists', criteria={'ticket': 'T'})
        self.assertEqual(1, items['total'])
        self.assertEqual('T', items['items'][0]['ticket'])

    def test_seek_idempotent_retry(self):
        self.before(5)
        body = {'ticket': 'T', 'region': 'CN', 'keywords': ['轴承'], 'ceiling': 100, 'day': 80}
        result = run(self.path, 'seek', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'seek', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_seek_stale_write(self):
        self.before(6)
        self.denied('seek', {'ticket': 'T', 'region': 'CN', 'keywords': ['轴承'], 'ceiling': 100, 'day': 80}, 'outdated', expected=0)

    def test_shortlists_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'shortlists', 'T')
        versions = query(self.path, 'shortlists', 'T', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_ticket(self):
        self.before(5)
        body = {'ticket': 'T', 'region': 'CN', 'keywords': ['轴承'], 'ceiling': 100, 'day': 80}
        del body['ticket']
        self.denied('seek', body, 'missing')

    def test_bad_filters_after_5(self):
        self.before(5)
        self.denied('seek', {'ticket': 'X', 'region': 'CN', 'keywords': ['轴承'], 'ceiling': 0, 'day': 99}, 'bad_filters')

    def test_ticket_frozen_after_6(self):
        self.before(6)
        self.denied('seek', {'ticket': 'T', 'region': 'CN', 'keywords': ['AX'], 'ceiling': 100, 'day': 90}, 'ticket_frozen')
