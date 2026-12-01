"""Small, dependency-free quaternion and rigid-transform helpers.

nuScenes stores quaternions as [w, x, y, z].  All functions here preserve
that convention so the exported values can be compared to the source tables.
"""

from __future__ import annotations

import math
from typing import Iterable, List


def _vec(values: Iterable[float], length: int) -> List[float]:
    result = [float(v) for v in values]
    if len(result) != length:
        raise ValueError(f"expected {length} values, got {len(result)}")
    return result


def quat_normalize(q: Iterable[float]) -> List[float]:
    w, x, y, z = _vec(q, 4)
    norm = math.sqrt(w * w + x * x + y * y + z * z)
    if norm == 0:
        raise ValueError("zero quaternion")
    return [w / norm, x / norm, y / norm, z / norm]


def quat_conjugate(q: Iterable[float]) -> List[float]:
    w, x, y, z = quat_normalize(q)
    return [w, -x, -y, -z]


def quat_multiply(a: Iterable[float], b: Iterable[float]) -> List[float]:
    aw, ax, ay, az = quat_normalize(a)
    bw, bx, by, bz = quat_normalize(b)
    return quat_normalize(
        [
            aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
        ]
    )


def rotate_vector(q: Iterable[float], vector: Iterable[float]) -> List[float]:
    """Rotate a 3-vector by a unit quaternion without forming q*v*q^-1."""
    w, x, y, z = quat_normalize(q)
    vx, vy, vz = _vec(vector, 3)
    # Equivalent to v + 2*w*(u x v) + 2*(u x (u x v)).
    tx = 2.0 * (y * vz - z * vy)
    ty = 2.0 * (z * vx - x * vz)
    tz = 2.0 * (x * vy - y * vx)
    return [
        vx + w * tx + (y * tz - z * ty),
        vy + w * ty + (z * tx - x * tz),
        vz + w * tz + (x * ty - y * tx),
    ]


def quat_to_matrix(q: Iterable[float]) -> List[List[float]]:
    """Convert a nuScenes [w, x, y, z] quaternion to a 3x3 rotation matrix."""
    w, x, y, z = quat_normalize(q)
    return [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]


def sensor_to_sensor_extrinsic(
    source_translation: Iterable[float],
    source_rotation: Iterable[float],
    target_translation: Iterable[float],
    target_rotation: Iterable[float],
) -> List[List[float]]:
    """Return a 3x4 matrix mapping source-sensor points into target coordinates."""
    source_r = quat_to_matrix(source_rotation)
    target_r = quat_to_matrix(target_rotation)
    # Sensor poses map sensor -> ego, so source -> target is Rt_target * R_source.
    rotation = [
        [sum(target_r[k][i] * source_r[k][j] for k in range(3)) for j in range(3)]
        for i in range(3)
    ]
    source_t = _vec(source_translation, 3)
    target_t = _vec(target_translation, 3)
    delta = [source_t[i] - target_t[i] for i in range(3)]
    translation = [
        sum(target_r[k][i] * delta[k] for k in range(3)) for i in range(3)
    ]
    return [rotation[i] + [translation[i]] for i in range(3)]


def inverse_transform_point(
    point: Iterable[float], translation: Iterable[float], rotation: Iterable[float]
) -> List[float]:
    """Map a parent-frame point into a child frame described in the parent."""
    p = _vec(point, 3)
    t = _vec(translation, 3)
    return rotate_vector(quat_conjugate(rotation), [p[i] - t[i] for i in range(3)])


def global_box_to_sensor(
    center: Iterable[float],
    box_rotation: Iterable[float],
    ego_translation: Iterable[float],
    ego_rotation: Iterable[float],
    sensor_translation: Iterable[float],
    sensor_rotation: Iterable[float],
) -> tuple[List[float], List[float]]:
    """Convert a nuScenes global box pose into a sensor coordinate frame."""
    ego_center = inverse_transform_point(center, ego_translation, ego_rotation)
    sensor_center = inverse_transform_point(ego_center, sensor_translation, sensor_rotation)
    sensor_box_rotation = quat_multiply(
        quat_conjugate(sensor_rotation),
        quat_multiply(quat_conjugate(ego_rotation), box_rotation),
    )
    return sensor_center, sensor_box_rotation


def yaw_from_quaternion(q: Iterable[float]) -> float:
    w, x, y, z = quat_normalize(q)
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))

