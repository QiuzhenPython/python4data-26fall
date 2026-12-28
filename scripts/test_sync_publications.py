import unittest
from sync_publications import PRIMARY, CHANNEL, DATA, MIDDLE, allowed, plan


class PublicationTests(unittest.TestCase):
    name = "source/lecture-02.ipynb"
    a, b, c = ("a"*40, "b"*40, "c"*40)

    def test_round_trip_and_no_echo(self):
        for course in DATA, MIDDLE:
            for sender, receiver in [(PRIMARY, CHANNEL), (CHANNEL, PRIMARY)]:
                old, new, last = ({self.name: x} for x in (self.a, self.b, self.c))
                changes, start = plan(sender, course, old, old, {}, {})
                self.assertEqual(changes, {})
                self.assertEqual(plan(sender, course, new, old, start, start), ({}, start))
                changes, receipt = plan(receiver, course, old, new, start, start)
                self.assertEqual(changes, new)
                self.assertEqual(plan(receiver, course, new, new, receipt, start), ({}, receipt))
                self.assertEqual(plan(sender, course, new, new, start, receipt), ({}, start))
                # Receiver edits again before the sender's next poll.
                changes, back = plan(sender, course, new, last, start, receipt)
                self.assertEqual(changes, last)
                self.assertEqual(plan(receiver, course, last, last, receipt, back), ({}, receipt))

    def test_conflicts_deletions_and_invalid_receipts(self):
        old = {self.name: [1, self.a]}
        for ours, theirs in [(self.b, self.c), (self.a, None), (None, self.c)]:
            with self.assertRaisesRegex(ValueError, self.name):
                plan(PRIMARY, DATA, {self.name: ours} if ours else {},
                     {self.name: theirs} if theirs else {}, old, old)
        with self.assertRaises(ValueError):
            plan(PRIMARY, DATA, {self.name: self.a}, {self.name: self.b},
                 old, {self.name: [1, self.b]})

    def test_ignore_non_publication_changes(self):
        files = {x: self.b for x in ["build.sh", ".github/workflows/pages.yml",
                 "teacher/worker.mjs", "coursework/catalog.json", "scripts/a.py",
                 "source/../build.sh", "source/drafts/example.ipynb", "index.html"]}
        for course in DATA, MIDDLE:
            self.assertEqual(plan(PRIMARY, course, {}, files, {}, {}), ({}, {}))
        self.assertFalse(allowed(DATA, "source/demo.ipynb"))
        self.assertTrue(allowed(DATA, "source/lecture-24-part-1.ipynb"))
        self.assertTrue(allowed(MIDDLE, "assets/lecture.css"))

    def test_new_files_only_from_middle_teacher(self):
        extra = {"source/coursework/作业 11.ipynb": self.b}
        self.assertEqual(plan(PRIMARY, MIDDLE, {}, extra, {}, {})[0], extra)
        self.assertEqual(plan(CHANNEL, MIDDLE, {}, extra, {}, {})[0], {})
        with self.assertRaises(ValueError):
            plan(PRIMARY, DATA, {}, {self.name: self.b}, {}, {})
