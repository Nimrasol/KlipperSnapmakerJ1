# Pacing of the filament while a button is held (Filament page)
#
# Copyright (C) 2026  Nimrasol
#
# This file may be distributed under the terms of the GNU GPLv3 license.
#
# Klipper cannot stop a move that is queued, so a held button feeds small
# pieces and never queues much more than Klipper needs to keep moving.
# After the release the filament runs on for about half a second.
CHUNK = .2          # seconds of motion per piece
AHEAD = .1          # send the next piece this long before the last one ends
MAX_LENGTH = 200.   # mm per press, should a release ever get lost


class Feed:
    # send(length) queues a piece of that length (mm)
    def __init__(self, speed, send):
        self.speed, self.send = speed, send
        self.unanswered = 0
        self.end = 0.
        self.fed = 0.

    def tick(self, now):
        """Call often while the button is held; False at the longest feed"""
        # An unanswered piece may still wait in Klipper (busy, or a slow
        # connection): never more than two of them
        while self.unanswered < 2 and self.end - now < AHEAD:
            if self.fed >= MAX_LENGTH:
                return False
            length = self.speed * CHUNK
            self.end = max(self.end, now) + CHUNK
            self.fed += length
            self.unanswered += 1
            self.send(length)
        return True

    def answered(self):
        self.unanswered -= 1
