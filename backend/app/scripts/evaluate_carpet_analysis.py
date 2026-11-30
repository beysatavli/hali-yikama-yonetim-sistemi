"""Etiketli ve paylaşımına izin verilen halı örneklerinde analiz doğruluğunu ölçer."""
import argparse
import json
from pathlib import Path
from typing import Literal

from PIL import Image
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.services.carpet_analysis_provider import AnalysisFailed, AnalysisUnavailable, PhotoAnalyzer, analysis_photo, configured_analyzer
from app.services.photo_storage import MAX_PHOTO_BYTES, PhotoUploadError


FindingKind = Literal["stain", "damage"]
LABEL_GROUPS = {
    None: "unusable",
    (): "clean",
    ("stain",): "stain",
    ("damage",): "damage",
    ("damage", "stain"): "stain_and_damage",
}


class Sample(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file: str = Field(min_length=1, max_length=500)
    expected: set[FindingKind] | None


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    samples: list[Sample] = Field(min_length=1, max_length=500)


def sample_paths(path: Path, manifest: Manifest) -> list[Path]:
    directory = path.resolve().parent
    paths = []
    for sample in manifest.samples:
        relative = Path(sample.file)
        target = (directory / relative).resolve()
        if relative.is_absolute() or not target.is_relative_to(directory):
            raise ValueError("Örnek dosyaları manifest dizini içinde olmalıdır.")
        paths.append(target)
    if len(set(paths)) != len(paths):
        raise ValueError("Her görsel manifestte bir kez yer almalıdır.")
    return paths


def prepare_sample(path: Path) -> bytes:
    try:
        with path.open("rb") as file:
            content = file.read(MAX_PHOTO_BYTES + 1)
        if len(content) > MAX_PHOTO_BYTES:
            raise PhotoUploadError("Görsel 10 MiB sınırını aşıyor.")
        return analysis_photo(content)
    except (OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise PhotoUploadError("Fotoğraf okunamıyor veya bozuk.") from error


def check_samples(manifest: Manifest, paths: list[Path]) -> dict:
    counts = dict.fromkeys(LABEL_GROUPS.values(), 0)
    invalid = []
    for sample, path in zip(manifest.samples, paths, strict=True):
        try:
            prepare_sample(path)
        except PhotoUploadError as error:
            invalid.append({"file": sample.file, "error": str(error)})
            continue
        labels = None if sample.expected is None else tuple(sorted(sample.expected))
        counts[LABEL_GROUPS[labels]] += 1
    return {"samples": len(paths), "valid": len(paths) - len(invalid), "label_counts": counts, "invalid": invalid}


def evaluate(analyzer: PhotoAnalyzer, manifest: Manifest, paths: list[Path]) -> dict:
    cases = []
    matched = failed = 0
    counters = {kind: {"true_positive": 0, "false_positive": 0, "false_negative": 0} for kind in ("stain", "damage")}
    for sample, path in zip(manifest.samples, paths, strict=True):
        expected = sample.expected
        case = {"file": sample.file, "expected": None if expected is None else sorted(expected)}
        cases.append(case)
        try:
            result = analyzer.analyze(prepare_sample(path))
        except (AnalysisFailed, PhotoUploadError):
            case["error"] = "analysis_failed"
            failed += 1
            continue

        predicted = {finding.kind for finding in result.findings} if result.image_usable else None
        case["predicted"] = None if predicted is None else sorted(predicted)
        case["matched"] = predicted == expected
        matched += case["matched"]
        for kind, counts in counters.items():
            expected_kind, predicted_kind = kind in (expected or ()), kind in (predicted or ())
            counts["true_positive"] += expected_kind and predicted_kind
            counts["false_positive"] += not expected_kind and predicted_kind
            counts["false_negative"] += expected_kind and not predicted_kind

    for counts in counters.values():
        tp = counts["true_positive"]
        predicted = tp + counts["false_positive"]
        expected = tp + counts["false_negative"]
        counts["precision"] = round(tp / predicted, 4) if predicted else None
        counts["recall"] = round(tp / expected, 4) if expected else None

    return {
        "model": analyzer.name, "version": analyzer.version, "samples": len(cases), "failed": failed,
        "exact_matches": matched, "exact_match_rate": round(matched / len(cases), 4), "findings": counters, "cases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--check-only", action="store_true", help="Örnek dosyalarını sağlayıcıya göndermeden kontrol et.")
    parser.add_argument("--env-file", type=Path, default=Path(__file__).resolve().parents[2] / ".env")
    args = parser.parse_args()
    try:
        manifest = Manifest.model_validate_json(args.manifest.read_bytes())
        paths = sample_paths(args.manifest, manifest)
        if args.check_only:
            report = check_samples(manifest, paths)
        else:
            load_dotenv(args.env_file)
            report = evaluate(configured_analyzer(), manifest, paths)
    except (OSError, ValidationError, ValueError, AnalysisUnavailable) as error:
        parser.error(str(error))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report.get("invalid") or report.get("failed"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
