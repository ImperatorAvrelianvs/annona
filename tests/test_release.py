import unittest
from annona.validate import audit
class Release(unittest.TestCase):
    def test_frozen_release_consistency(self):
        report=audit()
        self.assertEqual(report['status'],'PASS')
        self.assertEqual(report['nodes'],677)
        self.assertEqual(report['arcs'],2208)
if __name__=='__main__':unittest.main()
