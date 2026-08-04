"""
課題3.csv を読み込み、以下の3種類のグラフを画像ファイルとして保存する。
  1. 円グラフ  : 所属ごとの参加者数の内訳(パーセンテージ・ラベル付き)
  2. 棒グラフ  : 所属ごとの平均スコア(タイトル・軸ラベル・凡例付き)
  3. ヒストグラム: 全参加者のスコア分布
"""

import math

import matplotlib
matplotlib.use("Agg")  # 画面表示せずファイル保存のみ行う
import matplotlib.pyplot as plt
import pandas as pd

INPUT_CSV = "課題3.csv"

# 所属(カテゴリ)に割り当てる固定の配色。データに応じて出現順に先頭から割り当てる。
PALETTE = [
    "#2a78d6",  # blue
    "#eb6834",  # orange
    "#1baf7a",  # aqua
    "#eda100",  # yellow
    "#e87ba4",  # magenta
    "#008300",  # green
    "#4a3aa7",  # violet
    "#e34948",  # red
]

plt.rcParams["font.family"] = ["Yu Gothic", "Meiryo", "MS Gothic", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False


def load_data(path: str) -> pd.DataFrame:
    return pd.read_csv(path)


def build_color_map(categories: list[str]) -> dict[str, str]:
    return {cat: PALETTE[i % len(PALETTE)] for i, cat in enumerate(categories)}


def plot_pie(df: pd.DataFrame, color_map: dict[str, str], out_path: str) -> None:
    counts = df["所属"].value_counts().reindex(color_map.keys())
    colors = [color_map[c] for c in counts.index]
    total = counts.sum()

    fig, ax = plt.subplots(figsize=(7, 7))
    wedges, _texts, _autotexts = ax.pie(
        counts.values,
        labels=counts.index,
        autopct=lambda pct: f"{pct:.1f}%\n({round(pct / 100 * total)}人)",
        colors=colors,
        startangle=90,
        counterclock=False,
        textprops={"fontsize": 11},
        wedgeprops={"edgecolor": "white", "linewidth": 2},
    )
    ax.set_title("所属ごとの参加者数の内訳", fontsize=15, fontweight="bold")
    ax.axis("equal")
    ax.legend(
        wedges,
        [f"{name}({n}人)" for name, n in zip(counts.index, counts.values)],
        title="所属",
        loc="center left",
        bbox_to_anchor=(1.0, 0.5),
    )
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_bar(df: pd.DataFrame, color_map: dict[str, str], out_path: str) -> None:
    avg_scores = df.groupby("所属")["スコア"].mean().reindex(color_map.keys())
    colors = [color_map[c] for c in avg_scores.index]

    fig, ax = plt.subplots(figsize=(8, 6))
    bars = ax.bar(avg_scores.index, avg_scores.values, color=colors, width=0.6, edgecolor="white")

    for bar, value in zip(bars, avg_scores.values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.5,
            f"{value:.1f}",
            ha="center",
            va="bottom",
            fontsize=10,
        )

    ax.set_title("所属ごとの平均スコア", fontsize=15, fontweight="bold")
    ax.set_xlabel("所属", fontsize=12)
    ax.set_ylabel("平均スコア", fontsize=12)
    ax.set_ylim(0, 100)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)

    handles = [plt.Rectangle((0, 0), 1, 1, color=color_map[c]) for c in avg_scores.index]
    ax.legend(handles, avg_scores.index, title="所属", loc="center left", bbox_to_anchor=(1.0, 0.5))

    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_histogram(df: pd.DataFrame, out_path: str) -> None:
    scores = df["スコア"].dropna()
    n = len(scores)
    # スタージェスの公式でビン数を決定(データ件数に応じた適切な分割数)
    bin_count = max(5, math.ceil(math.log2(n) + 1))

    fig, ax = plt.subplots(figsize=(8, 6))
    ax.hist(scores, bins=bin_count, color=PALETTE[0], edgecolor="white", linewidth=1.2)

    mean_score = scores.mean()
    ax.axvline(mean_score, color=PALETTE[7], linestyle="--", linewidth=1.5, label=f"平均: {mean_score:.1f}点")

    ax.set_title("全参加者のスコア分布", fontsize=15, fontweight="bold")
    ax.set_xlabel("スコア", fontsize=12)
    ax.set_ylabel("人数", fontsize=12)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    ax.legend()

    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    df = load_data(INPUT_CSV)
    color_map = build_color_map(list(pd.unique(df["所属"])))

    plot_pie(df, color_map, "chart1_pie_所属別参加者数.png")
    plot_bar(df, color_map, "chart2_bar_所属別平均スコア.png")
    plot_histogram(df, "chart3_hist_スコア分布.png")

    print("3つのグラフ画像を保存しました:")
    print("  - chart1_pie_所属別参加者数.png")
    print("  - chart2_bar_所属別平均スコア.png")
    print("  - chart3_hist_スコア分布.png")


if __name__ == "__main__":
    main()
