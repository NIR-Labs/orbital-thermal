"""Chip -> space temperature stack for each case and load case.

Space side up, for radiator load Q and one GPU. Q sets the GPU power:
Q = gpu_count * P_gpu + non_gpu_overhead.

    panel root   Q + q_in*A*N = eta * eps * sigma * A * N * T_root^4   (eta = panel fin efficiency)
    coolant mean T_root + Q / (h_joint * f_contact * A)                 (loop -> panel joint)
    coolant in   coolant mean - dT_loop / 2                            (radiator outlet = cold plate inlet)
    chip         coolant in + TIM1 + TIM2 + cold plate drops           (chain.py)

Loop: radiator outlet (coldest) -> GPU cold plates in parallel -> warmed by dT_loop -> radiator.
The panel sees the loop mean; every cold plate sees the supply temperature, and its
resistance is referenced to that inlet (so the warming inside the plate is in R_cold_plate).

Every swept input is a {min, max} range (optionally with a nominal). Cases: all-best,
all-nominal (midpoint where no nominal is given), near-worst (near_worst_fraction of the way
from best to worst), all-worst, and a dry bolted loop -> panel joint with the rest at nominal.

End of life (end_of_life) ages the panel coating on top of any case: alpha + delta (clean or
contaminated end of the measured range) and eps x factor. Case values override inputs.toml.
"""

import numpy as np

from orbital_thermal import chain, radiator
from orbital_thermal.radiator import C_TO_K, SIGMA, load_inputs, q_in, radiator_temperature

# Swept input -> which end of its range is the good one.
SWEPT = {
    "tim1_resistance": "min",
    "tim2_resistance": "min",
    "cold_plate_resistance": "min",
    "coolant_loop_temperature_rise": "max",  # bigger rise = colder cold plate inlet vs panel mean
    "loop_panel_joint_conductance": "max",
    "joint_contact_fraction": "max",
    "panel_fin_efficiency": "max",
}
CASES = ("best", "nominal", "near-worst", "worst")
DRY_JOINT = "dry bolted joint"
EOL_COATINGS = {"clean": "min", "contaminated": "max"}  # coating -> end of the delta-alpha range
REQUIRED = sorted(set(chain.REQUIRED + radiator.REQUIRED + list(SWEPT)
                      + ["near_worst_fraction", "gpu_count", "non_gpu_overhead", "dry_bolted_joint_conductance",
                         "solar_absorptivity_eol_delta", "radiator_emissivity_eol_factor"]))


def total_load(inp, w_gpu):
    """Radiator load in W for w_gpu watts per GPU."""
    return inp["gpu_count"] * w_gpu + inp["non_gpu_overhead"]


def gpu_power(inp, load):
    """Per-GPU power in W for radiator load in W (inverse of total_load)."""
    return (load - inp["non_gpu_overhead"]) / inp["gpu_count"]


def case_values(inp, case):
    """{swept input: value} for one of CASES."""
    out = {}
    for name, good in SWEPT.items():
        rng = inp[name]
        best, worst = rng[good], rng["max" if good == "min" else "min"]
        out[name] = {
            "best": best,
            "nominal": rng.get("nominal", (rng["min"] + rng["max"]) / 2),
            "near-worst": best + inp["near_worst_fraction"] * (worst - best),
            "worst": worst,
        }[case]
    return out


def all_cases(inp):
    """{case: swept values} for CASES plus the dry bolted joint (rest nominal)."""
    cases = {c: case_values(inp, c) for c in CASES}
    cases[DRY_JOINT] = cases["nominal"] | {"loop_panel_joint_conductance": inp["dry_bolted_joint_conductance"]}
    return cases


def end_of_life(inp, v, coating):
    """Case values v with an end-of-life panel coating ("clean" or "contaminated")."""
    delta = inp["solar_absorptivity_eol_delta"][EOL_COATINGS[coating]]
    return v | {"solar_absorptivity": inp["solar_absorptivity"] + delta,
                "radiator_emissivity": inp["radiator_emissivity"] * inp["radiator_emissivity_eol_factor"]}


def chain_drop(inp, load, v):
    """Chip -> coolant drop in K for one GPU at its share of the radiator load."""
    return sum(chain.stage_drops(gpu_power(inp, load), inp["die_area"], v["tim1_resistance"],
                                 inp["lid_contact_area"], v["tim2_resistance"], v["cold_plate_resistance"]).values())


def joint_drop(load, v, panel_area):
    """Coolant mean -> panel root across the loop -> panel joint, K."""
    return load / (v["loop_panel_joint_conductance"] * v["joint_contact_fraction"] * panel_area)


def temperature_stack(inp, load, v):
    """{label: °C} from panel root up to chip, with the claimed panel area."""
    p = inp | v
    eff_emissivity = v["panel_fin_efficiency"] * p["radiator_emissivity"]
    t_root = radiator_temperature(load, inp["radiator_area"], inp["radiator_sides"], eff_emissivity, q_in(p)) - C_TO_K
    t_mean = t_root + joint_drop(load, v, inp["radiator_area"])
    t_in = t_mean - v["coolant_loop_temperature_rise"] / 2
    return {
        "panel root": t_root,
        "coolant mean (joint)": t_mean,
        "coolant in (cold plate inlet)": t_in,
        "chip (TIM1+TIM2+cold plate)": t_in + chain_drop(inp, load, v),
    }


def chip_temperature(inp, load, v):
    """Chip °C with the claimed panel area."""
    return temperature_stack(inp, load, v)["chip (TIM1+TIM2+cold plate)"]


def panel_area_needed(load, t_root_k, sides, emissivity, q_in_w_m2):
    """Panel area in m2 to reject load with the panel root at t_root_k; inf where it cannot."""
    net = emissivity * SIGMA * np.maximum(np.asarray(t_root_k, dtype=float), 0) ** 4 - q_in_w_m2
    return np.where(net > 0, load / np.where(net > 0, net, 1) / sides, np.inf)


def area_for_chip_limit(inp, load, v, lo=1.0, hi=1e7, iterations=100):
    """Panel area in m2 that holds the chip at max_chip_temperature; inf where none can.

    The joint drop shrinks as the panel (and so the joint contact area) grows, so the
    area is found by bisection (log-spaced) between lo and hi.
    """
    t_coolant_mean = (inp["max_chip_temperature"] - chain_drop(inp, load, v)
                      + v["coolant_loop_temperature_rise"] / 2 + C_TO_K)
    p = inp | v
    eff_emissivity = v["panel_fin_efficiency"] * p["radiator_emissivity"]
    flux = q_in(p)

    def excess(area):
        t_root = t_coolant_mean - joint_drop(load, v, area)
        return panel_area_needed(load, t_root, inp["radiator_sides"], eff_emissivity, flux) - area

    lo = np.full(np.shape(t_coolant_mean), lo, dtype=float)
    hi = np.full(np.shape(t_coolant_mean), hi, dtype=float)
    feasible = excess(hi) < 0
    for _ in range(iterations):
        mid = np.sqrt(lo * hi)
        too_small = excess(mid) > 0
        lo, hi = np.where(too_small, mid, lo), np.where(too_small, hi, mid)
    return np.where(feasible, hi, np.inf)


def main():
    inp = load_inputs(REQUIRED)
    loads = inp["thermal_design_power"]
    print(f"Chip -> space stack, {inp['radiator_area']:g} m2 panel, "
          f"load = {inp['gpu_count']:g} GPUs x W + {inp['non_gpu_overhead'] / 1e3:g} kW overhead, "
          f"F = {inp['earth_view_factor']:g}, chip max {inp['max_chip_temperature']:g} °C")
    for case, v in all_cases(inp).items():
        print(f"\n{case}: " + ", ".join(f"{k} {x:g}" for k, x in v.items()))
        print(f"{'':<30}" + "".join(f"{l / 1e3:>10g} kW" for l in loads))
        print(f"{'per GPU':<30}" + "".join(f"{gpu_power(inp, l):>11.0f} W" for l in loads))
        stacks = [temperature_stack(inp, l, v) for l in loads]
        for label in stacks[0]:
            print(f"{label:<30}" + "".join(f"{s[label]:>11.1f}°C" for s in stacks))
        areas = [float(area_for_chip_limit(inp, l, v)) for l in loads]
        print(f"{'panel area for chip max':<30}"
              + "".join(f"{a:>11.0f}m²" if np.isfinite(a) else f"{'infeasible':>13}" for a in areas))


if __name__ == "__main__":
    main()
