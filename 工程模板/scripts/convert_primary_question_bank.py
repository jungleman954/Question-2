"""将“变电一次.xlsx”转换为现有前端可直接读取的独立静态题库。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT.parent / "变电一次.xlsx"
DEFAULT_OUTPUT = ROOT / "public" / "questions-primary.json"
DEFAULT_REPORT = ROOT / "reports" / "primary_question_bank_conversion.json"
BANK_ID = "substation-primary"
VALID_TYPES = {"单选题": "single", "多选题": "multiple", "判断题": "judgment"}
IGNORED_FIELDS = ["适用等级", "难度", "答题分数", "答题时间", "自变参数选项", "参数M数据集", "应变参数内容", "答案解析", "答案要点及评分标准", "依据 出处", "出题人", "备注", "知识点编码"]


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    return "\n".join(part.rstrip() for part in str(value).replace("\r\n", "\n").replace("\r", "\n").split("\n")).strip()


def clean_option(value: str) -> str:
    return re.sub(r"^\s*[A-F][.、．:：]\s*", "", value).strip()


def split_options(raw: str) -> dict[str, str]:
    parts = [clean_option(part) for part in raw.split("$;$")]
    parts = [part for part in parts if part]
    return {chr(65 + index): part for index, part in enumerate(parts)}


def normalize_letters(raw: str) -> str:
    return "".join(sorted(dict.fromkeys(re.findall(r"[A-F]", raw.upper()))))


def stable_id(sheet_name: str, source_id: str, stem: str, occurrence: int) -> str:
    digest = hashlib.sha1(f"{sheet_name}\n{stem}".encode("utf-8")).hexdigest()[:12]
    token = re.sub(r"\s+", "", source_id) or digest
    suffix = f":{occurrence}" if occurrence > 1 else ""
    return f"{BANK_ID}:{token}{suffix}"


def convert(source: Path, output: Path, report_path: Path) -> dict[str, Any]:
    book = load_workbook(source, data_only=True)
    formula_book = load_workbook(source, data_only=False)
    questions: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []
    sheet_summaries: list[dict[str, Any]] = []
    stem_counts: Counter[str] = Counter()
    id_occurrences: Counter[str] = Counter()
    missing_leftmost = 0
    missing_source_id = 0

    for sheet in book.worksheets:
        formula_sheet = formula_book[sheet.title]
        sheet_count = 0
        blank_rows = 0
        formula_cells: list[str] = []
        for row_index, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            values = list(row) + [None] * max(0, 18 - len(row))
            raw_type = clean_text(values[5])
            stem = clean_text(values[6])
            if raw_type not in VALID_TYPES or not stem:
                if not any(clean_text(value) for value in values[:18]):
                    blank_rows += 1
                continue

            question_type = VALID_TYPES[raw_type]
            raw_options = clean_text(values[7])
            raw_answer = clean_text(values[8])
            options = split_options(raw_options)
            correct_answer = normalize_letters(raw_answer)
            leftmost = clean_text(values[0])
            source_id = clean_text(values[4])
            original_number: int | str = int(leftmost) if leftmost.isdigit() else leftmost

            if not leftmost:
                missing_leftmost += 1
            if not source_id:
                missing_source_id += 1

            normalized_stem = re.sub(r"\s+", "", stem)
            stem_counts[normalized_stem] += 1
            identity = source_id or hashlib.sha1(f"{sheet.title}\n{stem}".encode("utf-8")).hexdigest()[:12]
            id_occurrences[identity] += 1
            question_id = stable_id(sheet.title, source_id, stem, id_occurrences[identity])

            issues: list[str] = []
            if not leftmost:
                issues.append("最左侧数字缺失")
            if not correct_answer:
                issues.append("答案为空或无法识别")
            if question_type == "single" and len(correct_answer) != 1:
                issues.append("单选题答案不是单个选项")
            if question_type == "multiple" and len(correct_answer) < 2:
                issues.append("多选题答案少于两个选项")
            if set(correct_answer) - set(options):
                issues.append(f"答案包含不存在的选项：{''.join(sorted(set(correct_answer) - set(options)))}")
            if len(options) < 2:
                issues.append("有效选项少于两个")
            normalized_options = [re.sub(r"\s+", "", value) for value in options.values()]
            if len(normalized_options) != len(set(normalized_options)):
                issues.append("存在重复选项文本")
            for issue in issues:
                anomalies.append({"sheet": sheet.title, "row": row_index, "originalNumber": original_number, "issue": issue, "severity": "warning"})

            questions.append({
                "id": question_id,
                "originalNumber": original_number,
                "sourceRow": row_index,
                "type": question_type,
                "stem": stem,
                "options": options,
                "correctAnswer": correct_answer,
                "chapter": "",
                "category": sheet.title,
                "sourceSheet": sheet.title,
            })
            sheet_count += 1

            for column_index in range(1, min(formula_sheet.max_column, 18) + 1):
                value = formula_sheet.cell(row=row_index, column=column_index).value
                if isinstance(value, str) and value.startswith("="):
                    formula_cells.append(formula_sheet.cell(row=row_index, column=column_index).coordinate)

        sheet_summaries.append({
            "name": sheet.title,
            "questionCount": sheet_count,
            "blankRowsIgnored": blank_rows,
            "formulaCellCount": len(formula_cells),
            "formulaCells": formula_cells,
        })

    for normalized_stem, count in stem_counts.items():
        if normalized_stem and count > 1:
            anomalies.append({"issue": "重复题目文本", "count": count, "stem": normalized_stem, "severity": "warning"})

    ids = [question["id"] for question in questions]
    if len(ids) != len(set(ids)):
        raise ValueError("生成了重复题目 ID")

    type_counts = Counter(question["type"] for question in questions)
    number_counts = Counter(str(question["originalNumber"]) for question in questions if question["originalNumber"] != "")
    report = {
        "questionBankId": BANK_ID,
        "source": str(source),
        "questionCount": len(questions),
        "typeCounts": dict(sorted(type_counts.items())),
        "sheets": sheet_summaries,
        "fieldMapping": {
            "最左侧数字（A列）": "originalNumber",
            "题型（F列）": "type",
            "试题正文（G列）": "stem",
            "试题选项（H列，按$;$拆分）": "options",
            "试题答案（I列）": "correctAnswer",
            "试题编号（E列）": "仅在存在时辅助生成稳定ID，不写入前端字段",
        },
        "ignoredFields": IGNORED_FIELDS,
        "missingLeftmostNumberCount": missing_leftmost,
        "missingSourceIdCount": missing_source_id,
        "nonUniqueOriginalNumbers": {key: count for key, count in sorted(number_counts.items()) if count > 1},
        "anomalyCount": len(anomalies),
        "anomalies": anomalies,
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(questions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("questionBankId", "questionCount", "typeCounts", "missingLeftmostNumberCount", "anomalyCount")}, ensure_ascii=False, indent=2))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    convert(args.source.resolve(), args.output.resolve(), args.report.resolve())


if __name__ == "__main__":
    main()
