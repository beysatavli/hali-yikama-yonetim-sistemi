from decimal import Decimal, ROUND_HALF_UP
from math import dist, isfinite

from app.schemas.carpet_analysis import MeasurementRead, PhotoPoint, ReferenceMeasurement


MIN_PIVOT = 1e-10
INVALID_CORNERS = "Köşeleri sol üstten başlayarak saat yönünde ve düz bir yüzeyde işaretleyin."


def clockwise_corners(points: list[PhotoPoint]) -> list[tuple[float, float]]:
    corners = [(point.x, point.y) for point in points]
    for index, (x, y) in enumerate(corners):
        bx, by = corners[(index + 1) % 4]
        cx, cy = corners[(index + 2) % 4]
        cross = (bx - x) * (cy - by) - (by - y) * (cx - bx)
        if cross <= 0.000001:
            raise ValueError(INVALID_CORNERS)
    return corners


def solve_projection(rows: list[list[float]]) -> list[float]:
    # Solve the eight equations of a plane-to-plane homography with partial pivoting.
    for column in range(8):
        pivot = max(range(column, 8), key=lambda row: abs(rows[row][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        pivot_value = rows[column][column]
        if abs(pivot_value) < MIN_PIVOT:
            raise ValueError(INVALID_CORNERS)
        rows[column] = [value / pivot_value for value in rows[column]]
        for row in range(8):
            if row != column:
                factor = rows[row][column]
                rows[row] = [value - factor * pivot_value for value, pivot_value in zip(rows[row], rows[column])]
    return [row[-1] for row in rows]


def estimate_carpet_area(data: ReferenceMeasurement) -> MeasurementRead:
    reference = clockwise_corners(data.reference_corners)
    carpet = clockwise_corners(data.carpet_corners)
    width, length = data.reference_width_m, data.reference_length_m
    projected_reference = [(0.0, 0.0), (width, 0.0), (width, length), (0.0, length)]
    rows = []
    for (x, y), (u, v) in zip(reference, projected_reference):
        # Center the origin inside the reference so the denominator is positive on its plane.
        x, y = x - reference[0][0], y - reference[0][1]
        rows.extend([
            [x, y, 1, 0, 0, 0, -u * x, -u * y, u],
            [0, 0, 0, x, y, 1, -v * x, -v * y, v],
        ])
    a, b, c, d, e, f, g, h = solve_projection(rows)
    rectified = []
    for x, y in carpet:
        x, y = x - reference[0][0], y - reference[0][1]
        denominator = g * x + h * y + 1
        if denominator <= 0.05:
            raise ValueError("Perspektif çok eğik. Referans ve halıyı aynı düzlemde tekrar çekin.")
        rectified.append(((a * x + b * y + c) / denominator, (d * x + e * y + f) / denominator))
    top_left, top_right, bottom_right, bottom_left = rectified
    widths = (dist(top_left, top_right), dist(bottom_left, bottom_right))
    lengths = (dist(top_left, bottom_left), dist(top_right, bottom_right))
    if any(
        not all(isfinite(side) and 0.05 <= side <= 50 for side in sides) or max(sides) > 1.3 * min(sides)
        for sides in (widths, lengths)
    ):
        raise ValueError("Ölçü güvenilir değil. Düz bir referansla fotoğrafı ve köşeleri yeniden işaretleyin.")
    width_m, length_m = (
        Decimal(str(sum(sides) / 2)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        for sides in (widths, lengths)
    )
    return MeasurementRead(width_m=width_m, length_m=length_m, sqm=width_m * length_m)
