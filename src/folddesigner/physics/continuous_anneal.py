"""Simulated annealing for the thirteen-letter continuous force field.

Adapted from v4/annealing.py for short chains: a compound move consists of
random external-force pulses, force release and local relaxation, accepted by
Metropolis on the released physical energy. This is an optimization heuristic;
it never claims to enumerate all continuous conformations.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math
import random
import time
from typing import Dict, List, Optional

from .physics13 import Fold, Relaxer, radius_of_gyration


@dataclass
class ContinuousAnnealingConfig:
    steps: int = 8
    initial_relax_iterations: int = 300
    relax_iterations: int = 350
    temperature_start: float = 2.0
    temperature_end: float = 0.05
    hot_pulses: int = 6
    cold_pulses: int = 2
    hot_max_pulls: int = 3
    cold_max_pulls: int = 1
    hot_force: float = 25.0
    cold_force: float = 3.0
    hot_force_span: float = 15.0
    cold_force_span: float = 2.0
    closing_pulse_fraction: float = 0.65
    pull_tolerance: float = 5e-4
    relax_tolerance: float = 1e-2

    def validate(self) -> None:
        if self.steps < 1:
            raise ValueError("退火步数至少为 1。")
        if self.initial_relax_iterations < 1 or self.relax_iterations < 1:
            raise ValueError("弛豫步数至少为 1。")
        if self.temperature_start <= 0 or self.temperature_end <= 0:
            raise ValueError("温度必须大于 0。")
        if self.temperature_end > self.temperature_start:
            raise ValueError("最终温度不能高于初始温度。")
        if self.hot_pulses < 1 or self.cold_pulses < 1:
            raise ValueError("脉冲数至少为 1。")
        if self.hot_max_pulls < 1 or self.cold_max_pulls < 1:
            raise ValueError("拉扯残基数至少为 1。")
        if min(self.hot_force, self.cold_force) <= 0:
            raise ValueError("拉力必须大于 0。")
        if min(self.hot_force_span, self.cold_force_span) < 0:
            raise ValueError("拉力范围不能为负。")
        if not 0 <= self.closing_pulse_fraction <= 1:
            raise ValueError("闭合脉冲比例必须在 0 到 1 之间。")

    def temperature(self, step: int) -> float:
        if self.steps == 1:
            return self.temperature_start
        fraction = max(0.0, min(1.0, step / (self.steps - 1)))
        return self.temperature_start * (self.temperature_end / self.temperature_start) ** fraction

    def schedule(self, step: int, sequence_length: int) -> Dict:
        fraction = 0.0 if self.steps == 1 else step / (self.steps - 1)
        pulse_count = round(self.hot_pulses + fraction * (self.cold_pulses - self.hot_pulses))
        maximum_pulls = round(
            self.hot_max_pulls + fraction * (self.cold_max_pulls - self.hot_max_pulls)
        )
        minimum_force = self.hot_force + fraction * (self.cold_force - self.hot_force)
        force_span = self.hot_force_span + fraction * (
            self.cold_force_span - self.hot_force_span
        )
        return {
            "fraction": fraction,
            "temperature": self.temperature(step),
            "pulse_count": pulse_count,
            "maximum_pulls": min(sequence_length, maximum_pulls),
            "force_range": [minimum_force, minimum_force + force_span],
        }


def _positions(fold: Fold) -> List[List[float]]:
    return [point[:] for point in fold.positions]


def _snapshot(fold: Fold, state: Dict) -> Dict:
    return {
        "metrics": {
            "physical_total": state["physical_total"],
            "bond_energy": state["bond_energy"],
            "angle_energy": state["angle_energy"],
            "collision_energy": state["collision_energy"],
            "collision_pairs": state["collision_pairs"],
            "hydrophobic_energy": state["hydrophobic_energy"],
            "polar_energy": state["polar_energy"],
            "solvent_energy": state["solvent_energy"],
            "charge_energy": state["charge_energy"],
            "exclusion_energy": state["exclusion_energy"],
            "hydrophobic_pairs": state["hydrophobic_pairs"],
            "polar_pairs": state["polar_pairs"],
            "max_force": state["max_force"],
            "bond_crossings": state["bond_crossings"],
            "radius_of_gyration": radius_of_gyration(fold.positions),
        },
        "positions": _positions(fold),
        "contact_pairs": fold.contact_pairs(),
    }


def metropolis_accept(delta_energy: float, temperature: float, rng: random.Random) -> bool:
    if delta_energy <= 0:
        return True
    if temperature <= 0:
        return False
    return rng.random() < math.exp(-delta_energy / temperature)


def _apply_pulses(fold: Fold, relaxer: Relaxer, rng: random.Random,
                  schedule: Dict, config: ContinuousAnnealingConfig) -> List[Dict]:
    pulses = []
    maximum_pulls = schedule["maximum_pulls"]
    minimum_force, maximum_force = schedule["force_range"]
    force_span = maximum_force - minimum_force
    for pulse_index in range(schedule["pulse_count"]):
        closing_pair = None
        if maximum_pulls >= 2 and rng.random() < config.closing_pulse_fraction:
            anchor = rng.randrange(len(fold.sequence))
            candidates = [index for index in range(len(fold.sequence))
                          if abs(index - anchor) >= 6 and 2.0 < math.hypot(
                              fold.positions[index][0] - fold.positions[anchor][0],
                              fold.positions[index][1] - fold.positions[anchor][1],
                          ) < 15.0]
            if candidates:
                closing_pair = (anchor, rng.choice(candidates))
        if closing_pair is not None:
            indices = list(closing_pair)
        else:
            indices = rng.sample(range(len(fold.sequence)), rng.randint(1, maximum_pulls))
        closing_direction = None
        if closing_pair is not None:
            first, second = closing_pair
            dx = fold.positions[second][0] - fold.positions[first][0]
            dy = fold.positions[second][1] - fold.positions[first][1]
            distance = math.hypot(dx, dy)
            closing_direction = (dx / distance, dy / distance)
        forces = []
        for index in indices:
            magnitude = minimum_force + rng.random() * force_span
            if closing_pair is not None:
                sign = 1.0 if index == closing_pair[0] else -1.0
                forces.append((index, (sign * closing_direction[0] * magnitude,
                                       sign * closing_direction[1] * magnitude)))
            else:
                angle = rng.random() * math.tau
                forces.append((index, (math.cos(angle) * magnitude,
                                       math.sin(angle) * magnitude)))
        fold.set_external_forces(forces)
        pulse_steps = rng.randint(3, 7)
        relaxer.reset_motion()
        state = relaxer.run(pulse_steps, config.pull_tolerance)
        pulses.append({
            "index": pulse_index,
            "steps": pulse_steps,
            "mode": "closing" if closing_pair is not None else "random",
            "closing_pair": list(closing_pair) if closing_pair is not None else None,
            "indices": indices,
            "forces": [list(force) for _, force in forces],
            "max_force_after": state["max_force"],
            "bond_crossings_after": state["bond_crossings"],
        })
    return pulses


def run_continuous_annealing(sequence: str, seed: int,
                             config: Optional[ContinuousAnnealingConfig] = None,
                             positions=None, progress: bool = True) -> Dict:
    config = config or ContinuousAnnealingConfig()
    config.validate()
    rng = random.Random(seed)
    fold = Fold(sequence, positions)
    relaxer = Relaxer(fold)
    started = time.perf_counter()
    initial_state = relaxer.run(config.initial_relax_iterations, config.relax_tolerance)
    if initial_state["bond_crossings"] or initial_state["collision_pairs"]:
        raise ValueError(
            "初始构象在弛豫后仍存在键交叉或非键重叠；请更换安全初态。"
            f" crossings={initial_state['bond_crossings']},"
            f" collisions={initial_state['collision_pairs']}"
        )
    initial = _snapshot(fold, initial_state)
    current = initial
    best = initial
    trials = []
    accepted_count = uphill_accepted_count = 0

    if progress:
        print(f"initial E={current['metrics']['physical_total']:.6f}", flush=True)

    for step in range(config.steps):
        step_started = time.perf_counter()
        schedule = config.schedule(step, len(fold.sequence))
        fold.positions = [point[:] for point in current["positions"]]
        fold.clear_external_forces()
        relaxer.reset_motion()
        pulses = _apply_pulses(fold, relaxer, rng, schedule, config)
        fold.clear_external_forces()
        relaxer.reset_motion()
        final_state = relaxer.run(config.relax_iterations, config.relax_tolerance)
        candidate = _snapshot(fold, final_state)
        energy = candidate["metrics"]["physical_total"]
        current_energy = current["metrics"]["physical_total"]
        delta_energy = energy - current_energy
        safety_rejected = bool(candidate["metrics"]["bond_crossings"]
                               or candidate["metrics"]["collision_pairs"])
        accepted = False if safety_rejected else metropolis_accept(
            delta_energy, schedule["temperature"], rng,
        )
        if accepted:
            current = candidate
            accepted_count += 1
            if delta_energy > 0:
                uphill_accepted_count += 1
            if energy < best["metrics"]["physical_total"]:
                best = candidate
        record = {
            "index": step,
            **schedule,
            "candidate": candidate,
            "delta_energy": delta_energy,
            "accepted": accepted,
            "uphill": delta_energy > 0,
            "safety_rejected": safety_rejected,
            "current_energy_after": current["metrics"]["physical_total"],
            "best_energy_after": best["metrics"]["physical_total"],
            "relax_iterations": relaxer.iterations,
            "relax_converged": relaxer.converged,
            "pulses": pulses,
            "duration_seconds": time.perf_counter() - step_started,
        }
        trials.append(record)
        if progress:
            print(
                f"step {step + 1}/{config.steps} T={schedule['temperature']:.4g} "
                f"pulses={schedule['pulse_count']} pulls<={schedule['maximum_pulls']} "
                f"dE={delta_energy:.6f} accepted={accepted} "
                f"current={current['metrics']['physical_total']:.6f} "
                f"best={best['metrics']['physical_total']:.6f}", flush=True,
            )

    fold.positions = [point[:] for point in best["positions"]]
    fold.clear_external_forces()
    return {
        "algorithm": "pull-release-relax Metropolis annealing on the 13-letter continuous force field",
        "sampling_caveat": "compound pull-release-relax moves are used for optimization, not certified Boltzmann sampling",
        "sequence": fold.sequence,
        "length": len(fold.sequence),
        "seed": seed,
        "config": asdict(config),
        "initial": initial,
        "final_current": current,
        "best": best,
        "accepted_moves": accepted_count,
        "uphill_accepted_moves": uphill_accepted_count,
        "trials": trials,
        "duration_seconds": time.perf_counter() - started,
    }
