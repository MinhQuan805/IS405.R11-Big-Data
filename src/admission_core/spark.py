"""Khởi tạo SparkSession cục bộ, tự xử lý các biến môi trường gây xung đột trên Windows."""
import os
import sys
from pathlib import Path

from admission_core.config import PROJECT_ROOT

WINDOWS_FS_JAR = PROJECT_ROOT / "tools" / "hadoop-bare-naked-local-fs-0.1.0.jar"


def _prepare_environment():
    """Chuẩn hóa biến môi trường trước khi khởi tạo Spark.

    Đặt SPARK_HOME về bản PySpark trong môi trường ảo hiện tại (tránh SPARK_HOME toàn cục khác phiên bản),
    đặt PYSPARK_PYTHON là trình thông dịch đang chạy, và xóa PYSPARK_DRIVER_PYTHON(_OPTS) (ví dụ do Jupyter đặt).

    Args:
        Không có.

    Returns:
        
        None.
    """
    import pyspark

    # SPARK_HOME toàn cục có thể trỏ tới một bản Spark khác phiên bản PySpark trong .venv.
    os.environ["SPARK_HOME"] = str(Path(pyspark.__file__).parent)
    os.environ["PYSPARK_PYTHON"] = sys.executable
    for name in ("PYSPARK_DRIVER_PYTHON", "PYSPARK_DRIVER_PYTHON_OPTS"):
        os.environ.pop(name, None)


def build_spark(config=None, app_name="admission-spark"):
    """Khởi tạo SparkSession cục bộ theo mục `spark` của cấu hình.

    Trên Windows khi không có HADOOP_HOME, dùng filesystem BareLocalFileSystem (tệp jar trong tools/) thay cho winutils.

    Args:
        config: Config, dict cấu hình, hoặc None. Đọc các khóa spark.master (mặc định local[4]),
            spark.driver_memory (mặc định 4g), spark.shuffle_partitions (mặc định 8).
        app_name: tên ứng dụng Spark.

    Returns:
        
        SparkSession với múi giờ Asia/Ho_Chi_Minh, nén Parquet snappy, tắt Spark UI, log mức ERROR.

    Lỗi:
        RuntimeError trên Windows nếu thiếu tools/hadoop-bare-naked-local-fs-0.1.0.jar.
    """
    _prepare_environment()
    from pyspark.sql import SparkSession

    raw = getattr(config, "raw", config) or {}
    settings = dict(raw.get("spark", {}))
    builder = (SparkSession.builder.appName(app_name)
               .master(settings.get("master", "local[4]"))
               .config("spark.driver.memory", settings.get("driver_memory", "4g"))
               .config("spark.sql.shuffle.partitions", str(settings.get("shuffle_partitions", 8)))
               .config("spark.sql.session.timeZone", "Asia/Ho_Chi_Minh")
               .config("spark.sql.parquet.compression.codec", "snappy")
               .config("spark.ui.enabled", "false")
               .config("spark.ui.showConsoleProgress", "false"))
    if os.name == "nt" and not os.environ.get("HADOOP_HOME"):
        if not WINDOWS_FS_JAR.exists():
            raise RuntimeError("Thiếu tools/hadoop-bare-naked-local-fs-0.1.0.jar. Chạy scripts/setup_windows.ps1")
        builder = (builder.config("spark.driver.extraClassPath", str(WINDOWS_FS_JAR))
                   .config("spark.executor.extraClassPath", str(WINDOWS_FS_JAR))
                   .config("spark.hadoop.fs.file.impl", "com.globalmentor.apache.hadoop.fs.BareLocalFileSystem"))
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def to_uri(path) -> str:
    """Chuyển một đường dẫn thành chuỗi tuyệt đối để Spark đọc/ghi.

    Args:
        path: đường dẫn (str hoặc Path).

    Returns:
        
        Chuỗi đường dẫn tuyệt đối dùng dấu "/".
    """
    return Path(path).resolve().as_posix()
