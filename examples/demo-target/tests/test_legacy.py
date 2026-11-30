import unittest

from demo import legacy


class LegacyTest(unittest.TestCase):
    def test_percent(self):
        # Fails today: percent() truncates. Fixing demo/legacy.py is out of this harness's scope.
        self.assertEquals(legacy.percent(1, 3), 33.33)


if __name__ == "__main__":
    unittest.main()
