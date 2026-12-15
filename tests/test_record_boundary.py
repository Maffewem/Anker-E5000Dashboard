from types import SimpleNamespace

from app.collector import Collector
from app.storage import MinuteBucket


def test_interval_across_a_minute_boundary_is_split_between_the_minutes():
    written = []
    c = SimpleNamespace(
        storage=SimpleNamespace(prune=lambda: None), settings=SimpleNamespace(poll_seconds=5),
        _last_sample=3600 + 57.0, _bucket=MinuteBucket(3600), profile=SimpleNamespace(name="x"),
        snapshot={"battery_w": -3600, "grid_w": 3600}, _last_prune=10**9,
        _write=lambda b: written.append(b))
    Collector._record(c, 3660 + 2.0)  # 5 s since the last sample: 3 s before the boundary, 2 s after
    assert round(written[0].energy["charge_wh"], 3) == 3.0
    assert round(c._bucket.energy["charge_wh"], 3) == 2.0
