from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_introduce_outcome(self):
        self.before(6)
        result = run(self.path, 'introduce', {'contact': 'I', 'ticket': 'T', 'offer': 'B', 'day': 81})
        for column, expected in {'basis_points': 75}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'approaches', 'I'))

    def test_approaches_filter(self):
        self.before(7)
        items = query(self.path, 'approaches', criteria={'contact': 'I'})
        self.assertEqual(1, items['total'])
        self.assertEqual('I', items['items'][0]['contact'])

    def test_introduce_idempotent_retry(self):
        self.before(6)
        body = {'contact': 'I', 'ticket': 'T', 'offer': 'B', 'day': 81}
        result = run(self.path, 'introduce', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'introduce', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_introduce_stale_write(self):
        self.before(7)
        self.denied('introduce', {'contact': 'I', 'ticket': 'T', 'offer': 'B', 'day': 81}, 'outdated', expected=0)

    def test_approaches_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'approaches', 'I')
        versions = query(self.path, 'approaches', 'I', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_contact(self):
        self.before(6)
        body = {'contact': 'I', 'ticket': 'T', 'offer': 'B', 'day': 81}
        del body['contact']
        self.denied('introduce', body, 'missing')

    def test_right_expired_after_6(self):
        self.before(6)
        self.denied('introduce', {'contact': 'H', 'ticket': 'T', 'offer': 'B', 'day': 301}, 'right_expired')

    def test_already_introduced_after_7(self):
        self.before(7)
        self.denied('introduce', {'contact': 'J', 'ticket': 'T', 'offer': 'B', 'day': 83}, 'already_introduced')

    def test_requery_offer_after_9(self):
        self.before(9)
        self.denied('introduce', {'contact': 'J', 'ticket': 'T', 'offer': 'B', 'day': 82}, 'requery_offer')
