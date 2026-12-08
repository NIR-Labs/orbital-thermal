# orbital-thermal

A thermal budget for an orbital AI data center satellite: SpaceX AI's Starmind, with a claimed 160 m² radiator panel.
NVIDIA says the first-generation Starmind satellite is "based on an optimized NVIDIA Vera Rubin NVL72 system"; its space
version of that rack, Kyber Galaxy, is 72 Rubin GPUs + 36 Vera CPUs. No source says one rack is the
whole payload, so 72 GPUs per satellite is assumed.

The question: **how much power can each GPU draw before the chip runs past its temperature limit,
given that the heat has to get from the die all the way to space through that one panel?**

## Headline result

Max power per GPU with the 160 m² panel, from the current `inputs.toml`
(`python -m orbital_thermal.w_sweep`):

| case | chip ≤ 95 °C | chip ≤ 85 °C |
|---|---|---|
| best | 1,994 W | 1,729 W |
| nominal | 1,132 W | 998 W |
| near-worst | 732 W | 639 W |
| worst | 583 W | 507 W |
| dry bolted joint | 761 W | 659 W |

A Rubin GPU is 2,300 W. No case runs it at full power within 95 °C: the best case reaches 87 %
of it, nominal about half.

**End of life** barely moves this. Aging the panel coating with measured low-Earth-orbit data
(`end_of_life` in `system.py`) costs 0.3 % for a clean coating and 1.6 % for a silicone-contaminated one:

| case, chip ≤ 95 °C | launch day | EOL, clean (Δα 0.003) | EOL, contaminated (Δα 0.07) | ICEF's +40 % area (comparison only) |
|---|---|---|---|---|
| best | 1,994 W | 1,988 W | 1,965 W | 1,321 W |
| nominal | 1,132 W | 1,129 W | 1,114 W | 812 W |
| dry bolted joint | 761 W | 759 W | 746 W | 447 W |

The panel is edge-on to the Sun, so α only touches the sunlight Earth reflects onto it, and the
measured emittance loss is 0.2 % (AZ-93 after 237 days on Mir; the ~4-year ISS samples showed
"no measurable change"). ICEF's "+40 % area after 5 years" is not an input: it comes from an
[IEEE Spectrum piece](https://spectrum.ieee.org/orbital-data-centers-heat) by an ABI Research
analyst, whose back-of-the-envelope model has an emissivity loss that flight data doesn't show and gives
no emissivity values. ICEF itself says the estimate is "based on studies of conventional spacecraft, not from SBDCs".
End of life would cost much more if the faces saw direct sun (for example, while the satellite turns
for a debris-avoidance manoeuvre), which is not modeled yet.

## Quick start

```sh
python -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/python -m orbital_thermal.w_sweep     # headline table + outputs/w_per_gpu_sweep.png
.venv/bin/python -m pytest
```

Run scripts from the repo root: they read `inputs.toml` and write to `outputs/`.
Each script stops with a message naming any input it needs that is missing.

## Scripts

| script | what it does |
|---|---|
| `w_sweep` | **Headline.** Sweeps power per GPU and solves the max W per GPU at 95 °C and 85 °C for every case. Writes `outputs/w_per_gpu_sweep.png`. |
| `system` | Full chip → space temperature stack for every case at each Starmind load case (175 / 210 / 250 kW), plus the panel area needed to hold the chip at 95 °C. |
| `tim2_sweep` | Sweeps TIM2 resistance over its range, per load case: chip temperature with the 160 m² panel, and the panel area needed. Writes `outputs/tim2_sweep.png`. |
| `chain` | Chip → coolant drop for one GPU at 2,300 W, stage by stage, with every chain input at its best end and then its worst end. |
| `radiator` | Radiator alone, checked against the chip max (an optimistic bound with zero chain drop), plus the breakeven Earth view factor. |

Run each one as `.venv/bin/python -m orbital_thermal.<script>`.

## Model

**Load.** The radiator load and the GPU power are tied:
`Q = gpu_count × W_per_GPU + non_gpu_overhead` (72 × W + 61.4 kW for everything that isn't a GPU,
from Lenovo's ground NVL72 rack; its air-cooled components still need the radiator in space). The
175 / 210 / 250 kW load cases are 1,578 / 2,064 / 2,619 W per GPU; 72 Rubins at their full
2,300 W make 227 kW.

**Stack**, from space up to the chip:

```
panel root     Q + q_in·A·N = η·ε·σ·A·N·T_root⁴          radiator balance, fin efficiency η
coolant mean   T_root + Q / (h_joint · f_contact · A)     loop → panel joint
coolant in     coolant mean − ΔT_loop / 2                 radiator outlet = cold plate inlet
chip           coolant in + TIM1 + TIM2 + cold plate      per GPU, at W_per_GPU

q_in = ε · earth_ir · F + α · solar · albedo · F          absorbed Earth IR + albedo, W/m²
```

`A` is the panel area and `N = 2` faces, so 160 m² of panel radiates from 320 m². Cold plates sit
on every compute and NVLink Switch blade, in parallel, and all see the coldest coolant; the panel
sees the loop mean.

**Cases.** Each swept input in `inputs.toml` is a `{min, max}` range, some with a `nominal`:

- **best / worst**: every swept input at its good or bad end
- **nominal**: the given nominal, or the midpoint where there is none
- **near-worst**: every swept input 75 % of the way from best to worst (`near_worst_fraction`)
- **dry bolted joint**: loop → panel joint at 250 W/m²K (NASA guidebook) instead of the heat-pipe saddle contact, the rest nominal
- **end of life** (on top of any case): α + `solar_absorptivity_eol_delta` (clean or contaminated end), ε × `radiator_emissivity_eol_factor`

ICEF's cooling chapter assumes the radiator runs a fixed 8 K below the chip. This model works out
that drop from the chain instead.

**Not modeled yet:** a sink temperature above deep space, direct sunlight on the faces (zero for a
panel kept edge-on to the Sun, which NVIDIA says is how customers generally fly them, but not
while the satellite turns, e.g. for debris avoidance), and eclipse or cold cases.

## Inputs

Every number lives in `inputs.toml`, one table per input:

| field | meaning |
|---|---|
| `value` | number, `{min, max[, nominal]}` range, or list of load cases |
| `unit` | unit string, e.g. `"m2"`, `"degC"`, `"W/m2-K"` |
| `status` | `claimed` (vendor or operator number, not independently checked), `reported` (third-party source) or `assumed` (estimate) |
| `source` | URL or named report backing the value |
| `note` | optional context |

| input | value | status |
|---|---|---|
| **Load** | | |
| `thermal_design_power` | 175 (average) / 210 / 250 kW | claimed |
| `gpu_count` | 72 (one NVL72 rack per satellite) | assumed |
| `gpu_tdp` | 2,300 W per Rubin GPU | reported |
| `non_gpu_overhead` | 61.4 kW (Lenovo NVL72: 227 kW − 72 × 2,300 W) | claimed |
| **Chip limits** | | |
| `max_chip_temperature` | 95 °C (Frore; NVIDIA publishes none) | assumed |
| `reference_chip_temperature` | 85 °C (ICEF: HPC chips run near 85–95 °C) | reported |
| **Radiator and environment** | | |
| `radiator_area` | 160 m² panel | claimed |
| `radiator_sides` | 2 (ICEF: knife-edge, both faces radiate) | reported |
| `radiator_emissivity` | 0.85 (low end of ICEF's 0.85–0.90) | reported |
| `solar_absorptivity` | 0.15 (ICEF range 0.1–0.2) | reported |
| `solar_absorptivity_eol_delta` | +0.003 (AZ-93, ~4 years on ISS) – +0.07 (Z-93P, silicone-contaminated) | reported |
| `radiator_emissivity_eol_factor` | 0.998 (AZ-93 after 237 days on Mir: 0.906 → 0.904; no emittance given for the ~4-year ISS samples) | reported |
| `earth_view_factor` | 0.25 (rounded; Howell B-42 at 565–585 km gives 0.252–0.255) | reported |
| `earth_ir_flux` | 240 W/m² (NASA CERES) | reported |
| `solar_constant` | 1,361 W/m² (NASA Earth fact sheet) | reported |
| `earth_albedo` | 0.30 (rounded from 0.294) | reported |
| **Chip → coolant, per GPU** | | |
| `die_area` | 1,456 mm² | reported |
| `tim1_resistance` | 2–15 mm²·K/W (Arieca EXT) | claimed |
| `lid_contact_area` | 50 cm² | assumed |
| `tim2_resistance` | 0.04 (PTM7950) – 1.84 (CV-2946) K·cm²/W | claimed |
| `cold_plate_resistance` | 0.006–0.035 K/W, nominal 0.013 (tested) | claimed |
| **Coolant → space** | | |
| `coolant_loop_temperature_rise` | 7.5–12 K, nominal 10 | reported |
| `loop_panel_joint_conductance` | 7,000–15,000 W/m²K (equipment-side proxy) | reported |
| `joint_contact_fraction` | 0.05–0.15 of panel area | assumed |
| `panel_fin_efficiency` | 0.75–0.9, nominal 0.9 | reported |
| `dry_bolted_joint_conductance` | 250 W/m²K | reported |
| **Other** | | |
| `near_worst_fraction` | 0.75 | assumed |
| `coolant_inlet_temperature` | 45 °C (ground NVL72 rack; not used yet) | claimed |

## Layout

```
inputs.toml              every model input, with status and source
src/orbital_thermal/
  radiator.py            input loading, radiator balance, absorbed flux
  chain.py               chip -> coolant stage drops
  system.py              full stack, cases, panel area for the chip limit
  w_sweep.py             headline W-per-GPU chart
  tim2_sweep.py          TIM2 sweep chart
  plot_style.py          shared chart colors and styling
tests/                   pytest tests
outputs/                 generated charts (git-ignored)
```
