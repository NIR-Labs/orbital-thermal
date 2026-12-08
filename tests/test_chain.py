from orbital_thermal.chain import stage_drops


def test_stage_drops_by_hand():
    tim1, tim2, plate = stage_drops(2300, die_area_mm2=1456, tim1_mm2k_per_w=10, lid_area_cm2=50,
                                    tim2_k_cm2_per_w=1.0, cold_plate_k_per_w=0.01).values()
    assert abs(tim1 - 2300 * 10 / 1456) < 1e-9  # 15.8 K
    assert abs(tim2 - 2300 * 1.0 / 50) < 1e-9   # 46 K
    assert abs(plate - 23) < 1e-9
