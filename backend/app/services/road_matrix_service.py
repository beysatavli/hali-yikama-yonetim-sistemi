import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx

from app.schemas.route_plan import Coordinates, TravelMode


GOOGLE_MATRIX_URL = "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
GOOGLE_FIELDS = "originIndex,destinationIndex,status,condition,duration,distanceMeters,fallbackInfo"
MAX_MATRIX_BYTES = 1024 * 1024


class RoutingError(RuntimeError):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class TravelLeg:
    meters: float
    seconds: float
    traffic_applied: bool | None = None


Matrix = dict[tuple[int, int], TravelLeg | None]


def fetch_matrix_json(client: httpx.Client, method: str, url: httpx.URL | str, **options):
    try:
        with client.stream(method, url, **options) as response:
            response.raise_for_status()
            body = bytearray()
            for chunk in response.iter_bytes():
                if len(body) + len(chunk) > MAX_MATRIX_BYTES:
                    raise RoutingError("Rota sağlayıcısının yanıtı boyut sınırını aştı.")
                body.extend(chunk)
        return json.loads(body)
    except (httpx.HTTPError, ValueError, UnicodeError) as error:
        raise RoutingError("Rota sağlayıcısı geçerli bir yanıt vermedi.") from error


def validate_leg(meters, seconds, *, traffic_applied=None) -> TravelLeg:
    for value in (meters, seconds):
        if type(value) not in (int, float) or not 0 <= value <= 1_000_000_000:
            raise RoutingError("Rota sağlayıcısı geçersiz yol süresi veya mesafesi döndürdü.")
    return TravelLeg(meters, seconds, traffic_applied)


def osrm_matrix(client: httpx.Client, locations: list[Coordinates]) -> Matrix:
    try:
        base = httpx.URL(os.getenv("ROUTING_OSRM_URL", "").strip().rstrip("/"))
    except httpx.InvalidURL as error:
        raise RoutingError("Yol rota sağlayıcısı yapılandırılmamış.", 503) from error
    if base.scheme != "https" or not base.host or base.userinfo or base.query or base.fragment:
        raise RoutingError("Yol rota sağlayıcısı yapılandırılmamış.", 503)

    positions = ";".join(f"{location.longitude:.8f},{location.latitude:.8f}" for location in locations)
    response = fetch_matrix_json(client, "GET", str(base) + "/table/v1/driving/" + positions,
                                 params={"annotations": "duration,distance"})
    if not isinstance(response, dict) or response.get("code") != "Ok":
        raise RoutingError("Yol rota sağlayıcısı geçerli bir matris döndürmedi.")
    durations, distances = response.get("durations"), response.get("distances")
    size = len(locations)
    for table in (durations, distances):
        if not isinstance(table, list) or len(table) != size or any(
            not isinstance(row, list) or len(row) != size for row in table
        ):
            raise RoutingError("Yol rota sağlayıcısı eksik bir matris döndürdü.")

    return {(i, j): None if (seconds is None and meters is None) else validate_leg(meters, seconds)
            for i, rows in enumerate(zip(durations, distances))
            for j, (seconds, meters) in enumerate(zip(*rows))}


def google_matrix(client: httpx.Client, locations: list[Coordinates], reference: datetime) -> Matrix:
    token = os.getenv("ROUTING_GOOGLE_API_KEY", "").strip()
    if not token:
        raise RoutingError("Trafik rota sağlayıcısı yapılandırılmamış.", 503)

    waypoints = [{"waypoint": {"location": {"latLng": location.model_dump()}}} for location in locations]
    headers = {"X-Goog-Api-Key": token, "X-Goog-FieldMask": GOOGLE_FIELDS}
    body = {"destinations": waypoints, "travelMode": "DRIVE", "routingPreference": "TRAFFIC_AWARE"}
    if reference > datetime.now(timezone.utc) + timedelta(seconds=15):
        body["departureTime"] = reference.isoformat().replace("+00:00", "Z")
    matrix = {}
    rows_per_request = 625 // len(locations)
    for offset in range(0, len(locations), rows_per_request):
        origins = waypoints[offset:offset + rows_per_request]
        response = fetch_matrix_json(client, "POST", GOOGLE_MATRIX_URL, headers=headers,
                                     json=body | {"origins": origins})
        entries = parse_google_entries(response, len(origins), len(waypoints))
        matrix.update({(offset + i, j): leg for (i, j), leg in entries.items()})
    return matrix


def parse_google_entries(response, row_count: int, column_count: int) -> Matrix:
    if not isinstance(response, list) or len(response) != row_count * column_count:
        raise RoutingError("Trafik rota sağlayıcısı eksik bir matris döndürdü.")
    matrix = {}
    for item in response:
        if not isinstance(item, dict):
            raise RoutingError("Trafik rota sağlayıcısı geçersiz bir matris döndürdü.")
        # Proto JSON may omit fields with the default zero value.
        i, j = item.get("originIndex", 0), item.get("destinationIndex", 0)
        if (type(i) is not int or type(j) is not int or not 0 <= i < row_count
                or not 0 <= j < column_count or (i, j) in matrix):
            raise RoutingError("Trafik rota sağlayıcısı geçersiz matris indisleri döndürdü.")
        status, condition = item.get("status", {}), item.get("condition")
        if not isinstance(status, dict) or status.get("code", 0) != 0:
            raise RoutingError("Trafik rota sağlayıcısı bir yol süresini hesaplayamadı.")
        if condition == "ROUTE_NOT_FOUND":
            matrix[i, j] = None
            continue
        duration = item.get("duration")
        if condition != "ROUTE_EXISTS" or not isinstance(duration, str) or not re.fullmatch(r"\d{1,10}(\.\d{1,9})?s", duration):
            raise RoutingError("Trafik rota sağlayıcısı geçersiz bir yol süresi döndürdü.")
        matrix[i, j] = validate_leg(item.get("distanceMeters", 0), float(duration[:-1]),
                                    traffic_applied=not bool(item.get("fallbackInfo")))
    return matrix


def road_matrix(mode: TravelMode, locations: list[Coordinates], reference: datetime) -> Matrix:
    if len(locations) < 2:
        return {}
    with httpx.Client(timeout=httpx.Timeout(10, connect=3), trust_env=False) as client:
        if mode == "road":
            return osrm_matrix(client, locations)
        return google_matrix(client, locations, reference)
