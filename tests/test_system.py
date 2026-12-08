import numpy as np

from orbital_thermal import system, w_sweep
from orbital_thermal.radiator import SIGMA, load_inputs

INP = load_inputs()


def test_gpu_power_inverts_total_load():
    assert abs(system.total_load(INP, system.gpu_power(INP, 175e3)) - 175e3) < 1e-9


def test_cases_ordered_best_to_worst():
    t = {c: system.chip_temperature(INP, 210e3, system.case_values(INP, c)) for c in system.CASES}
    assert t["best"] < t["nominal"] < t["near-worst"] < t["worst"]
    assert system.case_values(INP, "best")["panel_fin_efficiency"] == INP["panel_fin_efficiency"]["max"]


def test_dry_joint_only_changes_joint():
    cases = system.all_cases(INP)
    dry = cases[system.DRY_JOINT]
    assert dry["loop_panel_joint_conductance"] == INP["dry_bolted_joint_conductance"]
    assert dry | {"loop_panel_joint_conductance": 0} == cases["nominal"] | {"loop_panel_joint_conductance": 0}


def test_panel_area_round_trip():
    a = system.panel_area_needed(200e3, 340.0, 2, 0.85, 66.0)
    assert abs((0.85 * SIGMA * 340.0**4 - 66.0) * a * 2 - 200e3) < 1e-6
    assert np.isinf(system.panel_area_needed(1.0, 100.0, 2, 0.85, 1e6))


def test_area_for_chip_limit_puts_chip_at_max():
    v = system.case_values(INP, "best")
    area = float(system.area_for_chip_limit(INP, 175e3, v))
    assert abs(system.chip_temperature(INP | {"radiator_area": area}, 175e3, v) - INP["max_chip_temperature"]) < 1e-6


def test_max_w_per_gpu_puts_chip_at_limit():
    v = system.case_values(INP, "nominal")
    for t in (INP["max_chip_temperature"], INP["reference_chip_temperature"]):
        w = w_sweep.max_w_per_gpu(INP, v, t)
        assert 0 < w < INP["gpu_tdp"]
        assert abs(w_sweep.chip_at(INP, w, v) - t) < 1e-6


def test_end_of_life_only_ages_coating_and_costs_power():
    nominal = system.case_values(INP, "nominal")
    t = INP["max_chip_temperature"]
    w = {"launch": w_sweep.max_w_per_gpu(INP, nominal, t)}
    for coating in system.EOL_COATINGS:
        aged = system.end_of_life(INP, nominal, coating)
        assert aged.keys() - nominal.keys() == {"solar_absorptivity", "radiator_emissivity"}
        assert aged["radiator_emissivity"] < INP["radiator_emissivity"]
        w[coating] = w_sweep.max_w_per_gpu(INP, aged, t)
    assert w["launch"] > w["clean"] > w["contaminated"] > 0
