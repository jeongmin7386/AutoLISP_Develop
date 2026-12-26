"""Closest points on infinite WCS lines and planes, evaluated from the release."""
import unittest

from support import core


class ClosestPointTests(unittest.TestCase):
    def assert_point(self, actual, expected):
        self.assertIsNotNone(actual)
        self.assertEqual(len(actual), 3)
        for coordinate, target in zip(actual, expected):
            self.assertAlmostEqual(coordinate, target, delta=1e-10)

    def test_line_oblique_with_both_direction_signs(self):
        # Offset from the expected foot is (2, -1, 0), normal to (1, 2, 2).
        origin = [2, -3, 5]
        point = [1, -10, -1]
        for direction in ([1, 2, 2], [-7, -14, -14]):
            with self.subTest(direction=direction):
                self.assert_point(core().call("c3d-project-point-line",
                                              point, origin, direction), [-1, -9, -1])

    def test_plane_shifted_oblique_with_both_normal_signs(self):
        # (-1, 3, 1) lies on the plane; query is offset by 2 * (1, 1, -1).
        origin = [2, -1, 0]
        point = [1, 5, -1]
        for normal in ([1, 1, -1], [-9, -9, 9]):
            with self.subTest(normal=normal):
                self.assert_point(core().call("c3d-project-point-plane",
                                              point, origin, normal), [-1, 3, 1])

    def test_point_already_on_geometry(self):
        for kind, point in (("line", [3, 1, 5]), ("plane", [1, 1, 4])):
            with self.subTest(kind=kind):
                self.assert_point(core().call("c3d-project-point-" + kind,
                                              point, [1, 1, 4], [2, 0, 1]), point)

    def test_incomplete_coordinates_are_rejected(self):
        for kind in ("line", "plane"):
            for point, origin in (([1, 2], [0, 0, 0]), ([1, 2, 3], [0, 0])):
                with self.subTest(kind=kind, point=point, origin=origin):
                    self.assertIsNone(core().call("c3d-project-point-" + kind,
                                                  point, origin, [1, 0, 0]))

    def test_zero_and_sub_tolerance_directions(self):
        for kind in ("line", "plane"):
            for direction in ([0, 0, 0], [4e-13, 0, 0]):
                with self.subTest(kind=kind, direction=direction):
                    self.assertIsNone(core().call("c3d-project-point-" + kind,
                                                  [3, 2, 1], [0, 0, 0], direction))


class BoundingBoxDistanceTests(unittest.TestCase):
    """The box gap bounds solid separation. It does not model solid contact."""

    def test_diagonal_gap_is_symmetric(self):
        a = [[0, 0, 0], [1, 1, 1]]
        b = [[4, -5, 0], [6, -4, 3]]
        # The boxes overlap in Z. X and Y separate them by 3 and 4.
        for first, second in ((a, b), (b, a)):
            self.assertAlmostEqual(core().call("c3d-d6-gap", first, second), 5.0)

    def test_touching_or_overlapping_boxes_have_zero_gap(self):
        a = [[0, 0, 0], [2, 2, 2]]
        for b in ([[2, 0, 0], [3, 2, 2]], [[1, 1, 1], [3, 3, 3]]):
            with self.subTest(b=b):
                self.assertEqual(core().call("c3d-d6-gap", a, b), 0.0)
