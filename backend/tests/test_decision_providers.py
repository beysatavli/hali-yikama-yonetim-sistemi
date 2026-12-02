import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import pytest
from PIL import Image

from app.schemas.carpet_analysis import FindingResult
from app.schemas.route_plan import Coordinates
from app.scripts import check_traffic_routing, evaluate_carpet_analysis
from app.scripts.evaluate_carpet_analysis import Manifest, evaluate, sample_paths
from app.services import carpet_analysis_provider
from app.services.road_matrix_service import RoutingError, google_matrix, osrm_matrix


def points(count):
    return [Coordinates(latitude=41, longitude=29 + index / 1000) for index in range(count)]


def test_osrm_deserializes_asymmetric_distances_and_missing_routes(monkeypatch):
    monkeypatch.setenv("ROUTING_OSRM_URL", "https://routing.example.test")
    def handler(request):
        assert request.url.path.startswith("/table/v1/driving/29.")
        assert request.url.params["annotations"] == "duration,distance"
        return httpx.Response(200, json={
            "code": "Ok", "distances": [[0, 2300], [None, 0]], "durations": [[0, 450], [None, 0]],
        })

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        matrix = osrm_matrix(client, points(2))
    assert matrix[0, 1].meters == 2300
    assert matrix[0, 1].seconds == 450
    assert matrix[1, 0] is None


def test_traffic_matrix_splits_full_route_and_tracks_traffic_fallback(monkeypatch):
    monkeypatch.setenv("ROUTING_GOOGLE_API_KEY", "provider-test-only")
    sizes = []
    reference = datetime.now(timezone.utc) + timedelta(hours=2)

    def handler(request):
        assert request.url.host == "routes.googleapis.com"
        assert request.headers["X-Goog-Api-Key"] == "provider-test-only"
        assert "status" in request.headers["X-Goog-FieldMask"]
        body = json.loads(request.content)
        assert body["routingPreference"] == "TRAFFIC_AWARE"
        assert datetime.fromisoformat(body["departureTime"]) == reference
        assert set(body["origins"][0]["waypoint"]["location"]["latLng"]) == {"latitude", "longitude"}
        rows, columns = len(body["origins"]), len(body["destinations"])
        sizes.append(rows * columns)
        entries = [
            {"originIndex": i, "destinationIndex": j, "condition": "ROUTE_EXISTS", "distanceMeters": 1500,
             "duration": "100.5s", **({"fallbackInfo": {"reason": "SERVER_ERROR"}} if j == 1 else {})}
            for i in range(rows) for j in range(columns)
        ]
        if len(sizes) == 2:
            entries[-1] = {"originIndex": rows - 1, "destinationIndex": columns - 1, "condition": "ROUTE_NOT_FOUND"}
        return httpx.Response(200, json=list(reversed(entries)))

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        matrix = google_matrix(client, points(26), reference)
    assert sizes == [624, 52]
    assert len(matrix) == 676
    assert matrix[25, 0].seconds == 100.5 and matrix[25, 0].traffic_applied is True
    assert matrix[25, 1].traffic_applied is False
    assert matrix[25, 25] is None


def test_unconfigured_and_invalid_routing_providers_are_distinct(monkeypatch):
    monkeypatch.delenv("ROUTING_OSRM_URL", raising=False)
    monkeypatch.delenv("ROUTING_GOOGLE_API_KEY", raising=False)
    def handler(_):
        return httpx.Response(200, json={"code": "Ok", "distances": [[0, 2]], "durations": [[0, 10]]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RoutingError) as unconfigured:
            osrm_matrix(client, points(2))
        assert unconfigured.value.status_code == 503
        monkeypatch.setenv("ROUTING_OSRM_URL", "https://routing.example.test")
        with pytest.raises(RoutingError) as invalid:
            osrm_matrix(client, points(2))
        assert invalid.value.status_code == 502


@pytest.mark.parametrize("case", ["valid", "refusal", "incomplete"])
def test_openai_adapter_requires_completed_structured_result(monkeypatch, case):
    for key, value in {
        "CARPET_ANALYSIS_PROVIDER": "openai", "CARPET_ANALYSIS_TOKEN": "provider-test-only",
        "CARPET_ANALYSIS_MODEL": "test-vision-model", "CARPET_ANALYSIS_MODEL_VERSION": "v1-test",
    }.items():
        monkeypatch.setenv(key, value)

    def handler(request):
        assert request.url == "https://api.openai.com/v1/responses"
        assert request.headers["Authorization"] == "Bearer provider-test-only"
        body = json.loads(request.content)
        image = body["input"][0]["content"][0]
        assert image == {"type": "input_image", "image_url": "data:image/jpeg;base64,am9i", "detail": "high"}
        assert body["store"] is False and body["text"]["format"]["strict"] is True
        definition = body["text"]["format"]["schema"]["$defs"]["CarpetFinding"]
        assert set(definition["required"]) == set(definition["properties"])
        assert "default" not in definition["properties"]["region"]
        entry = {"type": "output_text", "text": '{"image_usable":true,"findings":[]}'}
        if case == "refusal":
            entry = {"type": "refusal", "refusal": "test"}
        return httpx.Response(200, json={
            "status": "incomplete" if case == "incomplete" else "completed",
            "output": [{"type": "reasoning"}, {"type": "message", "content": [entry]}],
        })

    client_class = httpx.Client
    monkeypatch.setattr(carpet_analysis_provider.httpx, "Client",
                        lambda **kwargs: client_class(transport=httpx.MockTransport(handler), **kwargs))
    analyzer = carpet_analysis_provider.configured_analyzer()
    assert analyzer.version == "openai-v2/v1-test"
    if case == "valid":
        assert analyzer.analyze(b"job") == FindingResult(image_usable=True, findings=[])
    else:
        with pytest.raises(carpet_analysis_provider.AnalysisFailed):
            analyzer.analyze(b"job")


def test_local_vision_sends_image_to_loopback_and_validates_findings(monkeypatch):
    monkeypatch.setenv("CARPET_ANALYSIS_PROVIDER", "ollama")
    monkeypatch.setenv("CARPET_ANALYSIS_MODEL", "qwen3-vl:2b-instruct")
    monkeypatch.setenv("CARPET_ANALYSIS_MODEL_VERSION", "ollama/v1")
    monkeypatch.delenv("CARPET_ANALYSIS_TOKEN", raising=False)

    def handler(request):
        assert request.url == "http://127.0.0.1:11434/api/chat"
        assert "Authorization" not in request.headers
        body = json.loads(request.content)
        assert body["stream"] is False
        assert body["model"] == "qwen3-vl:2b-instruct"
        assert body["messages"][0]["images"] == ["am9i"]
        assert "findings" in body["format"]["properties"]
        content = json.dumps({
            "image_usable": True,
            "carpet_type": {"label": "Shaggy", "code": "shaggy", "confidence": 0.87},
            "texture": {"label": "Uzun havlı", "confidence": 0.91},
            "findings": [
                {"kind": "stain", "label": "Koyu iz", "confidence": 0.7, "description": "Ek alan"},
                {"kind": "damage", "label": "Koyu iz", "confidence": 0.7},
            ],
        }) + "\n1.0"
        return httpx.Response(200, json={"done": True, "message": {"content": content, "images": []}})

    client_class = httpx.Client
    monkeypatch.setattr(carpet_analysis_provider.httpx, "Client",
                        lambda **kwargs: client_class(transport=httpx.MockTransport(handler), **kwargs))
    analyzer = carpet_analysis_provider.configured_analyzer()
    assert analyzer.analyze(b"job") == FindingResult.model_validate({
        "image_usable": True,
        "carpet_type": {"label": "Shaggy", "code": "shaggy", "confidence": 0.87},
        "texture": {"label": "Uzun havlı", "confidence": 0.91},
        "findings": [{"kind": "stain", "label": "Koyu iz", "confidence": 0.7}],
    })


@pytest.mark.parametrize("case", [
    "complete", "blocked", "truncated", "invalid", "out_of_bounds", "quota", "bad_request", "retry", "busy",
])
def test_gemini_requires_completed_structured_response(monkeypatch, case):
    for key, value in {
        "CARPET_ANALYSIS_PROVIDER": "gemini", "GEMINI_API_KEY": "gemini-test-key",
        "CARPET_ANALYSIS_MODEL": "gemini-3.8-flash", "CARPET_ANALYSIS_MODEL_VERSION": "demo",
    }.items():
        monkeypatch.setenv(key, value)

    attempts = []
    pauses = []
    monkeypatch.setattr(carpet_analysis_provider, "uniform", lambda lower, upper: upper)
    monkeypatch.setattr(carpet_analysis_provider, "sleep", pauses.append)

    def handle(request):
        attempts.append(request)
        assert request.url == "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent"
        assert request.headers["x-goog-api-key"] == "gemini-test-key"
        assert "Authorization" not in request.headers
        data = json.loads(request.content)
        assert data["contents"][0]["parts"][0]["inlineData"] == {"mimeType": "image/jpeg", "data": "am9i"}
        config = data["generationConfig"]
        assert config["responseMimeType"] == "application/json"
        schema = config["responseJsonSchema"]
        findings = schema["properties"]["findings"]
        assert findings["items"]["$ref"] == "#/$defs/CarpetFinding"
        assert findings["maxItems"] == 3
        assert "pattern" not in schema["$defs"]["CarpetFinding"]["properties"]["label"]
        assert schema["$defs"]["CarpetFinding"]["properties"]["confidence"] == {"type": "number"}

        if case in {"quota", "bad_request"}:
            status = 429 if case == "quota" else 400
            return httpx.Response(status, json={"error": {"message": "provider detail"}})
        if case == "busy" or (case == "retry" and len(attempts) == 1):
            return httpx.Response(503, json={"error": {"message": "provider detail"}})
        if case == "blocked":
            return httpx.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}})
        returned_findings = {
            "invalid": None,
            "out_of_bounds": [{"kind": "stain", "label": "Leke", "confidence": 1.2}],
        }.get(case, [])
        parts = [
            {"text": "Internal model reasoning", "thought": True},
            {"text": '{"image_usable": true, '},
            {"text": '"findings": ' + json.dumps(returned_findings) + "}"},
        ]
        return httpx.Response(200, json={"candidates": [{
            "finishReason": "MAX_TOKENS" if case == "truncated" else "STOP", "content": {"parts": parts},
        }]})

    real_client = httpx.Client
    monkeypatch.setattr(carpet_analysis_provider.httpx, "Client",
                        lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs))
    analyzer = carpet_analysis_provider.configured_analyzer()
    assert analyzer.version == "gemini-v1/demo"
    if case in {"complete", "retry"}:
        assert analyzer.analyze(b"job") == FindingResult(image_usable=True, findings=[])
    else:
        with pytest.raises(carpet_analysis_provider.AnalysisFailed) as failure:
            analyzer.analyze(b"job")
        assert "provider detail" not in str(failure.value)
        if case == "busy":
            assert "Gemini şu anda yoğun" in str(failure.value)
    assert pauses == {"retry": [1], "busy": [1, 2]}.get(case, [])
    assert len(attempts) == len(pauses) + 1


def test_gemini_requires_its_own_key_and_a_plain_model_id(monkeypatch):
    monkeypatch.setenv("CARPET_ANALYSIS_PROVIDER", "gemini")
    monkeypatch.setenv("CARPET_ANALYSIS_MODEL", "gemini-3.8-flash")
    monkeypatch.setenv("CARPET_ANALYSIS_MODEL_VERSION", "v1")
    monkeypatch.setenv("CARPET_ANALYSIS_TOKEN", "different-provider-key")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(carpet_analysis_provider.AnalysisUnavailable, match="GEMINI_API_KEY"):
        carpet_analysis_provider.configured_analyzer()
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    monkeypatch.setenv("CARPET_ANALYSIS_MODEL", "gemini-3.8-flash/invalid")
    with pytest.raises(carpet_analysis_provider.AnalysisUnavailable, match="model kimliği"):
        carpet_analysis_provider.configured_analyzer()


def test_local_vision_preserves_partial_suggestions_without_inventing_confidence():
    result = carpet_analysis_provider.parse_local_findings({
        "image_usable": True,
        "carpet_type": "shaggy",
        "texture": "Uzun havlı",
        "findings": [{
            "kind": "stain", "label": "Koyu iz", "confidence": 0.7,
            "region": {"left": 0.8, "right": 0.2, "top": 0.1, "bottom": 0.5},
            "severity": "moderate",
        }],
    })
    assert result.carpet_type.code == "shaggy" and result.carpet_type.confidence is None
    assert result.texture.label == "Uzun havlı" and result.texture.confidence is None
    finding, = result.findings
    assert finding.region is None and finding.severity == "moderate"


def test_evaluation_distinguishes_clean_unusable_and_provider_errors(tmp_path):
    manifest = Manifest.model_validate({"samples": [
        {"file": "clean.png", "expected": []}, {"file": "blur.png", "expected": None},
        {"file": "both.png", "expected": ["stain", "damage"]}, {"file": "missing.png", "expected": ["damage"]},
    ]})
    paths = sample_paths(tmp_path / "samples.json", manifest)
    for path in paths[:-1]:
        Image.new("RGB", (8, 8)).save(path)
    results = iter([
        FindingResult(image_usable=True, findings=[]),
        FindingResult(image_usable=False, findings=[]),
        FindingResult.model_validate({"image_usable": True, "findings": [
            {"kind": "stain", "label": "Leke", "confidence": 0.9},
        ]}),
    ])
    analyzer = SimpleNamespace(name="test", version="v1", analyze=lambda _: next(results))
    report = evaluate(analyzer, manifest, paths)
    assert report["exact_matches"] == 2 and report["failed"] == 1
    assert report["exact_match_rate"] == 0.5
    assert report["cases"][1]["predicted"] is None
    assert report["findings"]["stain"]["precision"] == 1
    assert report["findings"]["damage"]["recall"] == 0


def test_manifest_check_counts_valid_labels_without_provider(tmp_path, monkeypatch, capsys):
    manifest = tmp_path / "samples.json"
    manifest.write_text(json.dumps({"samples": [
        {"file": "clean.png", "expected": []},
        {"file": "blur.png", "expected": None},
        {"file": "both.png", "expected": ["stain", "damage"]},
        {"file": "broken.png", "expected": ["damage"]},
    ]}))
    for name in ("clean.png", "blur.png", "both.png"):
        Image.new("RGB", (8, 8)).save(tmp_path / name)
    (tmp_path / "broken.png").write_text("not an image")

    def provider_must_not_run():
        pytest.fail("Yerel kontrol sağlayıcıyı çağırmamalı.")

    monkeypatch.setattr(evaluate_carpet_analysis, "configured_analyzer", provider_must_not_run)
    monkeypatch.setattr("sys.argv", ["evaluate_carpet_analysis", str(manifest), "--check-only"])
    with pytest.raises(SystemExit) as error:
        evaluate_carpet_analysis.main()
    assert error.value.code == 1
    report = json.loads(capsys.readouterr().out)
    assert report["samples"] == 4 and report["valid"] == 3
    assert report["label_counts"] == {"clean": 1, "unusable": 1, "stain_and_damage": 1, "stain": 0, "damage": 0}
    assert [item["file"] for item in report["invalid"]] == ["broken.png"]


@pytest.mark.parametrize("fallback", [False, True])
def test_traffic_check_requires_traffic_in_both_directions(tmp_path, monkeypatch, capsys, fallback):
    monkeypatch.setenv("ROUTING_GOOGLE_API_KEY", "provider-test-only")
    monkeypatch.setattr("sys.argv", ["check_traffic_routing", "--env-file", str(tmp_path / ".env")])

    def handler(request):
        body = json.loads(request.content)
        assert body["routingPreference"] == "TRAFFIC_AWARE"
        assert datetime.fromisoformat(body["departureTime"]) > datetime.now(timezone.utc)
        assert len(body["origins"]) == len(body["destinations"]) == 2
        entries = [
            {"originIndex": origin, "destinationIndex": destination, "condition": "ROUTE_EXISTS",
             "distanceMeters": 1300, "duration": "210s"}
            for origin in range(2) for destination in range(2)
        ]
        if fallback:
            entries[2]["fallbackInfo"] = {"reason": "SERVER_ERROR"}
        return httpx.Response(200, json=entries)

    client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: client(transport=httpx.MockTransport(handler), **kwargs))
    if fallback:
        with pytest.raises(SystemExit) as error:
            check_traffic_routing.main()
        assert error.value.code == 1
    else:
        check_traffic_routing.main()
    report = json.loads(capsys.readouterr().out)
    assert report["confirmed"] is not fallback
    assert [leg["traffic_applied"] for leg in report["legs"]] == [True, not fallback]
