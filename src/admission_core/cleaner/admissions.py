"""Cleaner cho dữ liệu tuyển sinh: điểm chuẩn, danh mục ngành, danh mục tổ hợp -> silver/cutoff_scores, majors, score_blocks."""
import re
import unicodedata
from functools import reduce

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import BooleanType

from admission_core.cleaner.text import repair_mojibake, resolve_major, strip_accents

# Trường bắt buộc của một dòng điểm chuẩn; thiếu một trường thì dòng không mang nghĩa.
REQUIRED_FIELDS = ["school_id", "score_code", "score_name", "score_mark", "score_year", "score_admission_name"]
# Lý do không hợp lệ, xét theo thứ tự; null nghĩa là dòng hợp lệ.
CLEAN_ISSUE_ORDER = ["missing_required_field", "invalid_year", "non_positive_mark", "duplicate_row"]
DUPLICATE_KEY = ["school_id", "score_code", "blocks_key", "score_mark", "score_year", "score_admission_name"]
CUTOFF_COLUMNS = ["row_id", "school_id", "school_name", "school_type", "school_short_name", "province_id",
                  "province_name", "score_code", "score_name", "score_admission_name", "score_year", "score_mark",
                  "score_blocks", "blocks_listed", "weighted_subject", "score_introtext", "major_name",
                  "major_group_name", "major_mapping_method", "clean_issue"]


def _tidy_text(frame: DataFrame) -> DataFrame:
    """Thay xuống dòng bằng khoảng trắng, cắt khoảng trắng hai đầu và đổi chuỗi rỗng thành null ở mọi cột chuỗi.

    Args:
        frame: DataFrame bất kỳ.

    Returns:
        DataFrame cùng schema, các cột chuỗi đã được làm gọn.
    """
    text = {name for name, kind in frame.dtypes if kind == "string"}
    return frame.select(*[
        F.nullif(F.trim(F.regexp_replace(F.col(c), r"[\r\n]+", " ")), F.lit("")).alias(c) if c in text else F.col(c)
        for c in frame.columns])


def _split_codes(column: str, catalog=None):
    """Tách một chuỗi danh sách mã (phân tách bởi ";" hoặc ",") thành mảng mã viết hoa, không trùng.

    Khoảng trắng bên trong một mã bị bỏ ("A 00" thành "A00"). Khi có `catalog`, mã dạng chữ + 2 ký tự trong đó
    chữ O, I, L bị gõ nhầm cho số 0, 1 ("COO", "DOI", "A0L") được sửa, nhưng chỉ khi mã đã sửa có trong catalog.

    Args:
        column: tên cột chuỗi.
        catalog: danh sách mã hợp lệ (ví dụ mã tổ hợp); None thì không sửa lỗi gõ.

    Returns:
        Biểu thức cột kiểu array<string>; chuỗi null cho mảng rỗng.
    """
    parts = F.split(F.coalesce(F.col(column), F.lit("")), r"[;,]")
    codes = F.transform(parts, lambda code: F.upper(F.regexp_replace(code, r"\s+", "")))
    if catalog:
        known = F.array(*[F.lit(c) for c in sorted(catalog)])

        def repair(code):
            fixed = F.concat(F.substring(code, 1, 1), F.translate(F.substring(code, 2, 2), "OIL", "011"))
            typo = code.rlike(r"^[A-Z][0-9OIL]{2}$") & ~F.array_contains(known, code) & F.array_contains(known, fixed)
            return F.when(typo, fixed).otherwise(code)

        codes = F.transform(codes, repair)
    return F.array_distinct(F.filter(codes, lambda code: code != ""))


def clean_majors(spark: SparkSession, config) -> DataFrame:
    """Làm sạch danh mục ngành.

    Args:
        spark: SparkSession.
        config: Config. Dùng paths.raw_majors.

    Returns:
        DataFrame cột major_group_id, major_group_name, major_id, major_name, major_description,
        score_codes (array<string>: các mã chương trình thuộc ngành) (bảng silver/majors).
    """
    majors = _tidy_text(spark.read.parquet(str(config.path("raw_majors"))))
    return majors.withColumn("score_codes", _split_codes("score_codes"))


# ---------------------------------------------------------------- danh mục tổ hợp
_SUBJECT_ALIASES = {
    "gdktpl": "gdkt&pl", "hóa": "hóa học", "lí": "vật lí", "địa": "địa lí", "tin": "tin học",
    "sinh": "sinh học", "văn": "ngữ văn", "năng kiếu báo chí": "năng khiếu báo chí",
}
_NOT_LETTER_AFTER = r"(?![^\W\d_])"


def _modern_tone(text: str) -> str:
    """Đưa dấu thanh về kiểu mới khi đứng cuối từ: hoá -> hóa, khoẻ -> khỏe, thuý -> thúy.

    Args:
        text: chuỗi chữ thường.

    Returns:
        Chuỗi đã đổi vị trí dấu thanh.
    """
    tone_o = {"à": "ò", "á": "ó", "ả": "ỏ", "ã": "õ", "ạ": "ọ"}
    tone_e = {"è": "ò", "é": "ó", "ẻ": "ỏ", "ẽ": "õ", "ẹ": "ọ"}
    tone_y = {"ỳ": "ù", "ý": "ú", "ỷ": "ủ", "ỹ": "ũ", "ỵ": "ụ"}
    text = re.sub(r"o([àáảãạ])" + _NOT_LETTER_AFTER, lambda m: tone_o[m.group(1)] + "a", text)
    text = re.sub(r"o([èéẻẽẹ])" + _NOT_LETTER_AFTER, lambda m: tone_e[m.group(1)] + "e", text)
    return re.sub(r"(?<!q)u([ỳýỷỹỵ])" + _NOT_LETTER_AFTER, lambda m: tone_y[m.group(1)] + "y", text)


def normalize_subject(value):
    """Chuẩn hóa tên môn trong danh mục tổ hợp, ví dụ "hoá" thành "Hóa học", "tiếng anh" thành "Tiếng Anh".

    Môn có nhiều lựa chọn được giữ dạng "A/B" và chuẩn hóa từng phần.

    Args:
        value: tên môn thô; None hoặc chuỗi rỗng cho None.

    Returns:
        Tên môn đã chuẩn hóa, hoặc None.
    """
    if value is None or not str(value).strip():
        return None
    text = re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(value)).strip()).lower().replace("lý", "lí")
    text = re.sub(r"\s*/\s*", "/", text)
    text = re.sub(r"\s*\)", ")", re.sub(r"\s*\(\s*", " (", text))
    parts = []
    for part in text.split("/"):
        part = _SUBJECT_ALIASES.get(_modern_tone(part.strip()), _modern_tone(part.strip()))
        part = re.sub(r"\btiếng (\w+)", lambda m: "Tiếng " + m.group(1).capitalize(), part)
        parts.append(part[:1].upper() + part[1:])
    return "/".join(parts)


def clean_score_blocks(spark: SparkSession, config) -> DataFrame:
    """Làm sạch danh mục tổ hợp xét tuyển (khoảng 300 dòng, xử lý trên driver).

    Args:
        spark: SparkSession.
        config: Config. Dùng paths.raw_score_blocks.

    Returns:
        DataFrame cột code (mã tổ hợp viết hoa) và subjects (array<string>: các môn đã chuẩn hóa, theo thứ tự)
        (bảng silver/score_blocks).
    """
    raw = spark.read.parquet(str(config.path("raw_score_blocks"))).collect()
    columns = [c for c in raw[0].asDict() if c.startswith("subject")] if raw else []
    rows = []
    for row in raw:
        subjects = [normalize_subject(row[c]) for c in columns]
        rows.append((str(row["code"]).strip().upper(), [s for s in subjects if s]))
    return spark.createDataFrame(rows, "code string, subjects array<string>").dropDuplicates(["code"])


# ---------------------------------------------------------------- điểm chuẩn
def _major_mapping(spark: SparkSession, cutoffs: DataFrame, majors: DataFrame) -> DataFrame:
    """Phân giải ngành cho mọi cặp (score_code, score_name) của các dòng điểm chuẩn hợp lệ.

    Args:
        spark: SparkSession.
        cutoffs: DataFrame dòng điểm chuẩn hợp lệ (cần score_code, score_name).
        majors: bảng silver/majors.

    Returns:
        DataFrame cột score_code, score_name, major_name, major_group_name, major_mapping_method.
    """
    choices = {}
    for row in majors.select(F.explode("score_codes").alias("score_code"), "major_name", "major_group_name").collect():
        choices.setdefault(row.score_code, []).append((row.major_name, row.major_group_name))
    pairs = cutoffs.select("score_code", "score_name").distinct().collect()
    resolved = [(p.score_code, p.score_name, *resolve_major(p.score_name, choices.get(str(p.score_code).upper(), [])))
                for p in pairs]
    schema = "score_code string, score_name string, major_name string, major_group_name string, major_mapping_method string"
    return spark.createDataFrame(resolved, schema)


def clean_cutoff_scores(spark: SparkSession, config, majors: DataFrame, blocks: DataFrame) -> tuple[DataFrame, dict]:
    """Làm sạch các dòng điểm chuẩn thô. Mọi dòng được giữ lại kèm clean_issue để kiểm toán.

    Quy tắc:
        - Làm gọn văn bản: xuống dòng thành khoảng trắng, cắt khoảng trắng, chuỗi rỗng thành null.
        - Sửa tên phương thức hỏng mã hóa (ký tự U+FFFD) về tên lành duy nhất khớp mẫu.
        - Tách score_blocks thành mảng mã tổ hợp (blocks_listed), bỏ khoảng trắng trong mã và sửa lỗi gõ O/I/L
          thay cho 0/1 khi mã đã sửa có trong danh mục tổ hợp.
        - Gắn cờ weighted_subject khi score_introtext chứa một từ khóa trong
          cleaner.cutoff_scores.weighted_subject_keywords. Điểm không bị quy đổi.
        - clean_issue theo CLEAN_ISSUE_ORDER: thiếu trường bắt buộc, năm ngoài cleaner.cutoff_scores.valid_years,
          điểm <= 0, hoặc trùng một dòng hợp lệ trước đó theo DUPLICATE_KEY.
        - Phân giải ngành cho dòng hợp lệ bằng resolve_major. Mã không có trong danh mục vẫn được giữ.

    Args:
        spark: SparkSession.
        config: Config. Dùng paths.raw_cutoff_scores và mục cleaner.cutoff_scores.
        majors: bảng silver/majors.
        blocks: bảng silver/score_blocks (danh mục mã tổ hợp).

    Returns:
        (cutoffs, audit):
            cutoffs: DataFrame theo CUTOFF_COLUMNS (bảng silver/cutoff_scores).
            audit: dict admission_method_repairs {tên hỏng mã hóa: tên đã sửa}.
    """
    settings = config["cleaner"]["cutoff_scores"]
    first_year, last_year = (int(v) for v in settings["valid_years"])
    keywords = [strip_accents(k) for k in settings["weighted_subject_keywords"]]
    catalog = [r.code for r in blocks.select("code").collect()]
    raw = spark.read.parquet(str(config.path("raw_cutoff_scores"))).withColumn("row_id", F.monotonically_increasing_id())
    tidy = _tidy_text(raw)

    methods = [r[0] for r in tidy.select("score_admission_name").distinct().collect()]
    fixes = repair_mojibake(methods)
    if fixes:
        tidy = tidy.replace(fixes, subset=["score_admission_name"])

    weighted = F.udf(lambda text: any(k in strip_accents(text) for k in keywords), BooleanType())
    rows = (tidy
            .withColumn("score_year", F.col("score_year").cast("int"))
            .withColumn("score_mark", F.col("score_mark").cast("double"))
            .withColumn("score_code", F.upper(F.col("score_code")))
            .withColumn("blocks_listed", _split_codes("score_blocks", catalog))
            .withColumn("weighted_subject", weighted(F.coalesce(F.col("score_introtext"), F.lit(""))))
            .withColumn("blocks_key", F.array_join(F.array_sort("blocks_listed"), ";")))

    missing = reduce(lambda a, b: a | b, [F.col(c).isNull() for c in REQUIRED_FIELDS])
    issue = (F.when(missing, "missing_required_field")
             .when(~F.col("score_year").between(first_year, last_year), "invalid_year")
             .when(F.col("score_mark") <= 0, "non_positive_mark"))
    rows = rows.withColumn("clean_issue", issue)
    first_copy = Window.partitionBy(F.col("clean_issue").isNull(), *DUPLICATE_KEY).orderBy("row_id")
    rows = rows.withColumn("clean_issue", F.when(F.col("clean_issue").isNull() & (F.row_number().over(first_copy) > 1),
                                                 F.lit("duplicate_row")).otherwise(F.col("clean_issue")))
    rows = rows.localCheckpoint(eager=True)

    valid = rows.filter(F.col("clean_issue").isNull())
    mapping = _major_mapping(spark, valid, majors)
    joined = rows.join(mapping, ["score_code", "score_name"], "left")
    # Chỉ dòng hợp lệ mang thông tin ngành.
    for column in ("major_name", "major_group_name", "major_mapping_method"):
        joined = joined.withColumn(column, F.when(F.col("clean_issue").isNull(), F.col(column)))
    return joined.select(*CUTOFF_COLUMNS), {"admission_method_repairs": fixes}
