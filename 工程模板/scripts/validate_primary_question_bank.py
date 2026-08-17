"""全量对照“变电一次.xlsx”和生成后的静态题库。"""

from __future__ import annotations

import json
import random
import re
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent / "变电一次.xlsx"
QUESTIONS = ROOT / "public" / "questions-primary.json"
VALID_TYPES = {"单选题": "single", "多选题": "multiple", "判断题": "judgment"}
FORBIDDEN_KEYS = {"basis", "依据", "source", "出处", "author", "出题人", "level", "适用等级", "difficulty", "难度", "score", "答题分数", "answerTime", "答题时间"}


def text(value) -> str:
    if value is None:
        return ""
    return "\n".join(part.rstrip() for part in str(value).replace("\r\n", "\n").replace("\r", "\n").split("\n")).strip()


def options(value) -> dict[str, str]:
    parts = []
    for part in text(value).split("$;$"):
        cleaned = re.sub(r"^\s*[A-F][.、．:：]\s*", "", part).strip()
        if cleaned:
            parts.append(cleaned)
    return {chr(65 + index): part for index, part in enumerate(parts)}


def answer(value) -> str:
    return "".join(sorted(dict.fromkeys(re.findall(r"[A-F]", text(value).upper()))))


def signature(item: dict) -> str:
    return json.dumps({
        "originalNumber": item["originalNumber"],
        "type": item["type"],
        "stem": item["stem"],
        "options": item["options"],
        "correctAnswer": item["correctAnswer"],
        "sourceSheet": item["sourceSheet"],
        "sourceRow": item["sourceRow"],
    }, ensure_ascii=False, sort_keys=True)


def main() -> None:
    generated = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    assert len(generated) == len({item["id"] for item in generated}), "题目 ID 不唯一"
    assert all(not (set(item) & FORBIDDEN_KEYS) for item in generated), "前端数据包含明确排除字段"

    expected: list[dict] = []
    book = load_workbook(SOURCE, data_only=True, read_only=True)
    for sheet in book.worksheets:
        for row_index, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            values = list(row) + [None] * max(0, 9 - len(row))
            raw_type = text(values[5])
            stem = text(values[6])
            if raw_type not in VALID_TYPES or not stem:
                continue
            leftmost = text(values[0])
            expected.append({
                "originalNumber": int(leftmost) if leftmost.isdigit() else leftmost,
                "type": VALID_TYPES[raw_type],
                "stem": stem,
                "options": options(values[7]),
                "correctAnswer": answer(values[8]),
                "sourceSheet": sheet.title,
                "sourceRow": row_index,
            })

    assert Counter(map(signature, generated)) == Counter(map(signature, expected)), "Excel 与 JSON 存在题号、题干、选项或答案错位"
    assert Counter(item["sourceSheet"] for item in generated) == {"变电检修（变压器）": 379, "Sheet1": 32}
    assert Counter(item["type"] for item in generated) == {"single": 182, "multiple": 79, "judgment": 150}
    assert all("$;$" not in option for item in generated for option in item["options"].values())
    assert set("CBA") == set("ABC") and set("AB") != set("ABC") and set("ABCD") != set("ABC")

    rng = random.Random(20260817)
    samples = {}
    for question_type in ("single", "multiple", "judgment"):
        pool = [item for item in generated if item["type"] == question_type]
        samples[question_type] = [item["id"] for item in rng.sample(pool, 5)]

    print(json.dumps({
        "status": "通过",
        "checkedAgainstExcel": len(expected),
        "typeCounts": dict(Counter(item["type"] for item in generated)),
        "sheetCounts": dict(Counter(item["sourceSheet"] for item in generated)),
        "samples": samples,
        "optionDelimiter": "$;$ 拆分通过",
        "forbiddenFields": "未写入前端数据",
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
