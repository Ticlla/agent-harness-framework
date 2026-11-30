import unittest

from demo import calc


class CalcTest(unittest.TestCase):
    def test_add(self):
        self.assertEquals(calc.add(2, 3), 5)
        self.assertNotEquals(calc.add(2, 2), 5)

    def test_div(self):
        self.assertAlmostEquals(calc.div(1, 3), 0.3333333, places=6)
        self.failUnlessRaises(ZeroDivisionError, calc.div, 1, 0)

    def test_mean(self):
        self.failUnless(calc.mean([1, 2, 3]) == 2)


if __name__ == "__main__":
    unittest.main()
