import json
import os

from lens_memory.aspect_ratios import AspectRatioLookup

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "aspectRatioCalculations.sample.json")


def test_lookup_hit():
    lookup = AspectRatioLookup(FIXTURE, "relativeMedianAspectRadio")
    assert lookup.enabled
    assert lookup.lookup("/media/Movies/Interstellar (2014).mkv") == "2.39"


def test_lookup_alternate_calculation_type():
    lookup = AspectRatioLookup(FIXTURE, "exactMaxHeightAspectRatio")
    assert lookup.lookup("/media/Movies/Interstellar (2014).mkv") == "2.40"


def test_lookup_miss_returns_none():
    lookup = AspectRatioLookup(FIXTURE, "relativeMedianAspectRadio")
    assert lookup.lookup("/media/Movies/Unknown.mkv") is None
    assert lookup.lookup(None) is None


def test_missing_calculation_type_returns_none():
    lookup = AspectRatioLookup(FIXTURE, "relativeMedianAspectRadio")
    # The Incredibles has no exact calc; lookup for it under a missing type is None.
    lookup2 = AspectRatioLookup(FIXTURE, "exactMaxHeightAspectRatio")
    assert lookup2.lookup("/media/Movies/The Incredibles (2004).mkv") is None
    assert lookup.lookup("/media/Movies/The Incredibles (2004).mkv") == "1.85"


def test_missing_file_disables_lookup():
    lookup = AspectRatioLookup("/nonexistent/path.json", "relativeMedianAspectRadio")
    assert not lookup.enabled
    assert lookup.lookup("/anything") is None


def test_no_path_disables_lookup():
    lookup = AspectRatioLookup(None, "relativeMedianAspectRadio")
    assert not lookup.enabled


def _write_json(path, data, mtime_ns):
    path.write_text(json.dumps(data), encoding="utf-8")
    os.utime(path, ns=(mtime_ns, mtime_ns))


def test_reloads_when_the_file_changes(tmp_path):
    path = tmp_path / "aspectRatioCalculations.json"
    _write_json(path, {"/media/a.mkv": {"relativeMedianAspectRadio": "2.39"}}, 1_000_000_000)
    lookup = AspectRatioLookup(str(path), "relativeMedianAspectRadio")
    assert lookup.lookup("/media/b.mkv") is None

    # The scanner adds new media while the service runs.
    _write_json(
        path,
        {
            "/media/a.mkv": {"relativeMedianAspectRadio": "2.39"},
            "/media/b.mkv": {"relativeMedianAspectRadio": "1.85"},
        },
        2_000_000_000,
    )
    assert lookup.lookup("/media/b.mkv") == "1.85"


def test_unchanged_file_is_not_read_again(tmp_path, monkeypatch):
    path = tmp_path / "aspectRatioCalculations.json"
    _write_json(path, {"/media/a.mkv": {"relativeMedianAspectRadio": "2.39"}}, 1_000_000_000)
    lookup = AspectRatioLookup(str(path), "relativeMedianAspectRadio")

    reads = []
    real_load = json.load
    monkeypatch.setattr(json, "load", lambda file: reads.append(1) or real_load(file))
    assert lookup.lookup("/media/a.mkv") == "2.39"
    assert lookup.lookup("/media/a.mkv") == "2.39"
    assert reads == []


def test_broken_rewrite_keeps_last_good_data(tmp_path):
    path = tmp_path / "aspectRatioCalculations.json"
    _write_json(path, {"/media/a.mkv": {"relativeMedianAspectRadio": "2.39"}}, 1_000_000_000)
    lookup = AspectRatioLookup(str(path), "relativeMedianAspectRadio")

    # A half-written file must not wipe the entries already loaded.
    path.write_text('{"/media/a.mkv": {', encoding="utf-8")
    os.utime(path, ns=(2_000_000_000, 2_000_000_000))
    assert lookup.lookup("/media/a.mkv") == "2.39"

    # Once the scanner finishes the write, the new version loads.
    _write_json(path, {"/media/a.mkv": {"relativeMedianAspectRadio": "1.78"}}, 3_000_000_000)
    assert lookup.lookup("/media/a.mkv") == "1.78"


def test_file_that_appears_after_startup_is_loaded(tmp_path):
    path = tmp_path / "aspectRatioCalculations.json"
    lookup = AspectRatioLookup(str(path), "relativeMedianAspectRadio")
    assert not lookup.enabled

    _write_json(path, {"/media/a.mkv": {"relativeMedianAspectRadio": "2.39"}}, 1_000_000_000)
    assert lookup.enabled
    assert lookup.lookup("/media/a.mkv") == "2.39"
