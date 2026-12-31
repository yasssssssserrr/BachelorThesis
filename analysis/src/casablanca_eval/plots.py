"""Publication-grade matplotlib visualizations for CasablancaBox v2 evaluations."""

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
    "CarDriving": "#8B5CF6",
    "PetitTaxi": "#DC2626",
    "GrandTaxi": "#64748B",
    "Bus": "#F58518",
    "CyclingRentalBike": "#54A24B",
    "Tram": "#0D9488",
    "Train": "#17BECF",
}


def plot_main_mode_share(result: ScenarioResult, out_png: Path) -> None:
    labels = [DISPLAY_LABELS[m] for m in MODALITIES]
    values = [result.mode_share_pct[m] for m in MODALITIES]
    colors = [MODE_COLORS[m] for m in MODALITIES]

    fig, ax = plt.subplots(figsize=(9.0, 4.6))
    bars = ax.bar(labels, values, color=colors, edgecolor="#222222", linewidth=0.6)
    ax.set_title(f"Main Mode Share — {result.name} (n={result.total_trips} trips)", fontsize=12, fontweight="bold")
    ax.set_ylabel("Share of Trips (%)")
    ax.set_ylim(0, max(values + [10.0]) * 1.18)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", labelsize=8.5)

    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.8,
            f"{val:.1f}%",
            ha="center",
            va="bottom",
            fontsize=8.5,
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

    fig, axes = plt.subplots(1, 2, figsize=(max(9.5, 1.3 * len(df) + 3.0), 4.4))
    labels = [f"{r['line']}" for _, r in df.iterrows()]
    colors = [MODE_COLORS.get(r["mode"], "#F58518") for _, r in df.iterrows()]

    dispatched = df["vehicles_dispatched"].tolist()
    b1 = axes[0].bar(labels, dispatched, color=colors, edgecolor="#222222", linewidth=0.6)
    axes[0].set_title("Transit Vehicles Dispatched", fontsize=11, fontweight="bold")
    axes[0].set_ylabel("Unique Vehicles")
    axes[0].set_ylim(0, max(dispatched + [1]) * 1.22)
    axes[0].grid(axis="y", linestyle="--", alpha=0.4)
    axes[0].set_axisbelow(True)
    for bar, val in zip(b1, dispatched):
        axes[0].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5, str(int(val)), ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    peaks = df["peak_passengers"].tolist()
    b2 = axes[1].bar(labels, peaks, color=colors, edgecolor="#222222", linewidth=0.6)
    axes[1].set_title("Peak On-Board Passengers", fontsize=11, fontweight="bold")
    axes[1].set_ylabel("Passengers / Vehicle")
    axes[1].set_ylim(0, max(peaks + [1]) * 1.25)
    axes[1].grid(axis="y", linestyle="--", alpha=0.4)
    axes[1].set_axisbelow(True)
    for bar, val in zip(b2, peaks):
        axes[1].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.2, str(int(val)), ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    fig.suptitle(f"Transit Service & Load by Line — {result.name}", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)


def plot_mode_share_comparison(table: pd.DataFrame, out_png: Path) -> None:
    if table.empty:
        return

    scenarios = table["scenario"].tolist()
    pretty_scenarios = [s.replace("_", "\n") for s in scenarios]
    x = np.arange(len(scenarios))
    width = 0.105

    series_spec = [
        ("walking_pct", "walking_pct_sd", DISPLAY_LABELS["Walking"], MODE_COLORS["Walking"]),
        ("car_pct", "car_pct_sd", DISPLAY_LABELS["CarDriving"], MODE_COLORS["CarDriving"]),
        ("petit_taxi_pct", "petit_taxi_pct_sd", DISPLAY_LABELS["PetitTaxi"], MODE_COLORS["PetitTaxi"]),
        ("grand_taxi_pct", "grand_taxi_pct_sd", DISPLAY_LABELS["GrandTaxi"], MODE_COLORS["GrandTaxi"]),
        ("bus_pct", "bus_pct_sd", DISPLAY_LABELS["Bus"], MODE_COLORS["Bus"]),
        ("shared_bike_pct", "shared_bike_pct_sd", DISPLAY_LABELS["CyclingRentalBike"], MODE_COLORS["CyclingRentalBike"]),
        ("tram_pct", "tram_pct_sd", DISPLAY_LABELS["Tram"], MODE_COLORS["Tram"]),
        ("train_pct", "train_pct_sd", DISPLAY_LABELS["Train"], MODE_COLORS["Train"]),
    ]

    fig, ax = plt.subplots(figsize=(max(11.0, 2.2 * len(scenarios)), 5.4))
    n_series = len(series_spec)
    for idx, (col, sd_col, label, color) in enumerate(series_spec):
        if col not in table.columns:
            continue
        offset = (idx - (n_series - 1) / 2.0) * width
        vals = table[col].fillna(0.0).tolist()
        yerr = None
        if sd_col in table.columns and table[sd_col].notna().any():
            yerr = [0.0 if pd.isna(v) else float(v) for v in table[sd_col].tolist()]
        bars = ax.bar(
            x + offset,
            vals,
            width,
            yerr=yerr,
            capsize=2.0,
            label=label,
            color=color,
            edgecolor="#222222",
            linewidth=0.45,
        )
        for bar, v in zip(bars, vals):
            if v >= 3.0:
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height() + 0.8,
                    f"{v:.1f}",
                    ha="center",
                    va="bottom",
                    fontsize=6.5,
                )

    ax.set_title("CasablancaBox v5 — 8-Mode Split (incl. Red Petit Taxi & White Grand Taxi)", fontsize=12, fontweight="bold")
    ax.set_ylabel("Share of Trips (%)")
    ax.set_xticks(x)
    ax.set_xticklabels(pretty_scenarios, fontsize=9)
    cols_present = [c for c, _, _, _ in series_spec if c in table.columns]
    max_val = max(table[cols_present].max().max(), 10.0)
    ax.set_ylim(0, max_val * 1.22)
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
    width = 0.2

    fig, axes = plt.subplots(1, 2, figsize=(max(11.5, 2.3 * len(scenarios)), 4.9))

    b_disp = table["bus_vehicles_dispatched"].tolist()
    g_disp = table["grand_taxi_vehicles_dispatched"].tolist() if "grand_taxi_vehicles_dispatched" in table.columns else [0] * len(scenarios)
    t_disp = table["tram_vehicles_dispatched"].tolist()
    r_disp = table["train_vehicles_dispatched"].tolist() if "train_vehicles_dispatched" in table.columns else [0] * len(scenarios)

    r1 = axes[0].bar(x - 1.5 * width, b_disp, width, label="Bus / BW1–BW2", color=MODE_COLORS["Bus"], edgecolor="#222222", linewidth=0.5)
    r2 = axes[0].bar(x - 0.5 * width, g_disp, width, label="Grand Taxi (GT1–GT5)", color=MODE_COLORS["GrandTaxi"], edgecolor="#222222", linewidth=0.5)
    r3 = axes[0].bar(x + 0.5 * width, t_disp, width, label="Tram (T1–T4)", color=MODE_COLORS["Tram"], edgecolor="#222222", linewidth=0.5)
    r4 = axes[0].bar(x + 1.5 * width, r_disp, width, label="ONCF TNR", color=MODE_COLORS["Train"], edgecolor="#222222", linewidth=0.5)
    axes[0].set_title("Vehicles Dispatched (07:00–10:00)", fontsize=11, fontweight="bold")
    axes[0].set_ylabel("Unique Vehicles")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(scenarios, fontsize=8.5)
    axes[0].set_ylim(0, max(b_disp + g_disp + t_disp + r_disp + [1]) * 1.22)
    axes[0].grid(axis="y", linestyle="--", alpha=0.4)
    axes[0].set_axisbelow(True)
    axes[0].legend(fontsize=8)
    for bar in list(r1) + list(r2) + list(r3) + list(r4):
        h = bar.get_height()
        if h > 0:
            axes[0].text(bar.get_x() + bar.get_width() / 2, h + 4.0, f"{int(round(h))}", ha="center", va="bottom", fontsize=7.0)

    b_pax = table["bus_peak_passengers"].tolist()
    g_pax = table["grand_taxi_peak_passengers"].tolist() if "grand_taxi_peak_passengers" in table.columns else [0] * len(scenarios)
    t_pax = table["tram_peak_passengers"].tolist()
    r_pax = table["train_peak_passengers"].tolist() if "train_peak_passengers" in table.columns else [0] * len(scenarios)

    p1 = axes[1].bar(x - 1.5 * width, b_pax, width, label="Bus / BW1–BW2", color=MODE_COLORS["Bus"], edgecolor="#222222", linewidth=0.5)
    p2 = axes[1].bar(x - 0.5 * width, g_pax, width, label="Grand Taxi (GT1–GT5)", color=MODE_COLORS["GrandTaxi"], edgecolor="#222222", linewidth=0.5)
    p3 = axes[1].bar(x + 0.5 * width, t_pax, width, label="Tram (T1–T4)", color=MODE_COLORS["Tram"], edgecolor="#222222", linewidth=0.5)
    p4 = axes[1].bar(x + 1.5 * width, r_pax, width, label="ONCF TNR", color=MODE_COLORS["Train"], edgecolor="#222222", linewidth=0.5)
    axes[1].set_title("Peak On-Board Passengers", fontsize=11, fontweight="bold")
    axes[1].set_ylabel("Max Passengers / Vehicle")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(scenarios, fontsize=8.5)
    axes[1].set_ylim(0, max(b_pax + g_pax + t_pax + r_pax + [1]) * 1.25)
    axes[1].grid(axis="y", linestyle="--", alpha=0.4)
    axes[1].set_axisbelow(True)
    axes[1].legend(fontsize=8)
    for bar in list(p1) + list(p2) + list(p3) + list(p4):
        h = bar.get_height()
        if h > 0:
            axes[1].text(bar.get_x() + bar.get_width() / 2, h + 0.2, f"{int(round(h))}", ha="center", va="bottom", fontsize=7.0)

    fig.suptitle("CasablancaBox v5 — Transit & Grand Taxi Supply / Peak Passenger Load", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)


def plot_emissions_comparison(emissions_df: pd.DataFrame, out_png: Path) -> None:
    if emissions_df.empty:
        return

    scenarios = [s.replace("_", "\n") for s in emissions_df["scenario"].tolist()]
    x = np.arange(len(scenarios))

    fig, axes = plt.subplots(1, 2, figsize=(max(10.0, 2.0 * len(scenarios)), 4.6))

    # Left: Stacked CO2e by source (Car vs Red/White Taxis vs Diesel Bus vs Electrified Rail)
    car = emissions_df["car_co2_kg"].tolist()
    taxi = emissions_df["taxi_co2_kg"].tolist() if "taxi_co2_kg" in emissions_df.columns else [0.0] * len(scenarios)
    bus = emissions_df["bus_co2_kg"].tolist()
    rail = emissions_df["rail_co2_kg"].tolist()
    axes[0].bar(x, car, 0.55, label="Private Car (171 g/pkm)", color=MODE_COLORS["CarDriving"], edgecolor="#222222", linewidth=0.5)
    axes[0].bar(x, taxi, 0.55, bottom=car, label="Red & White Taxis (48–135 g/pkm)", color=MODE_COLORS["PetitTaxi"], edgecolor="#222222", linewidth=0.5)
    bottom_bus = [c + t for c, t in zip(car, taxi)]
    axes[0].bar(x, bus, 0.55, bottom=bottom_bus, label="Diesel Bus/BW (82 g/pkm)", color=MODE_COLORS["Bus"], edgecolor="#222222", linewidth=0.5)
    bottom_rail = [cb + b for cb, b in zip(bottom_bus, bus)]
    axes[0].bar(x, rail, 0.55, bottom=bottom_rail, label="Electrified Tram/TNR (28–41 g/pkm)", color=MODE_COLORS["Train"], edgecolor="#222222", linewidth=0.5)
    axes[0].set_title("Total Operational CO₂e (07:00–10:00)", fontsize=11, fontweight="bold")
    axes[0].set_ylabel("CO₂e (kg)")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(scenarios, fontsize=8.5)
    axes[0].grid(axis="y", linestyle="--", alpha=0.4)
    axes[0].set_axisbelow(True)
    axes[0].legend(fontsize=8)

    # Right: Carbon intensity (g CO2e / passenger-km)
    gpkm = emissions_df["co2_g_per_pkm"].tolist()
    bars = axes[1].bar(x, gpkm, 0.52, color="#2A9D8F", edgecolor="#222222", linewidth=0.5)
    axes[1].set_title("Carbon Intensity per Passenger-km", fontsize=11, fontweight="bold")
    axes[1].set_ylabel("g CO₂e / pkm")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(scenarios, fontsize=8.5)
    axes[1].set_ylim(0, max(gpkm + [10.0]) * 1.22)
    axes[1].grid(axis="y", linestyle="--", alpha=0.4)
    axes[1].set_axisbelow(True)
    for bar, val in zip(bars, gpkm):
        axes[1].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.2, f"{val:.1f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    fig.suptitle("CasablancaBox v5 — CO₂e Emissions & Intensity by Scenario", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)
