"""Unit tests for tinystats (also exercised by the CI pipeline itself)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tinystats import mean, median, percentile, stdev, variance  # noqa: E402


class MeanMedianTests(unittest.TestCase):
    def test_mean(self):
        self.assertEqual(mean([1, 2, 3, 4]), 2.5)
        self.assertEqual(mean([5]), 5.0)

    def test_median_odd_and_even(self):
        self.assertEqual(median([3, 1, 2]), 2.0)
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            mean([])
        with self.assertRaises(ValueError):
            median([])


class VarianceTests(unittest.TestCase):
    def test_population_variance(self):
        # mean 2.5, squared deviations 2.25, .25, .25, 2.25 -> 5/4 = 1.25
        self.assertAlmostEqual(variance([1, 2, 3, 4]), 1.25)
        self.assertAlmostEqual(stdev([1, 2, 3, 4]), 1.25 ** 0.5)

    def test_sample_variance(self):
        self.assertAlmostEqual(variance([1, 2, 3, 4], sample=True), 5 / 3)

    def test_sample_needs_two_points(self):
        with self.assertRaises(ValueError):
            variance([7], sample=True)


class PercentileTests(unittest.TestCase):
    def test_median_percentile(self):
        self.assertEqual(percentile([1, 2, 3, 4], 50), 2.5)

    def test_extremes(self):
        self.assertEqual(percentile([1, 2, 3, 4], 0), 1.0)
        self.assertEqual(percentile([1, 2, 3, 4], 100), 4.0)

    def test_interpolation(self):
        self.assertAlmostEqual(percentile([10, 20, 30, 40], 25), 17.5)

    def test_out_of_range(self):
        with self.assertRaises(ValueError):
            percentile([1, 2], 101)


if __name__ == "__main__":
    unittest.main()
