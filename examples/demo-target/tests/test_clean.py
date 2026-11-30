import unittest

from demo import calc


class CleanTest(unittest.TestCase):
    def test_add(self):
        self.assertEqual(calc.add(1, 1), 2)


if __name__ == "__main__":
    unittest.main()
