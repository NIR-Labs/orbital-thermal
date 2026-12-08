"""Headline chart: max W per GPU that holds the chip limit with the claimed panel.

Sweeps power per GPU, with radiator load = gpu_count * W + non_gpu_overhead, through the full
chip -> space stack (system.py) for every case. Solves the max W per GPU at max_chip_temperature
and at reference_chip_temperature. Writes outputs/w_per_gpu_sweep.png and prints a table.
"""

import textwrap

import matplotlib.pyplot as plt
import numpy as np

from orbital_thermal import system
from orbital_thermal.plot_style import AXIS, INK, INK_2, SERIES, save, style
from orbital_thermal.radiator import load_inputs

OUT = "outputs/w_per_gpu_sweep.png"
REQUIRED = system.REQUIRED + ["reference_chip_temperature"]


def chip_at(inp, w_gpu, v):
    """Chip °C with the claimed panel at w_gpu watts per GPU (scalar or array)."""
    return system.chip_temperature(inp, system.total_load(inp, w_gpu), v)


def max_w_per_gpu(inp, v, t_limit, hi=1e5, iterations=100):
    """Largest W per GPU that keeps the chip at or below t_limit °C; 0 if none does.

    Chip temperature rises with W, so the answer is found by bisection.
    """
    if chip_at(inp, 0.0, v) > t_limit:
        return 0.0
    lo = 0.0
    for _ in range(iterations):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if chip_at(inp, mid, v) <= t_limit else (lo, mid)
    return lo


def plot(inp, cases, res):
    color, dry_color = SERIES[0], SERIES[1]
    loads = inp["thermal_design_power"]
    w_loads = [system.gpu_power(inp, l) for l in loads]
    lowest = min(x for r in res.values() for x in r.values())
    w = np.linspace(0.85 * lowest, 1.05 * max(w_loads + [inp["gpu_tdp"]]), 400)
    temps = {c: chip_at(inp, w, v) for c, v in cases.items()}
    t_max, t_ref, area = inp["max_chip_temperature"], inp["reference_chip_temperature"], inp["radiator_area"]

    fig, ax = plt.subplots(figsize=(11, 6.5), constrained_layout=True)
    ax.fill_between(w, temps["best"], temps["worst"], color=color, alpha=0.18, linewidth=0)
    ax.plot(w, temps["best"], color=color, linewidth=1, label="best / worst (band edges)")
    ax.plot(w, temps["worst"], color=color, linewidth=1)
    ax.plot(w, temps["nominal"], color=color, linewidth=2.2, label="nominal")
    ax.plot(w, temps["near-worst"], color=color, linewidth=1.5, linestyle="--",
            label=f"near-worst ({inp['near_worst_fraction']:g} of the way to worst)")
    ax.plot(w, temps[system.DRY_JOINT], color=dry_color, linewidth=2.2,
            label=f"{system.DRY_JOINT} ({inp['dry_bolted_joint_conductance']:g} W/m²K loop → panel; rest nominal)")

    for t, ls in ((t_max, "--"), (t_ref, ":")):
        ax.axhline(t, color=INK_2, linewidth=1, linestyle=ls)
        ax.annotate(f"chip {t:g} °C", (w[-1], t), xytext=(-4, 3), textcoords="offset points",
                    ha="right", color=INK_2, fontsize=9)
        for c in res:
            x = res[c][t]
            if not w[0] <= x <= w[-1]:
                continue
            dry = c == system.DRY_JOINT
            ax.plot(x, t, "o", markersize=6, color=dry_color if dry else color,
                    markeredgecolor="white", markeredgewidth=1.5, zorder=3)
            below = (t == t_ref) != dry  # dry joint labels on the other side, clear of near-worst
            ax.annotate(f"{x:,.0f}", (x, t), xytext=(5, -11 if below else 4),
                        textcoords="offset points", color=INK, fontsize=8.5)

    for wl in w_loads:
        ax.axvline(wl, color=AXIS, linewidth=1)
    ax.axvline(inp["gpu_tdp"], color=INK_2, linewidth=1, linestyle="-.")
    ax.annotate(f"Rubin {inp['gpu_tdp']:,.0f} W", (inp["gpu_tdp"], 0), xycoords=("data", "axes fraction"),
                xytext=(-4, 6), textcoords="offset points", ha="right", color=INK_2, fontsize=9)
    top = ax.secondary_xaxis("top", functions=(lambda x: system.total_load(inp, x) / 1e3,
                                               lambda q: system.gpu_power(inp, q * 1e3)))
    top.set_xticks([l / 1e3 for l in loads])
    top.set_xlabel("Starmind load cases (kW, radiator total)", color=INK_2)
    top.tick_params(colors=INK_2)
    top.spines["top"].set_color(AXIS)

    style(ax)
    ax.set_xlim(w[0], w[-1])
    ax.set_ylim(t_ref - 35, t_max + 60)
    ax.set_xlabel("Power per GPU (W)", color=INK_2)
    ax.set_ylabel(f"Chip temperature with {area:g} m² panel (°C)", color=INK_2)
    ax.legend(loc="upper left", frameon=False, labelcolor=INK, fontsize=9)

    nom = res["nominal"]
    fig.suptitle(
        f"Max power per GPU that holds the chip limit with the {area:g} m² panel: "
        f"nominal {nom[t_max]:,.0f} W at {t_max:g} °C, {nom[t_ref]:,.0f} W at {t_ref:g} °C; "
        f"dry bolted joint {res[system.DRY_JOINT][t_max]:,.0f} W at {t_max:g} °C\n"
        + textwrap.fill(f"load = {inp['gpu_count']:g} GPUs × W + {inp['non_gpu_overhead'] / 1e3:g} kW overhead, "
                        f"F = {inp['earth_view_factor']:g}; band: every swept input (TIM1, TIM2, cold plate, "
                        f"loop ΔT, joint, fin η) from best to worst end; dots: max W per GPU", 150),
        x=0.01, ha="left", color=INK, fontsize=10,
    )
    save(fig, OUT)


def main():
    inp = load_inputs(REQUIRED)
    limits = (inp["max_chip_temperature"], inp["reference_chip_temperature"])
    cases = system.all_cases(inp)
    res = {c: {t: max_w_per_gpu(inp, v, t) for t in limits} for c, v in cases.items()}

    print(f"Max W per GPU with the {inp['radiator_area']:g} m2 panel "
          f"(load = {inp['gpu_count']:g} x W + {inp['non_gpu_overhead'] / 1e3:g} kW)")
    print(f"{'case':<18}" + "".join(f"{f'at {t:g} °C':>24}" for t in limits))
    for c in res:
        print(f"{c:<18}" + "".join(
            f"{res[c][t]:>10,.0f} W ({system.total_load(inp, res[c][t]) / 1e3:>6.1f} kW)" for t in limits))

    print(f"\nEnd of life (panel coating aged; ε × {inp['radiator_emissivity_eol_factor']:g}, "
          f"α {inp['solar_absorptivity']:g} + Δα)")
    print(f"{'case':<18}{'coating':<22}" + "".join(f"{f'at {t:g} °C':>12}" for t in limits))
    eol = {c: cases[c] for c in ("best", "nominal", system.DRY_JOINT)}
    for c, v in eol.items():
        rows = [("launch day", res[c])] + [
            (f"{coat} (Δα {inp['solar_absorptivity_eol_delta'][end]:g})",
             {t: max_w_per_gpu(inp, system.end_of_life(inp, v, coat), t) for t in limits})
            for coat, end in system.EOL_COATINGS.items()]
        for label, r in rows:
            print(f"{c:<18}{label:<22}" + "".join(f"{r[t]:>10,.0f} W" for t in limits))
    plot(inp, cases, res)


if __name__ == "__main__":
    main()
