"""Chuẩn hóa văn bản tiếng Việt và phân giải ngành, dùng chung cho Cleaner và phần phục vụ."""
import re
import unicodedata

REPLACEMENT_CHAR = "�"


def normalize_title(value) -> str:
    """Chuẩn hóa tên (trường, ngành, chương trình) để so khớp chuỗi.

    Chuyển chữ thường, "đ" thành "d", bỏ dấu tiếng Việt, chỉ giữ các cụm chữ-số và nối bằng một khoảng trắng.

    Args:
        value: giá trị cần chuẩn hóa (được ép kiểu str).

    Returns:
        Chuỗi đã chuẩn hóa, ví dụ "Kỹ thuật Hóa học (CT tiên tiến)" thành "ky thuat hoa hoc ct tien tien".
    """
    text = unicodedata.normalize("NFKD", str(value).lower().replace("đ", "d"))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " ".join(re.findall(r"[a-z0-9]+", text))


def strip_accents(value) -> str:
    """Bỏ dấu và chuyển chữ thường, giữ nguyên dấu câu và khoảng trắng (dùng để tìm từ khóa).

    Args:
        value: chuỗi đầu vào; None cho chuỗi rỗng.

    Returns:
        Chuỗi chữ thường không dấu, ví dụ "Toán nhân hệ số 2" thành "toan nhan he so 2".
    """
    if value is None:
        return ""
    text = unicodedata.normalize("NFD", str(value).lower())
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn").replace("đ", "d")


def repair_mojibake(values) -> dict:
    """Ghép các chuỗi hỏng mã hóa (chứa ký tự U+FFFD) với chuỗi lành tương ứng duy nhất.

    Mỗi cụm U+FFFD liên tiếp thay cho đúng một ký tự bị hỏng. Một chuỗi hỏng chỉ được sửa khi khớp với
    đúng một chuỗi lành trong cùng tập giá trị.

    Args:
        values: tập các giá trị phân biệt của một cột (chuỗi; None bị bỏ qua).

    Returns:
        dict {chuỗi hỏng: chuỗi lành} cho các chuỗi sửa được. Chuỗi hỏng không khớp duy nhất không có trong dict.
    """
    clean = sorted({v for v in values if v and REPLACEMENT_CHAR not in v})
    fixes = {}
    for broken in {v for v in values if v and REPLACEMENT_CHAR in v}:
        pieces = re.split(f"{REPLACEMENT_CHAR}+", broken)
        pattern = re.compile("^" + ".".join(re.escape(p) for p in pieces) + "$")
        matches = [c for c in clean if pattern.match(c)]
        if len(matches) == 1:
            fixes[broken] = matches[0]
    return fixes


def resolve_major(title, candidates):
    """Chọn ngành khi mã chương trình xuất hiện ở nhiều ngành của danh mục.

    Chỉ chấp nhận: mã thuộc đúng một ngành, tên trùng khớp tuyệt đối, hoặc một cụm tên ngành
    dài nhất duy nhất xuất hiện trong tên chương trình. Trường hợp còn lại trả về chưa xác định.
    Phép so khớp thử trên tên đã bỏ phần trong ngoặc trước, rồi đến tên đầy đủ.

    Args:
        title: tên chương trình (score_name).
        candidates: danh sách (major_name, major_group_name) của các ngành có chứa mã chương trình.

    Returns:
        (major_name, major_group_name, mapping_method) với mapping_method thuộc
        "code_not_in_catalog", "unique_code", "exact_title", "longest_title_phrase", "ambiguous".
        Hai phần tử đầu là None khi không phân giải được.
    """
    candidates = sorted(set(candidates))
    if not candidates:
        return None, None, "code_not_in_catalog"
    if len(candidates) == 1:
        return (*candidates[0], "unique_code")
    main = normalize_title(re.sub(r"\([^)]*\)", " ", str(title)))
    full = normalize_title(title)
    for text in dict.fromkeys([main, full]):
        exact = [c for c in candidates if normalize_title(c[0]) == text]
        if len(exact) == 1:
            return (*exact[0], "exact_title")
        matches = [c for c in candidates if f" {normalize_title(c[0])} " in f" {text} "]
        if matches:
            longest = max(len(normalize_title(c[0]).split()) for c in matches)
            best = [c for c in matches if len(normalize_title(c[0]).split()) == longest]
            if len(best) == 1:
                return (*best[0], "longest_title_phrase")
    return None, None, "ambiguous"
