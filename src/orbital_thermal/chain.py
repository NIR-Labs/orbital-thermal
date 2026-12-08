"""Chip -> coolant temperature drop for one GPU at gpu_tdp, stage by stage.

Three series stages, each carrying the full GPU power P:

    1. die -> lid (TIM1):          dT1 = P * R''_tim1 / A_die
    2. lid -> cold plate (TIM2):   dT2 = P * R''_tim2 / A_lid
    3. cold plate -> coolant:      dT3 = P * R_cold_plate

TIM1, TIM2 and the cold plate are {min, max} ranges in inputs.toml.
"""

from orbital_thermal.radiator import C_TO_K, load_inputs

REQUIRED = ["gpu_tdp", "max_chip_temperature", "die_area", "lid_contact_area",
            "tim1_resistance", "tim2_resistance", "cold_plate_resistance"]


def stage_drops(power, die_area_mm2, tim1_mm2k_per_w, lid_area_cm2, tim2_k_cm2_per_w, cold_plate_k_per_w):
    """Temperature drop in K across each stage, in chain order. Resistances may be arrays."""
    return {
        "die -> lid (TIM1)": power * tim1_mm2k_per_w / die_area_mm2,
        "lid -> cold plate (TIM2)": power * tim2_k_cm2_per_w / lid_area_cm2,
        "cold plate -> coolant": power * cold_plate_k_per_w,
    }


def main():
    inp = load_inputs(REQUIRED)
    tim1, tim2, plate = inp["tim1_resistance"], inp["tim2_resistance"], inp["cold_plate_resistance"]
    print(f"GPU TDP {inp['gpu_tdp']:g} W, chip max {inp['max_chip_temperature']:g} °C")
    for case, end in [("best case (all at min)", "min"), ("worst case (all at max)", "max")]:
        drops = stage_drops(inp["gpu_tdp"], inp["die_area"], tim1[end], inp["lid_contact_area"], tim2[end], plate[end])
        total = sum(drops.values())
        print(f"\n{case}: TIM1 {tim1[end]:g} mm2-K/W, TIM2 {tim2[end]:g} K-cm2/W, cold plate {plate[end]:g} K/W")
        t = inp["max_chip_temperature"]
        print(f"{'die':<28} {t:6.1f} °C")
        for name, dt in drops.items():
            t -= dt
            print(f"{name:<28} {t:6.1f} °C   (-{dt:.1f} K, {dt / total:.0%})")
        print(f"Chip -> coolant drop: {total:.1f} K, max coolant temperature {t:.1f} °C ({t + C_TO_K:.1f} K)")


if __name__ == "__main__":
    main()
