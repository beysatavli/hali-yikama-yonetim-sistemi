"""Google Routes test anahtarıyla İstanbul'daki iki örnek noktanın trafik matrisini doğrular."""
import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

from app.schemas.route_plan import Coordinates
from app.services.road_matrix_service import RoutingError, road_matrix


PUBLIC_POINTS = [
    Coordinates(latitude=40.99149, longitude=29.02362),
    Coordinates(latitude=40.98366, longitude=29.03566),
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=Path(__file__).resolve().parents[2] / ".env")
    args = parser.parse_args()
    load_dotenv(args.env_file)

    reference = datetime.now(timezone.utc) + timedelta(minutes=5)
    try:
        matrix = road_matrix("traffic", PUBLIC_POINTS, reference)
    except RoutingError as error:
        parser.exit(1, f"Trafik kontrolü başarısız. {error}\n")

    legs = []
    for origin, destination in [(0, 1), (1, 0)]:
        leg = matrix[origin, destination]
        legs.append({
            "origin": origin, "destination": destination,
            "distance_meters": leg.meters if leg else None,
            "duration_seconds": leg.seconds if leg else None,
            "traffic_applied": leg.traffic_applied if leg else None,
        })
    confirmed = all(leg["traffic_applied"] is True and leg["distance_meters"] > 0 and leg["duration_seconds"] > 0
                    for leg in legs)
    print(json.dumps({"traffic_reference_at": reference.isoformat(), "confirmed": confirmed, "legs": legs}, indent=2))
    if not confirmed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
