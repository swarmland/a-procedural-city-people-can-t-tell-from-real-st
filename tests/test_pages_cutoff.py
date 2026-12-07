import unittest
from datetime import datetime

from score_pages_ballots import check_cutoff


class PagesCutoffTest(unittest.TestCase):
    cutoff = datetime.fromisoformat("2026-12-14T23:59:00Z")
    before = "2026-12-14T23:58:59Z"

    def test_unedited_or_edited_before_cutoff(self):
        for last_edit in (None, self.before):
            with self.subTest(last_edit=last_edit):
                check_cutoff(
                    {
                        "number": 1,
                        "created_at": self.before,
                        "last_edited_at": last_edit,
                    },
                    self.cutoff,
                )

    def test_create_or_edit_at_cutoff(self):
        for field, action in (("created_at", "created"), ("last_edited_at", "edited")):
            with self.subTest(field=field):
                issue = {"number": 1, "created_at": self.before, "last_edited_at": None}
                issue[field] = self.cutoff.isoformat()
                with self.assertRaisesRegex(ValueError, f"{action} at or after"):
                    check_cutoff(issue, self.cutoff)

    def test_missing_edit_metadata_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing ballot edit metadata"):
            check_cutoff({"number": 1, "created_at": self.before}, self.cutoff)
