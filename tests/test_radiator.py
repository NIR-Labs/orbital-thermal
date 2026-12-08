from orbital_thermal.radiator import SIGMA, absorbed_flux, breakeven_F, heat_rejection, radiator_temperature


def test_absorbed_flux():
    # 0.85*240*0.25 + 0.15*1361*0.30*0.25 = 51 + 15.31125
    assert abs(absorbed_flux(0.85, 0.15, 0.25, 240, 1361, 0.30) - 66.31125) < 1e-9


def test_temperature_and_rejection_round_trip():
    # Temperature found for a load must radiate that same load back.
    t = radiator_temperature(100e3, area=160, sides=2, emissivity=0.85)
    assert abs(0.85 * SIGMA * 320 * t**4 - 100e3) < 1e-6
    q_in = absorbed_flux(0.85, 0.15, 0.25, 240, 1361, 0.30)
    t_hot = radiator_temperature(200e3, 160, 2, 0.85, q_in)
    assert abs(heat_rejection(t_hot, 160, 2, 0.85, q_in) - 200e3) < 1e-6


def test_breakeven_F_puts_radiator_at_limit():
    t_limit = 87 + 273.15
    f = breakeven_F(210e3, t_limit, 160, 2, 0.85, 0.15, 240, 1361, 0.30)
    assert 0 < f < 1
    q_in = absorbed_flux(0.85, 0.15, f, 240, 1361, 0.30)
    assert abs(radiator_temperature(210e3, 160, 2, 0.85, q_in) - t_limit) < 1e-9
