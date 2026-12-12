from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_register_outcome(self):
        self.before(0)
        result = run(self.path, 'register', {'patent': 'P', 'holder': '青海机电', 'regions': ['CN'], 'valid_to': 300})
        for column, expected in {'holder': '青海机电'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'patents', 'P'))

    def test_patents_filter(self):
        self.before(1)
        items = query(self.path, 'patents', criteria={'patent': 'P'})
        self.assertEqual(1, items['total'])
        self.assertEqual('P', items['items'][0]['patent'])

    def test_register_idempotent_retry(self):
        self.before(0)
        body = {'patent': 'P', 'holder': '青海机电', 'regions': ['CN'], 'valid_to': 300}
        result = run(self.path, 'register', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'register', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_register_stale_write(self):
        self.before(1)
        self.denied('register', {'patent': 'P', 'holder': '青海机电', 'regions': ['CN'], 'valid_to': 300}, 'outdated', expected=0)

    def test_patents_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'patents', 'P')
        versions = query(self.path, 'patents', 'P', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_patent(self):
        self.before(0)
        body = {'patent': 'P', 'holder': '青海机电', 'regions': ['CN'], 'valid_to': 300}
        del body['patent']
        self.denied('register', body, 'missing')

    def test_owner_change_after_1(self):
        self.before(1)
        self.denied('register', {'patent': 'P', 'holder': '易主机电', 'regions': ['CN'], 'valid_to': 320}, 'owner_change')
