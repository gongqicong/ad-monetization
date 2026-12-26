"""核对已对齐的单日广告位明细。保留未知项，拒绝用差额倒推收入。"""
import argparse
import csv
from decimal import Decimal as D, InvalidOperation
from pathlib import Path

FIELDS = "placement kind estimated reported agg_impressions media_impressions".split()


def number(value):
    try:
        v = D(str(value))
    except InvalidOperation as exc:
        raise ValueError("数字缺失或无效") from exc
    if not v.is_finite() or v < 0:
        raise ValueError("请使用非负有限数值，冲正需单独处理")
    return v


def ecpm(amount, count):
    n = number(count)
    if n != int(n) or (not n and amount):
        raise ValueError("展示量应为整数，有收入时不可为零")
    return amount * 1000 / n if n else None


def reconcile(rows, paid, other, app):
    paid, other, app = map(number, (paid, other, app))
    seen, matched = set(), []
    total = reported = direct = D(0)
    for i, row in enumerate(rows, 2):
        key = (row.get("placement") or "").strip()
        if not key or key in seen or set(row) != set(FIELDS):
            raise ValueError(f"第 {i} 行标识为空、重复或列数有误")
        seen.add(key)
        real = number(row["reported"])
        media_price = ecpm(real, row["media_impressions"])
        if row["kind"] == "direct":
            if row["estimated"] or row["agg_impressions"]:
                raise ValueError("直投行不得同时提供聚合数据")
            direct += real
        elif row["kind"] == "matched":
            estimate = number(row["estimated"])
            price = ecpm(estimate, row["agg_impressions"])
            matched.append((key, estimate - real, price, media_price))
            total += estimate
            reported += real
        else:
            raise ValueError(f"第 {i} 行不是已匹配或直投，需先核对映射")
    if not matched:
        raise ValueError("缺少匹配明细")
    if total != paid + other:
        raise ValueError(f"聚合明细与全渠道合计相差 {total - paid - other} 元")
    if reported + direct != app:
        raise ValueError(f"广告源明细与应用日报相差 {reported + direct - app} 元")
    return sorted(matched, key=lambda r: -abs(r[1])), total - reported, direct, paid - app


def read_rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise ValueError("请核对 CSV 表头及顺序")
        return list(reader)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", nargs="?", default=Path(__file__).with_name("placements.csv"))
    p.add_argument("--paid", default="12600", help="投放渠道预估")
    p.add_argument("--other", default="900", help="其他渠道预估")
    p.add_argument("--app", default="11900", help="应用广告源日报")
    args = p.parse_args()
    try:
        details, spread, direct, diff = reconcile(read_rows(args.csv), args.paid, args.other, args.app)
    except (OSError, ValueError, csv.Error) as error:
        p.error(str(error))
    print("广告位 | 估值差 | 聚合 eCPM | 广告源 eCPM")
    for key, delta, x, y in details:
        print(key, *("—" if a is None else f"{a:.2f}" for a in (delta, x, y)), sep=" | ")
    print(f"投放渠道与应用差额 = {spread} − {args.other} − {direct} = {diff} 元")


if __name__ == "__main__":
    main()
