"""Publication-grade matplotlib visualizations for CasablancaBox evaluations."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from casablanca_eval.metrics import DISPLAY_LABELS, MODALITIES, ScenarioResult

MODE_COLORS = {
    "Walking": "#4C78A8",
    "Bus": "#F58518",
    "CyclingRentalBike": "#54A24B",
    "Train": "#E45756",
}


def plot_main_mode_share(result: ScenarioResult, out_png: Path) -> None:
    labels = [DISPLAY_LABELS[m] for m in MODALITIES]
    values = [result.mode_share_pct[m] for m in MODALITIES]
    colors = [MODE_COLORS[m] for m in MODALITIES]

    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    bars = ax.bar(labels, values, color=colors, edgecolor="#222222", linewidth=0.6)
    ax.set_title(f"Main Mode Share — {result.name} (n={result.total_trips} trips)", fontsize=12, fontweight="bold")
    ax.set_ylabel("Share of Trips (%)")
    ax.set_ylim(0, max(values + [10.0]) * 1.18)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)

    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1.0,
            f"{val:.1f}%",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
        )

    fig.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)


def plot_top_sequences(result: ScenarioResult, out_png: Path, max_items: int = 10) -> None:
    top = result.top_sequences.head(max_items)
    if top.empty:
        return

    fig, ax = plt.subplots(figsize=(8.5, max(3.5, 0.45 * len(top) + 1.2)))
    y_labels = list(top.index)[::-1]
    counts = list(top.values)[::-1]
    bars = ax.barh(y_labels, counts, color="#4C78A8", edgecolor="#222222", linewidth=0.5)
    ax.set_title(f"Top Multimodal Trip Chains — {result.name}", fontsize=12, fontweight="bold")
    ax.set_xlabel("Trip Count")
    ax.set_xlim(0, max(counts) * 1.15)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)

    for bar, val in zip(bars, counts):
        ax.text(
            bar.get_width() + max(counts) * 0.015,
            bar.get_y() + bar.get_height() / 2,
            str(int(val)),
            va="center",
            ha="left",
            fontsize=9,
        )

    fig.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)


def plot_transit_occupancy(result: ScenarioResult, out_png: Path) -> None:
    df = result.transit_occupancy
    if df.empty or int(df["vehicles_dispatched"].sum()) == 0:
        return

    fig, axes = plt.subplots(1, 2, figsize=(9.0, 4.2))
    modes = df["mode"].tolist()
    colors = ["#F58518", "#E45756"][: len(modes)]

    dispatched = df["vehicles_dispatched"].tolist()
    b1 = axes[0].bar(modes, dispatched, color=colors, edgecolor="#222222", linewidth=0.6)
    axes[0].set_title("Transit Vehicles Dispatched", fontsize=11, fontweight="bold")
    axes[0].set_ylabel("Unique Vehicles")
    axes[0].set_ylim(0, max(dispatched + [1]) * 1.22)
    axes[0].grid(axis="y", linestyle="--", alpha=0.4)
    axes[0].set_axisbelow(True)
    for bar, val in zip(b1, dispatched):
        axes[0].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5, str(int(val)), ha="center", va="bottom", fontsize=9, fontweight="bold")

    peaks = df["peak_passengers"].tolist()
    b2 = axes[1].bar(modes, peaks, color=colors, edgecolor="#222222", linewidth=0.6)
    axes[1].set_title("Peak On-Board Passengers", fontsize=11, fontweight="bold")
    axes[1].set_ylabel("Passengers / Vehicle")
    axes[1].set_ylim(0, max(peaks + [1]) * 1.25)
    axes[1].grid(axis="y", linestyle="--", alpha=0.4)
    axes[1].set_axisbelow(True)
    for bar, val in zip(b2, peaks):
        axes[1].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.2, str(int(val)), ha="center", va="bottom", fontsize=9, fontweight="bold")

    fig.suptitle(f"Transit Service & Load — {result.name}", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)


def plot_mode_share_comparison(table: pd.DataFrame, out_png: Path) -> None:
    if table.empty:
        return

    scenarios = table["scenario"].tolist()
    pretty_scenarios = [s.replace("_", "\n") for s in scenarios]
    x = np.arange(len(scenarios))
    width = 0.19

    series_spec = [
        ("walking_pct", DISPLAY_LABELS["Walking"], MODE_COLORS["Walking"]),
        ("bus_pct", DISPLAY_LABELS["Bus"], MODE_COLORS["Bus"]),
        ("shared_bike_pct", DISPLAY_LABELS["CyclingRentalBike"], MODE_COLORS["CyclingRentalBike"]),
        ("tram_pct", DISPLAY_LABELS["Train"], MODE_COLORS["Train"]),
    ]

    fig, ax = plt.subplots(figsize=(max(8.5, 1.8 * len(scenarios)), 5.0))
    for idx, (col, label, color) in enumerate(series_spec):
        offset = (idx - 1.5) * width
        vals = table[col].tolist()
        bars = ax.bar(x + offset, vals, width, label=label, color=color, edgecolor="#222222", linewidth=0.5)
        for bar, v in zip(bars, vals):
            if v >= 1.0:
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height() + 0.8,
                    f"{v:.1f}",
                    ha="center",
                    va="bottom",
                    fontsize=7.5,
                )

    ax.set_title("CasablancaBox — Modal Split Across Policy & Disruption Scenarios", fontsize=12, fontweight="bold")
    ax.set_ylabel("Share of Trips (%)")
    ax.set_xticks(x)
    ax.set_xticklabels(pretty_scenarios, fontsize=9)
    max_val = max(table[["walking_pct", "bus_pct", "shared_bike_pct", "tram_pct"]].max().max(), 10.0)
    ax.set_ylim(0, max_val * 1.18)
    ax.legend(frameon=True, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.15))
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)

    fig.tight_layout()
    fig.savefig(out_png, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_transit_load_comparison(table: pd.DataFrame, out_png: Path) -> None:
    if table.empty:
        return

    scenarios = [s.replace("_", "\n") for s in table["scenario"].tolist()]
    x = np.arange(len(scenarios))
    width = 0.34

    fig, axes = plt.subplots(1, 2, figsize=(max(10.0, 2.1 * len(scenarios)), 4.6))

    # Left: Vehicles dispatched
    b_disp = table["bus_vehicles_dispatched"].tolist()
    t_disp = table["tram_vehicles_dispatched"].tolist()
    r1 = axes[0].bar(x - width / 2, b_disp, width, label="Bus (L300)", color=MODE_COLORS["Bus"], edgecolor="#222222", linewidth=0.5)
    r2 = axes[0].bar(x + width / 2, t_disp, width, label="Tram (T1)", color=MODE_COLORS["Train"], edgecolor="#222222", linewidth=0.5)
    axes[0].set_title("Vehicles Dispatched (07:00–10:00)", fontsize=11, fontweight="bold")
    axes[0].set_ylabel("Unique Vehicles")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(scenarios, fontsize=8.5)
    axes[0].set_ylim(0, max(b_disp + t_disp + [1]) * 1.22)
    axes[0].grid(axis="y", linestyle="--", alpha=0.4)
    axes[0].set_axisbelow(True)
    axes[0].legend()
    for bar in list(r1) + list(r2):
        h = bar.get_height()
        axes[0].text(bar.get_x() + bar.get_width() / 2, h + 0.6, f"{int(round(h))}", ha="center", va="bottom", fontsize=8)

    # Right: Peak passengers per vehicle
    b_pax = table["bus_peak_passengers"].tolist()
    t_pax = table["tram_peak_passengers"].tolist()
    p1 = axes[1].bar(x - width / 2, b_pax, width, label="Bus (L300)", color=MODE_COLORS["Bus"], edgecolor="#222222", linewidth=0.5)
    p2 = axes[1].bar(x + width / 2, t_pax, width, label="Tram (T1)", color=MODE_COLORS["Train"], edgecolor="#222222", linewidth=0.5)
    axes[1].set_title("Peak On-Board Passengers", fontsize=11, fontweight="bold")
    axes[1].set_ylabel("Max Passengers / Vehicle")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(scenarios, fontsize=8.5)
    axes[1].set_ylim(0, max(b_pax + t_pax + [1]) * 1.25)
    axes[1].grid(axis="y", linestyle="--", alpha=0.4)
    axes[1].set_axisbelow(True)
    axes[1].legend()
    for bar in list(p1) + list(p2):
        h = bar.get_height()
        axes[1].text(bar.get_x() + bar.get_width() / 2, h + 0.15, f"{int(round(h))}", ha="center", va="bottom", fontsize=8)

    fig.suptitle("CasablancaBox — Transit Supply & Peak Passenger Load by Scenario", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_png, dpi=150, bbox_inches="tight")
    plt.close(fig)
