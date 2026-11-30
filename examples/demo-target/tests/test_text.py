import unittest

from demo import text


class TextTest(unittest.TestCase):
    def test_slug(self):
        self.assertRegexpMatches(text.slug("Hello Big World"), r"^hello-big-world$")
        self.assert_(text.slug("A") == "a")

    def test_version(self):
        self.assertEqual(text.parse_version("1.2.3"), (1, 2, 3))
        self.assertRaisesRegexp(ValueError, "MAJOR.MINOR.PATCH", text.parse_version, "1.2")


if __name__ == "__main__":
    unittest.main()
