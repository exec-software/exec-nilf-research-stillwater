# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Compare the endpoint sweep with a dense owner map after every stroke."""

from itertools import groupby
from pathlib import Path
from random import Random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from motion_watch import WIDTH, _visible_spans


class Visibility(unittest.TestCase):
    def test_hidden_boundaries_and_adjacent_owners(self):
        records = [(2, 1, 3, 0), (1, 1, 8, 0), (9, 1, 1, 0), (3, 1, 4, 0), (0, 0, WIDTH, 0)]
        self.assertEqual(list(_visible_spans(iter(records))),
                         [(4, 0, 0, WIDTH), (1, 1, 1, 2), (3, 3, 1, 4), (1, 7, 1, 2), (2, 9, 1, 1)])

    def test_dense_oracle(self):
        rng = Random(377)
        for count in (0, 1, 8, 128, 2048):
            rows = [[None] * WIDTH for _ in range(8)]
            records = []
            for i in range(count):
                x, y = rng.randrange(WIDTH), rng.randrange(len(rows))
                width = rng.randint(1, WIDTH - x)
                records.append((x, y, width, 0))
                rows[y][x:x + width] = [i] * width
            expected = []
            for y, row in enumerate(rows):
                start = 0
                for owner, group in groupby(row):
                    width = len(list(group))
                    if owner is not None:
                        expected.append((owner, start, y, width))
                    start += width
            self.assertEqual(list(_visible_spans(iter(records))), expected)


if __name__ == "__main__":
    unittest.main()
