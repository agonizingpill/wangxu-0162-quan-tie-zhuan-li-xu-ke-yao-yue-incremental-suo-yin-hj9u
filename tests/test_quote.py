from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_quote_outcome(self):
        self.before(1)
        result = run(self.path, 'quote', {'offer': 'A', 'patent': 'P', 'region': 'CN', 'terms': ['轴承', 'AX'], 'royalty': 90})
        for column, expected in {'status': 'draft'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'offers', 'A'))

    def test_offers_filter(self):
        self.before(2)
        items = query(self.path, 'offers', criteria={'offer': 'A'})
        self.assertEqual(1, items['total'])
        self.assertEqual('A', items['items'][0]['offer'])

    def test_quote_idempotent_retry(self):
        self.before(1)
        body = {'offer': 'A', 'patent': 'P', 'region': 'CN', 'terms': ['轴承', 'AX'], 'royalty': 90}
        result = run(self.path, 'quote', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'quote', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_quote_stale_write(self):
        self.before(2)
        self.denied('quote', {'offer': 'A', 'patent': 'P', 'region': 'CN', 'terms': ['轴承', 'AX'], 'royalty': 90}, 'outdated', expected=0)

    def test_offers_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'offers', 'A')
        versions = query(self.path, 'offers', 'A', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_offer(self):
        self.before(1)
        body = {'offer': 'A', 'patent': 'P', 'region': 'CN', 'terms': ['轴承', 'AX'], 'royalty': 90}
        del body['offer']
        self.denied('quote', body, 'missing')

    def test_no_territory_after_1(self):
        self.before(1)
        self.denied('quote', {'offer': 'O', 'patent': 'P', 'region': 'US', 'terms': ['轴承'], 'royalty': 90}, 'no_territory')
