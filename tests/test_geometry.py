import math
import unittest

from m43_pack.geometry import global_box_to_sensor, yaw_from_quaternion


def yaw_quaternion(angle):
    return [math.cos(angle / 2), 0.0, 0.0, math.sin(angle / 2)]


class GeometryTest(unittest.TestCase):
    def test_global_box_to_sensor_identity(self):
        center, rotation = global_box_to_sensor(
            [10, 2, 1],
            yaw_quaternion(0.4),
            [0, 0, 0],
            [1, 0, 0, 0],
            [0, 0, 0],
            [1, 0, 0, 0],
        )
        for actual, expected in zip(center, [10, 2, 1]):
            self.assertAlmostEqual(actual, expected)
        self.assertAlmostEqual(yaw_from_quaternion(rotation), 0.4)

    def test_global_box_to_rotated_sensor(self):
        center, rotation = global_box_to_sensor(
            [11, 1, 0],
            yaw_quaternion(math.pi / 2),
            [10, 0, 0],
            yaw_quaternion(math.pi / 2),
            [1, 0, 0],
            [1, 0, 0, 0],
        )
        for actual, expected in zip(center, [0, -1, 0]):
            self.assertAlmostEqual(actual, expected)
        self.assertAlmostEqual(yaw_from_quaternion(rotation), 0.0)


if __name__ == "__main__":
    unittest.main()

