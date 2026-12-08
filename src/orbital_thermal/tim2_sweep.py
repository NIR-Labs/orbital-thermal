"""Sweep TIM2 resistance over its range; every other swept input is a band.

Per load case (thermal_design_power), with the full chip -> space stack (system.py):

  chip temperature   with the claimed radiator area
  panel area needed  to hold the chip at max_chip_temperature

Bands run from all other swept inputs at their best end to all at their worst end, with
nominal and near-worst lines. Writes outputs/tim2_sweep.png and prints tables.
"""

import textwrap

import matplotlib.pyplot as plt
import numpy as np

from orbital_thermal import system
from orbital_thermal.plot_style import INK, INK_2, SERIES, save, style
from orbital_thermal.radiator import load_inputs

OUT = "outputs/tim2_sweep.png"
AREA_TOP = 1e5  # m2, top of the area chart; infeasible points are drawn up to it
NOMINAL_LABELS = {"cold_plate_resistance": "cold plate {:g} K/W", "coolant_loop_temperature_rise": "coolant ΔT {:g} K",
                  "panel_fin_efficiency": "η {:g}"}


def sweep(inp, r_tim2):
    """{case: {load: (chip °C, panel m2)}} over r_tim2."""
    out = {}
    for case in system.CASES:
        v = system.case_values(inp, case) | {"tim2_resistance": r_tim2}
        out[case] = {load: (system.chip_temperature(inp, load, v), system.area_for_chip_limit(inp, load, v))
                     for load in inp["thermal_design_power"]}
    return out


def plot(inp, r, res):
    loads = inp["thermal_design_power"]
    fig, axes = plt.subplots(2, len(loads), figsize=(14, 8), sharex=True, sharey="row", constrained_layout=True)
    t_max, a_claim = inp["max_chip_temperature"], inp["radiator_area"]

    for col, (load, color) in enumerate(zip(loads, SERIES)):
        for row in (0, 1):
            ax = axes[row, col]
            best, nominal, near_worst, worst = (np.minimum(res[c][load][row], AREA_TOP) for c in system.CASES)
            ax.fill_between(r, best, worst, color=color, alpha=0.18, linewidth=0)
            ax.plot(r, best, color=color, linewidth=1)
            ax.plot(r, worst, color=color, linewidth=1)
            ax.plot(r, nominal, color=color, linewidth=2)
            ax.plot(r, near_worst, color=color, linewidth=1.5, linestyle="--")
            style(ax)
        axes[0, col].set_title(f"{load / 1e3:g} kW  ({system.gpu_power(inp, load):,.0f} W per GPU)",
                               loc="left", color=INK, fontsize=11)
        axes[0, col].axhline(t_max, color=INK_2, linewidth=1, linestyle="--")
        axes[0, col].annotate(f"max chip {t_max:g} °C", (r[-1], t_max), xytext=(0, 4),
                              textcoords="offset points", ha="right", color=INK_2, fontsize=9)
        axes[1, col].axhline(a_claim, color=INK_2, linewidth=1, linestyle="--")
        axes[1, col].annotate(f"claimed panel {a_claim:g} m²", (r[-1], a_claim), xytext=(0, -12),
                              textcoords="offset points", ha="right", color=INK_2, fontsize=9)
        axes[1, col].set_xlabel("TIM2 resistance (K·cm²/W)", color=INK_2)

    axes[1, 0].set_yscale("log")
    axes[1, 0].set_ylim(50, AREA_TOP)
    axes[0, 0].set_ylabel(f"Chip temperature with {a_claim:g} m² panel (°C)", color=INK_2)
    axes[1, 0].set_ylabel(f"Panel area to hold chip at {t_max:g} °C (m², log)", color=INK_2)

    others = ", ".join(f"{k.replace('_resistance', '').replace('_', ' ')} {inp[k]['min']:g}–{inp[k]['max']:g}"
                       for k in system.SWEPT if k != "tim2_resistance")
    nominals = ", ".join(fmt.format(inp[k]["nominal"]) for k, fmt in NOMINAL_LABELS.items() if "nominal" in inp[k])
    fig.suptitle(
        f"TIM2 sweep, full chip → space stack, load = {inp['gpu_count']:g} GPUs × W per GPU + "
        f"{inp['non_gpu_overhead'] / 1e3:g} kW overhead, F = {inp['earth_view_factor']:g}\n"
        + textwrap.fill(f"band: all best (lower edge) to all worst (upper edge) of {others}", 160) + "\n"
        + textwrap.fill(f"thick line: nominal ({nominals}; midpoints elsewhere); "
                        f"dashed: near-worst ({inp['near_worst_fraction']:g} of the way to worst); "
                        f"area band drawn to the top where the chip limit cannot be met", 160),
        x=0.01, ha="left", color=INK, fontsize=10,
    )
    save(fig, OUT)


def main():
    inp = load_inputs(system.REQUIRED)
    rng = inp["tim2_resistance"]
    loads = inp["thermal_design_power"]

    r_pts = np.array([rng["min"], 0.25, 0.5, 1.0, rng["max"]])
    res = sweep(inp, r_pts)
    for title, idx in [("Chip temperature (°C)", 0), ("Panel area needed (m2)", 1)]:
        print(f"\n{title}, best / nominal / near-worst / worst")
        print(f"{'TIM2 K-cm2/W':>13}" + "".join(f"  {l / 1e3:>21g} kW" for l in loads))
        for i, rv in enumerate(r_pts):
            cells = "".join(f"  {' / '.join(f'{res[c][l][idx][i]:.0f}' for c in system.CASES):>24}" for l in loads)
            print(f"{rv:>13g}{cells}")

    r = np.linspace(rng["min"], rng["max"], 300)
    plot(inp, r, sweep(inp, r))


if __name__ == "__main__":
    main()
