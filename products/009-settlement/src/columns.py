"""Read the first CSV record for the buyer's mapping screen. Validate the full file in engine."""

import csv
import io
import re

from engine import FIELDS

LABELS = dict(
    row_id="행 ID",
    vendor="공급사",
    po="발주번호",
    line="발주행",
    sku="품목코드",
    date="일자",
    qty="수량",
    uom="단위",
    item="품명",
    price="단가",
    tax_code="과세유형",
    doc="전표번호",
    seq="전표행",
    ref="원거래 ID",
    net="공급가",
    vat="세액",
)
ALIASES = {k: (k, v) for k, v in LABELS.items()}
ALIASES.update(
    row_id=("row_id", "행 ID", "행번호", "행ID", "원장행ID"),
    vendor=("vendor", "공급사", "거래처", "공급사코드"),
    line=("line", "발주행", "발주행번호"),
    item=("item", "품명", "품목명"),
    po=("po", "발주번호", "발주 번호"),
    doc=("doc", "전표번호", "전표 번호"),
    seq=("seq", "전표행", "전표행번호"),
    net=("net", "공급가", "공급가액"),
    vat=("vat", "세액", "부가세"),
    tax_code=("tax_code", "과세유형", "세금코드"),
    ref=("ref", "원거래 ID", "참조ID", "원전표ID"),
)


def normalized(s):
    return "".join(s.split()).casefold()


KNOWN = {
    normalized(alias): field for field, aliases in ALIASES.items() for alias in aliases
}


def validate_header(head, name):
    if not head or any(
        not h.strip() or len(h) > 300 or re.search(r"[\x00-\x1f]", h) for h in head
    ):
        raise ValueError(f"{name} · 1행 · 열 이름이 비었거나 형식이 잘못되었습니다.")
    if len(set(head)) != len(head):
        raise ValueError(f"{name} · 1행 · 중복 열 이름을 정리하세요.")


def validate_mapping(kind, name, head, mapping):
    validate_header(head, name)
    for field in FIELDS[kind]:
        col = (mapping or {}).get(field, field)
        if KNOWN.get(normalized(col), field) != field or (
            field in head and col != field
        ):
            raise ValueError(
                f"{name} · 1행 · {LABELS[field]}와 {col} 열의 의미가 다릅니다."
            )


def columns(fs):
    schemas = {}
    for k, (name, data) in fs.items():
        try:
            reader = csv.reader(
                io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True
            )
            head = next(reader, [])
            example = next(reader, [])
        except (csv.Error, UnicodeDecodeError) as exc:
            raise ValueError(f"{name} · UTF-8 CSV 헤더와 첫 행을 확인하세요.") from exc
        validate_header(head, name)
        suggested = {}
        for field in FIELDS[k]:
            candidates = [h for h in head if KNOWN.get(normalized(h)) == field]
            if field in head:
                suggested[field] = field
            elif len(candidates) == 1:
                suggested[field] = candidates[0]
        schemas[k] = dict(
            names=head,
            example=[v[:120] for v in example],
            suggested=suggested,
            fields=[dict(key=f, label=LABELS[f]) for f in FIELDS[k]],
        )
    return schemas
