"""将“变电二次题库.xlsx”转换为前端可直接读取的静态 JSON 题库。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT.parent / "变电二次题库.xlsx"
DEFAULT_OUTPUT = ROOT / "public" / "questions.json"
DEFAULT_REPORT = ROOT / "reports" / "question_bank_conversion.json"
BANK_ID = "substation-secondary"
TEXT_REPLACEMENTS = {"标么值": "标幺值"}

TYPE_BY_SHEET = {
    "单选题": "single",
    "多选题": "multiple",
    "判断题": "judgment",
    "简答题": "short",
}

HEADER_ALIASES = {
    "number": {"序号", "题号", "编号", "试题序号"},
    "stem": {"试题题目", "题目", "题干", "试题", "问题"},
    "answer": {"答案", "正确答案", "标准答案", "参考答案"},
    "chapter": {"章节", "章", "章节名称"},
    "category": {"分类", "专业分类", "知识模块", "类别"},
    "remark": {"备注", "说明"},
}


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join(part.rstrip() for part in text.split("\n"))
    return text.strip()


def apply_text_replacements(value: str) -> str:
    for old, new in TEXT_REPLACEMENTS.items():
        value = value.replace(old, new)
    return value


def normalized_header(value: Any) -> str:
    return re.sub(r"[\s:：()（）]", "", clean_text(value))


def detect_header_map(values: list[Any]) -> dict[str, int]:
    result: dict[str, int] = {}
    for index, raw in enumerate(values):
        header = normalized_header(raw)
        for field, aliases in HEADER_ALIASES.items():
            if header in {normalized_header(alias) for alias in aliases}:
                result[field] = index
        option_match = re.search(r"(?:试题题项|题项|选项)([A-F])$", header, re.IGNORECASE)
        if option_match:
            result[f"option_{option_match.group(1).upper()}"] = index
    return result


def find_header(sheet) -> tuple[int, dict[str, int]]:
    for row_index in range(1, min(sheet.max_row, 20) + 1):
        values = [cell.value for cell in sheet[row_index]]
        mapping = detect_header_map(values)
        if "stem" in mapping and "answer" in mapping:
            return row_index, mapping
    raise ValueError(f"Sheet“{sheet.title}”未识别到题目/答案表头")


def cell_value(sheet, row: int, column_index: int | None) -> Any:
    if column_index is None:
        return None
    return sheet.cell(row=row, column=column_index + 1).value


def normalize_letters(raw: str) -> str:
    text = raw.upper()
    text = re.sub(r"选项", "", text)
    letters = re.findall(r"[A-F]", text)
    return "".join(sorted(dict.fromkeys(letters)))


def normalize_judgment(raw: str) -> str:
    compact = re.sub(r"[\s。．.、,，;；:：]", "", raw).lower()
    positive = {"正确", "对", "是", "√", "true", "t", "a", "yes", "1"}
    negative = {"错误", "错", "否", "×", "false", "f", "b", "no", "0"}
    if compact in positive:
        return "A"
    if compact in negative:
        return "B"
    return ""


def stable_id(question_type: str, original_number: str, stem: str, duplicate: bool) -> str:
    number_token = re.sub(r"\s+", "", original_number)
    if number_token and not duplicate:
        return f"{BANK_ID}:{question_type}:{number_token}"
    digest = hashlib.sha1(stem.encode("utf-8")).hexdigest()[:12]
    prefix = number_token or "missing"
    return f"{BANK_ID}:{question_type}:{prefix}:{digest}"


def convert(source: Path, output: Path, report_path: Path) -> dict[str, Any]:
    formula_book = load_workbook(source, data_only=False)
    value_book = load_workbook(source, data_only=True)
    questions: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []
    text_corrections: list[dict[str, Any]] = []
    sheet_summaries: list[dict[str, Any]] = []
    seen_stems: dict[str, list[str]] = defaultdict(list)

    for sheet in formula_book.worksheets:
        value_sheet = value_book[sheet.title]
        question_type = TYPE_BY_SHEET.get(sheet.title)
        if not question_type:
            anomalies.append({"sheet": sheet.title, "issue": "未识别的 Sheet，未静默删除", "severity": "error"})
            continue

        header_row, mapping = find_header(sheet)
        raw_rows: list[dict[str, Any]] = []
        number_counts: Counter[str] = Counter()
        blank_rows = 0
        formula_cells: list[str] = []

        for row_index in range(header_row + 1, sheet.max_row + 1):
            original_stem = clean_text(cell_value(value_sheet, row_index, mapping.get("stem")))
            original_answer = clean_text(cell_value(value_sheet, row_index, mapping.get("answer")))
            stem = apply_text_replacements(original_stem)
            answer_raw = apply_text_replacements(original_answer)
            original_number = clean_text(cell_value(value_sheet, row_index, mapping.get("number")))
            original_options = {
                letter: clean_text(cell_value(value_sheet, row_index, mapping.get(f"option_{letter}")))
                for letter in "ABCDEF"
            }
            option_values = {letter: apply_text_replacements(value) for letter, value in original_options.items()}
            chapter = clean_text(cell_value(value_sheet, row_index, mapping.get("chapter")))
            category = clean_text(cell_value(value_sheet, row_index, mapping.get("category")))
            remark = clean_text(cell_value(value_sheet, row_index, mapping.get("remark")))
            meaningful = [stem, answer_raw, original_number, chapter, category, remark, *option_values.values()]
            if not any(meaningful):
                blank_rows += 1
                continue
            changed_fields = []
            if stem != original_stem:
                changed_fields.append("题干")
            if answer_raw != original_answer:
                changed_fields.append("答案")
            changed_fields.extend(f"选项{letter}" for letter in "ABCDEF" if option_values[letter] != original_options[letter])
            if changed_fields:
                text_corrections.append({
                    "sheet": sheet.title,
                    "row": row_index,
                    "originalNumber": original_number,
                    "fields": changed_fields,
                    "replacement": TEXT_REPLACEMENTS,
                })
            raw_rows.append({
                "row": row_index,
                "stem": stem,
                "answerRaw": answer_raw,
                "originalNumber": original_number,
                "options": option_values,
                "chapter": chapter,
                "category": category,
                "remark": remark,
            })
            if original_number:
                number_counts[original_number] += 1

            for field_index in set(mapping.values()):
                value = sheet.cell(row=row_index, column=field_index + 1).value
                if isinstance(value, str) and value.startswith("="):
                    formula_cells.append(sheet.cell(row=row_index, column=field_index + 1).coordinate)

        for raw in raw_rows:
            row_index = raw["row"]
            stem = raw["stem"]
            answer_raw = raw["answerRaw"]
            original_number = raw["originalNumber"]
            options = {key: value for key, value in raw["options"].items() if value}
            duplicate_number = bool(original_number and number_counts[original_number] > 1)

            if question_type == "judgment":
                options = {"A": "正确", "B": "错误"}
                correct_answer = normalize_judgment(answer_raw)
            elif question_type == "short":
                options = {}
                correct_answer = answer_raw
            else:
                correct_answer = normalize_letters(answer_raw)

            issue_list: list[str] = []
            if not original_number:
                issue_list.append("缺失题号")
            if duplicate_number:
                issue_list.append("重复题号")
            if not stem:
                issue_list.append("题干为空")
            if not correct_answer:
                issue_list.append("答案为空或格式无法识别")
            if question_type == "single" and len(correct_answer) != 1:
                issue_list.append("单选题答案不是单个选项")
            if question_type == "multiple" and len(correct_answer) < 2:
                issue_list.append("多选题答案少于两个选项")
            if question_type in {"single", "multiple"}:
                missing_answer_options = sorted(set(correct_answer) - set(options))
                if missing_answer_options:
                    issue_list.append(f"答案包含不存在的选项：{''.join(missing_answer_options)}")
                if len(options) < 2:
                    issue_list.append("客观题有效选项少于两个")
            normalized_options = [re.sub(r"\s+", "", value) for value in options.values()]
            if len(normalized_options) != len(set(normalized_options)):
                issue_list.append("存在重复选项文本")

            for issue in issue_list:
                anomalies.append({
                    "sheet": sheet.title,
                    "row": row_index,
                    "originalNumber": original_number,
                    "issue": issue,
                    "severity": "warning",
                })

            question_id = stable_id(question_type, original_number, stem, duplicate_number)
            item = {
                "id": question_id,
                "originalNumber": int(original_number) if original_number.isdigit() else original_number,
                "sourceRow": row_index,
                "type": question_type,
                "stem": stem,
                "options": options,
                "correctAnswer": correct_answer,
                "chapter": raw["chapter"],
                "category": raw["category"] or sheet.title,
                "sourceSheet": sheet.title,
            }
            questions.append(item)
            seen_stems[re.sub(r"\s+", "", stem)].append(question_id)

        if formula_cells:
            anomalies.append({
                "sheet": sheet.title,
                "issue": f"发现 {len(formula_cells)} 个 Excel 公式单元格；已使用缓存值",
                "formulaCells": formula_cells,
                "severity": "info",
            })

        sheet_summaries.append({
            "name": sheet.title,
            "type": question_type,
            "headerRow": header_row,
            "fields": {key: sheet.cell(header_row, column=index + 1).value for key, index in mapping.items()},
            "questionCount": len(raw_rows),
            "blankRowsIgnored": blank_rows,
            "formulaCellCount": len(formula_cells),
            "mergedRanges": [str(value) for value in sheet.merged_cells.ranges],
        })

    for normalized_stem, ids in seen_stems.items():
        if normalized_stem and len(ids) > 1:
            anomalies.append({
                "questionIds": ids,
                "issue": "重复题目文本",
                "severity": "warning",
            })

    ids = [item["id"] for item in questions]
    duplicate_ids = [key for key, count in Counter(ids).items() if count > 1]
    if duplicate_ids:
        raise ValueError(f"生成了重复 ID：{duplicate_ids[:5]}")

    type_counts = Counter(item["type"] for item in questions)
    categories = sorted({item["category"] for item in questions if item["category"]})
    chapters = sorted({item["chapter"] for item in questions if item["chapter"]})
    report = {
        "questionBankId": BANK_ID,
        "source": str(source),
        "sheetCount": len(formula_book.sheetnames),
        "sheets": sheet_summaries,
        "questionCount": len(questions),
        "typeCounts": dict(sorted(type_counts.items())),
        "categories": categories,
        "chapters": chapters,
        "anomalyCount": len(anomalies),
        "anomalies": anomalies,
        "textCorrections": text_corrections,
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(questions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("questionBankId", "questionCount", "typeCounts", "anomalyCount")}, ensure_ascii=False, indent=2))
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
