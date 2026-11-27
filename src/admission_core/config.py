"""Đọc cấu hình YAML và phân giải đường dẫn theo thư mục gốc dự án."""
from dataclasses import dataclass
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "pipeline.yaml"


@dataclass(frozen=True)
class Config:
    """Cấu hình pipeline đã đọc từ YAML.

    Thuộc tính:
        raw: nội dung YAML dạng dict (các mục paths, scope, cdf, trends, evaluation, model, quality_gate, spark).
        root: thư mục gốc dự án, dùng để phân giải đường dẫn tương đối trong mục `paths`.
    """
    raw: dict # Nội dung YAML
    root: Path # Root path

    def path(self, name: str) -> Path:
        """Đường dẫn tuyệt đối của một khóa trong mục `paths` của cấu hình.

        Args:
            name: Tên khóa trong `paths`, ví dụ "cutoff_scores", "models", "reports".

        Returns:
        
            Path tuyệt đối. Đường dẫn tương đối được ghép với `root`.

        Lỗi:
            KeyError nếu `name` không có trong `paths`.
        """
        value = Path(self.raw["paths"][name])
        return value if value.is_absolute() else self.root / value

    def lake(self, *parts: str) -> Path:
        """Đường dẫn tới một bảng trong lakehouse.

        Args:
            *parts: Các thành phần đường dẫn bên dưới thư mục lakehouse, ví dụ ("silver", "cdf").

        Returns:
        
            Path tuyệt đối, ví dụ <root>/lakehouse/silver/cdf.
        """
        return self.path("lakehouse").joinpath(*parts)

    def __getitem__(self, key):
        """Truy cập một mục cấp cao nhất của cấu hình, ví dụ config["trends"].

        Args:
            key: Tên mục cấu hình.

        Returns:
        
            Giá trị của mục (thường là dict).

        Lỗi:
            KeyError nếu mục không tồn tại.
        """
        return self.raw[key]

    @property
    def scope(self) -> dict:
        """Mục `scope`: phạm vi năm của bài toán.

        Returns:
        
            dict gồm first_year, last_year (năm có nhãn cuối), forecast_year (năm phục vụ dự báo),
            first_training_year (năm đầu có đặc trưng trễ).
        """
        return self.raw["scope"]


def load_config(path=None) -> Config:
    """Đọc tệp cấu hình YAML.

    Args:
        path: đường dẫn tệp YAML. None thì dùng config/pipeline.yaml của dự án.

    Returns:
        
        Config. Nếu tệp nằm trong thư mục tên "config" thì thư mục gốc là thư mục cha của nó,
        ngược lại là thư mục gốc dự án.
    """
    path = Path(path) if path else DEFAULT_CONFIG
    with path.open(encoding="utf-8") as stream:
        raw = yaml.safe_load(stream)
    root = path.resolve().parent.parent if path.resolve().parent.name == "config" else PROJECT_ROOT
    return Config(raw, root)
