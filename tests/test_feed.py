# Pacing of the filament while a button is held
#
# Copyright (C) 2026  Nimrasol
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import importlib.util
import os
import unittest

spec = importlib.util.spec_from_file_location("feed", os.path.join(
    os.path.dirname(__file__), "..", "klipperscreen", "snapmaker_j1",
    "feed.py"))
feed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(feed)


class FeedTest(unittest.TestCase):
    def run_feed(self, speed, seconds, answer=True):
        sent = []
        f = feed.Feed(speed, sent.append)
        ahead = 0.
        for i in range(int(seconds / .05)):
            now = 100. + i * .05
            more = f.tick(now)
            ahead = max(ahead, f.end - now)
            while answer and f.unanswered:
                f.answered()
            if not more:
                break
        return sum(sent), ahead, more

    def test_speed_and_overrun(self):
        for speed in (1, 5, 10):
            length, ahead, more = self.run_feed(speed, 10)
            self.assertTrue(more)
            self.assertAlmostEqual(length, speed * 10, delta=speed * .4)
            self.assertLessEqual(ahead, feed.CHUNK + feed.AHEAD + 1e-6)

    def test_klipper_does_not_answer(self):
        # Never a queue of pieces that would run after the release
        self.assertAlmostEqual(self.run_feed(5, 60, answer=False)[0], 2.)

    def test_no_catching_up_after_a_stall(self):
        sent = []
        f = feed.Feed(5, sent.append)
        f.tick(100.)
        f.answered()
        f.tick(110.)
        self.assertEqual(len(sent), 2)

    def test_longest_feed(self):
        length, _ahead, more = self.run_feed(10, 60)
        self.assertFalse(more)
        self.assertAlmostEqual(length, feed.MAX_LENGTH)


if __name__ == "__main__":
    unittest.main()
