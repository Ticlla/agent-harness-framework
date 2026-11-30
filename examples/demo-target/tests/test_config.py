import unittest

from demo import config


class ConfigTest(unittest.TestCase):
    def test_defaults_kept(self):
        self.assertDictContainsSubset({"retries": 2}, config.load({"timeout": 5}))

    def test_override(self):
        self.assertEquals(config.load({"timeout": 5})["timeout"], 5)


if __name__ == "__main__":
    unittest.main()
