import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


@pytest.fixture(scope="session")
def spark():
    from admission_core.spark import build_spark
    session = build_spark({"spark": {"master": "local[2]", "shuffle_partitions": 2, "driver_memory": "2g"}},
                          "admission-tests")
    yield session
    session.stop()


class FakeConfig:
    """Cấu hình tối thiểu cho kiểm thử, cùng giao diện với admission_core.config.Config."""

    def __init__(self, raw, root):
        self.raw, self.root = raw, Path(root)

    def __getitem__(self, key):
        return self.raw[key]

    @property
    def scope(self):
        return self.raw["scope"]

    def path(self, name):
        return self.root / self.raw["paths"][name]

    def lake(self, *parts):
        return self.path("lakehouse").joinpath(*parts)
