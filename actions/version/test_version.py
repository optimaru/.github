"""python3 -m unittest discover -s actions/version"""

import unittest
from datetime import datetime

from version import SEOUL, calendar_version, prod_versions


def at(year: int, month: int, day: int = 14, hour: int = 12) -> datetime:
    return datetime(year, month, day, hour, tzinfo=SEOUL)


class CalendarVersion(unittest.TestCase):
    def test_first_of_the_month(self):
        self.assertEqual(calendar_version([], at(2026, 12)), (2026, 12, 1))

    def test_after_the_old_scheme(self):
        self.assertEqual(calendar_version(prod_versions(["v0.9.98", "v0.9.98-stage1"]), at(2026, 12)), (2026, 12, 1))

    def test_counts_numerically(self):
        tags = [f"v2026.12.{n}" for n in range(1, 10)]
        self.assertEqual(calendar_version(prod_versions(tags), at(2026, 12)), (2026, 12, 10))

    def test_new_year(self):
        self.assertEqual(calendar_version(prod_versions(["v2026.12.4"]), at(2027, 1, 1, 0)), (2027, 1, 1))

    def test_later_tag_gives_an_older_version(self):
        # plan() refuses this case: the version must be newer than the latest release.
        released = prod_versions(["v2027.1.1"])
        self.assertLess(calendar_version(released, at(2026, 12)), released[-1])


if __name__ == "__main__":
    unittest.main()
