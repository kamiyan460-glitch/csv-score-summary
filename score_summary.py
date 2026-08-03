import sys
import io
import unicodedata

import pandas as pd

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

CSV_FILE = "課題2.csv"


def display_width(text):
    return sum(2 if unicodedata.east_asian_width(c) in "FWA" else 1 for c in text)


def pad(text, width, align="right"):
    pad_len = width - display_width(text)
    return " " * pad_len + text if align == "right" else text + " " * pad_len


def print_table(headers, rows):
    widths = [
        max(display_width(str(h)), *(display_width(str(r[i])) for r in rows))
        for i, h in enumerate(headers)
    ]

    header_line = "  ".join(pad(h, w) for h, w in zip(headers, widths))
    print(header_line)

    for row in rows:
        print("  ".join(pad(str(v), w) for v, w in zip(row, widths)))


def main():
    df = pd.read_csv(CSV_FILE)

    summary = df.groupby("名前")["スコア"].agg(
        合計点="sum",
        平均点="mean",
        最高点="max",
        最低点="min",
    ).round(1)

    summary = summary.reset_index()

    headers = list(summary.columns)
    rows = summary.values.tolist()
    print_table(headers, rows)


if __name__ == "__main__":
    main()
