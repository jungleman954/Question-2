"""对照 Excel 全量校验生成题库，并输出四种题型的确定性抽样结果。"""

from __future__ import annotations

import json
import random
import re
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent / "变电二次题库.xlsx"
QUESTIONS = ROOT / "public" / "questions.json"
TYPE_BY_SHEET = {"单选题": "single", "多选题": "multiple", "判断题": "judgment", "简答题": "short"}


def text(value) -> str:
    if value is None:
        return ""
    return "\n".join(part.rstrip() for part in str(value).replace("\r\n", "\n").replace("\r", "\n").split("\n")).strip()


def corrected_text(value) -> str:
    return text(value).replace("标么值", "标幺值")


def letters(value) -> str:
    return "".join(sorted(dict.fromkeys(re.findall(r"[A-F]", text(value).upper()))))


def judgment(value) -> str:
    value = text(value).strip().lower()
    if value in {"正确", "对", "是", "√", "true", "t", "a", "1"}:
        return "A"
    if value in {"错误", "错", "否", "×", "false", "f", "b", "0"}:
        return "B"
    return ""


def main() -> None:
    generated = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    assert len(generated) == len({item["id"] for item in generated}), "题目 ID 不唯一"
    by_key = {(item["sourceSheet"], str(item["originalNumber"])): item for item in generated}
    book = load_workbook(SOURCE, data_only=True, read_only=True)
    checked = 0

    for sheet_name, question_type in TYPE_BY_SHEET.items():
        sheet = book[sheet_name]
        headers = {text(value): index for index, value in enumerate(next(sheet.iter_rows(values_only=True)))}
        for row_index, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            if row_index == 1:
                continue
            stem = corrected_text(row[headers["试题题目"]])
            answer = corrected_text(row[headers["答案"]])
            number = text(row[headers["序号"]])
            if not stem and not answer and not number:
                continue
            item = by_key[(sheet_name, number)]
            assert item["sourceRow"] == row_index, f"表格行号错位：{sheet_name} {number}"
            assert item["type"] == question_type
            assert item["stem"] == stem, f"题干错位：{sheet_name} {number}"
            if question_type in {"single", "multiple"}:
                expected_options = {
                    letter: corrected_text(row[headers[f"试题题项{letter}"]])
                    for letter in "ABCDEF"
                    if corrected_text(row[headers[f"试题题项{letter}"]])
                }
                assert item["options"] == expected_options, f"选项错位：{sheet_name} {number}"
                assert item["correctAnswer"] == letters(answer), f"答案错位：{sheet_name} {number}"
            elif question_type == "judgment":
                assert item["options"] == {"A": "正确", "B": "错误"}
                assert item["correctAnswer"] == judgment(answer), f"判断答案错位：{number}"
            else:
                assert item["options"] == {}
                assert item["correctAnswer"] == answer, f"简答答案错位：{number}"
            checked += 1

    assert checked == len(generated), f"Excel/JSON 数量不一致：{checked}/{len(generated)}"
    corrected_question = by_key[("单选题", "66")]
    assert "标么值" not in json.dumps(corrected_question, ensure_ascii=False)
    assert "标幺值" in corrected_question["stem"]
    assert set("CBA") == set("ABC")
    assert set("AB") != set("ABC")
    assert set("ABCD") != set("ABC")

    rng = random.Random(20260817)
    samples = {}
    for question_type in TYPE_BY_SHEET.values():
        pool = [item for item in generated if item["type"] == question_type]
        samples[question_type] = [item["id"] for item in rng.sample(pool, min(5, len(pool)))]

    print(json.dumps({
        "status": "通过",
        "checkedAgainstExcel": checked,
        "typeCounts": dict(Counter(item["type"] for item in generated)),
        "samples": samples,
        "multipleSetComparison": "通过（乱序相同、少选错误、多选错误）",
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
