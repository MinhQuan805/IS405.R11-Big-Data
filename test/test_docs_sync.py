"""Đồng bộ tài liệu (CLAUDE.md mục 1.4, 4): báo cáo và slide dùng cùng tệp BibTeX, và mọi số của chúng có trong đặc tả."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "report"
SKIP = re.compile(r"\\(node|draw|fill|path|coordinate|foreach|def|setlength|vspace|hspace|includegraphics|column|"
                  r"resizebox|scalebox|pgfplotsset)|symbolic x coords|cm|pt\b|em\b|textwidth|linewidth|width")


def _numbers(text: str) -> set:
    return {x.replace(",", ".").rstrip("0") for x in re.findall(r"(?<![\w.])\d+[.,]\d{2,}", text.replace("{,}", ","))}


def test_bib_copies_identical():
    assert (REPORT / "main-report" / "references.bib").read_bytes() == (REPORT / "slide" / "references.bib").read_bytes()


def test_report_and_slide_numbers_in_spec():
    spec = _numbers((ROOT / "docs" / "draft" / "problem-specification.md").read_text(encoding="utf-8"))
    for tex in (REPORT / "main-report" / "main.tex", REPORT / "slide" / "main.tex"):
        # Ví dụ ghi rõ minh họa (CLAUDE.md mục 3) không lấy từ dữ liệu: bỏ khung slide hoặc đoạn báo cáo chứa nhãn đó.
        parts = re.split(r"\\begin\{frame\}|\n\s*\n", tex.read_text(encoding="utf-8"))
        text = "\n".join(p for p in parts if "minh họa" not in p and "illustration" not in p.lower())
        # shortcut: so khớp theo con số, không theo câu; dòng vẽ TikZ và kích thước bị bỏ qua.
        lines = [line for line in text.splitlines() if not SKIP.search(line)]
        missing = _numbers("\n".join(lines)) - spec
        assert not missing, f"{tex.name}: số không có trong đặc tả: {sorted(missing)}"
