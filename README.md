# orbital-thermal

Thermal budget for an orbiting spacecraft. The first scope is the **radiator** only: how much heat it can reject.

## Layout

```
inputs.toml              all model inputs, one table per quantity
src/orbital_thermal/     the model (radiator.py, chain.py, system.py, w_sweep.py, tim2_sweep.py, plot_style.py)
tests/                   pytest tests
outputs/                 generated results and plots (git-ignored)
```

## Inputs

Each entry in `inputs.toml` is a table with these fields:

| field    | meaning |
|----------|---------|
| `value`  | number                                                  |
| `unit`   | unit string, e.g. `"m2"`, `"K"`, `"W"`                  |
| `status` | `claimed` (vendor / operator number, not independently verified), `reported` (third-party analysis) or `assumed` |
| `source` | URL or note backing the value                           |

Current inputs:

| input           | value  | status    |
|-----------------|--------|-----------|
| `radiator_area`       | 160 m² (panel) | claimed |
| `radiator_sides`      | 2              | reported  |
| `radiator_emissivity` | 0.85           | assumed   |
| `thermal_design_power` | 175 (average) / 210 / 250 kW (Starmind load cases) | claimed |
| `gpu_count` | 72 Rubin GPUs (Kyber Galaxy) | claimed |
| `gpu_tdp` | 2300 W per Rubin GPU | reported |
| `non_gpu_overhead` | 9.4 kW (CPUs + switches: 175 kW average − 72 × 2300 W) | assumed |
| `max_chip_temperature` | 95 °C (Frore, not an NVIDIA spec) | assumed |
| `reference_chip_temperature` | 85 °C (ICEF: HPC chips run near 85–95 °C) | reported |
| `dry_bolted_joint_conductance` | 250 W/m²K loop → panel (NASA guidebook) | reported |
| `coolant_inlet_temperature` | 45 °C (ground rack, not used yet) | claimed |
| `solar_absorptivity` | 0.15 (ICEF range 0.1–0.2) | reported |
| `earth_view_factor` | 0.25 | assumed |
| `earth_ir_flux` | 240 W/m² | reported |
| `solar_constant` | 1361 W/m² | reported |
| `earth_albedo` | 0.30 | reported |

`radiator_area` is the panel area. The radiating surface is `radiator_area × radiator_sides` = 320 m².

## Radiator model

Absorbed flux per m² of radiating surface, and the radiator balance:

```
q_in = ε · 240 · F + α · 1361 · 0.30 · F          [W/m²]
Q + q_in · A · N = ε · σ · A · N · T_rad⁴
```

- `240` (`earth_ir_flux`): Earth's IR, W/m²
- `1361 · 0.30` (`solar_constant` · `earth_albedo`): sunlight reflected off Earth, W/m²
- `F` (`earth_view_factor`): how much of each face's view is Earth (0 to 1)
- `α` (`solar_absorptivity`): how much sunlight the coating absorbs

ICEF's cooling chapter ([SBDC Roadmap Ch1.3](https://icef.go.jp/wp-content/themes/icef_new/pdf/roadmap/2026/ICEF%20SBDC%20Roadmap%20Ch1.3%20Cooling%20Nov%202026.pdf)) assumes the radiator runs a fixed 8 K below the chip. This model doesn't use a fixed margin: `system.py` works out the chip -> panel drop from the chain (TIMs, cold plate, coolant loop, joint, fin efficiency). On its own, `radiator.py` checks `T_rad` against `max_chip_temperature` itself, an optimistic bound with zero chain drop.

Not modeled yet: sink temperature above deep space, and direct sunlight on the faces (zero for a knife-edge panel kept edge-on to the Sun).

## Setup

```sh
python -m venv .venv
.venv/bin/pip install -e '.[dev]'
```

## Usage

**Headline:** max power per GPU that still holds the chip at 95 °C (and at 85 °C) with the claimed 160 m² panel. Sweeps W per GPU with `load = gpu_count × W + non_gpu_overhead`, full chip -> space stack, band from every swept input at its best end to every one at its worst end, nominal and near-worst lines, and the dry bolted joint case. Prints the max W per case and writes `outputs/w_per_gpu_sweep.png`:

```sh
.venv/bin/python -m orbital_thermal.w_sweep
```

Radiator only:

```sh
.venv/bin/python -m orbital_thermal.radiator
```

Every input comes from `inputs.toml`, and the script stops with a message if one is missing. It prints the absorbed heat, the operating limit and the net heat rejected at it, then for each load case the radiator temperature needed, the margin to the limit, OK/FAIL, and the breakeven F: the Earth view factor at which that load puts the radiator exactly at its limit. 
Chip -> coolant temperature drop per GPU (die -> lid TIM1, lid -> cold plate TIM2, cold plate -> coolant):

```sh
.venv/bin/python -m orbital_thermal.chain
```

Full chip -> space stack (chain + coolant loop rise + loop -> panel joint + panel fin efficiency), best / nominal / near-worst / worst plus a dry bolted loop → panel joint (250 W/m²K, rest nominal), per load case. The load sets the per-GPU power: `load = gpu_count × W + non_gpu_overhead`, so 175 / 210 / 250 kW is 2300 / 2786 / 3342 W per GPU:

```sh
.venv/bin/python -m orbital_thermal.system
```

TIM2 sweep over `tim2_resistance` (min to max), per load case: chip temperature with the claimed panel, and panel area needed to hold the chip at `max_chip_temperature`. It uses the full stack; each panel shows a band from every other swept input at its best end to every one at its worst end, with a line at their midpoints. Writes `outputs/tim2_sweep.png`:

```sh
.venv/bin/python -m orbital_thermal.tim2_sweep
```

Run tests with `.venv/bin/python -m pytest`.
