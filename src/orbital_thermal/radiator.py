"""Radiator alone: temperature needed per load case, against the chip max as a bound.

Radiator to deep space (no sink temperature), absorbing Earth IR and albedo:

    q_in = eps * earth_ir * F + alpha * solar * albedo * F        [W/m2]
    Q + q_in * A * N = eps * sigma * A * N * T^4

The limit is max_chip_temperature itself: an optimistic bound with zero chip -> panel drop.
The full chain is in system.py.
"""

import sys
import tomllib

SIGMA = 5.670374419e-8  # Stefan-Boltzmann constant, W/(m2 K4)
C_TO_K = 273.15
REQUIRED = [
    "radiator_area", "radiator_sides", "radiator_emissivity", "thermal_design_power",
    "max_chip_temperature", "solar_absorptivity", "earth_view_factor",
    "earth_ir_flux", "solar_constant", "earth_albedo",
]


def load_inputs(required=(), path="inputs.toml"):
    """{name: value} from inputs.toml; exits naming any required input that is missing."""
    with open(path, "rb") as f:
        inp = {name: entry["value"] for name, entry in tomllib.load(f).items()}
    missing = [k for k in required if k not in inp]
    if missing:
        sys.exit(f"inputs.toml is missing: {', '.join(missing)}")
    return inp


def absorbed_flux(emissivity, absorptivity, view_factor, earth_ir, solar, albedo):
    """Heat absorbed per m2 of radiating surface from Earth IR and albedo, W/m2."""
    return emissivity * earth_ir * view_factor + absorptivity * solar * albedo * view_factor


def q_in(inp):
    """absorbed_flux with every input from inputs.toml."""
    return absorbed_flux(inp["radiator_emissivity"], inp["solar_absorptivity"], inp["earth_view_factor"],
                         inp["earth_ir_flux"], inp["solar_constant"], inp["earth_albedo"])


def radiator_temperature(heat_load, area, sides, emissivity, q_in=0.0):
    """Radiator temperature in K needed to reject heat_load watts while absorbing q_in W/m2."""
    return ((heat_load / (area * sides) + q_in) / (emissivity * SIGMA)) ** 0.25


def heat_rejection(t_rad, area, sides, emissivity, q_in=0.0):
    """Net heat in W the radiator rejects at t_rad kelvin while absorbing q_in W/m2."""
    return (emissivity * SIGMA * t_rad**4 - q_in) * area * sides


def breakeven_F(heat_load, t_limit, area, sides, emissivity, absorptivity, earth_ir, solar, albedo):
    """Earth view factor at which the radiator reaches t_limit while rejecting heat_load.

    q_in is linear in F, so the balance solves directly. Above 1 means the load fits at
    any F; below 0 means it does not fit even with no view of Earth.
    """
    flux_per_F = absorbed_flux(emissivity, absorptivity, 1.0, earth_ir, solar, albedo)
    spare = emissivity * SIGMA * t_limit**4 - heat_load / (area * sides)
    return spare / flux_per_F


def main():
    inp = load_inputs(REQUIRED)
    geom = (inp["radiator_area"], inp["radiator_sides"], inp["radiator_emissivity"])
    flux = q_in(inp)
    radiating_area = inp["radiator_area"] * inp["radiator_sides"]
    t_limit = inp["max_chip_temperature"] + C_TO_K

    print(f"Absorbed q_in: {flux:.1f} W/m2 x {radiating_area:g} m2 = {flux * radiating_area / 1e3:.1f} kW "
          f"(F = {inp['earth_view_factor']})")
    print(f"Radiator bound (= chip max, no chain drop; see system.py): {t_limit:.1f} K "
          f"({t_limit - C_TO_K:.1f} °C), net rejection at that limit "
          f"{heat_rejection(t_limit, *geom, flux) / 1e3:.1f} kW\n")
    print(f"{'Load':>8}  {'T_rad':>17}  {'Margin':>7}  Result  Breakeven F")
    for q in inp["thermal_design_power"]:
        t = radiator_temperature(q, *geom, flux)
        ok = "OK" if t <= t_limit else "FAIL"
        f = breakeven_F(q, t_limit, *geom, inp["solar_absorptivity"],
                        inp["earth_ir_flux"], inp["solar_constant"], inp["earth_albedo"])
        f_txt = f"{f:.3f}" + (" (fits at any F)" if f > 1 else " (fails at any F)" if f < 0 else "")
        print(f"{q / 1e3:>6g}kW  {t:>7.1f}K {t - C_TO_K:>6.1f}°C  {t_limit - t:>6.1f}K  {ok:<6}  {f_txt}")


if __name__ == "__main__":
    main()
