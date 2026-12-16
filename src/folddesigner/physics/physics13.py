"""Continuous 2D force field with all thirteen historical residue letters.

H P K R Q I J keep the exact parameters of the v2-v4 continuous model.
A B C D E F have no historical continuous parameters, so v5 defines them
here from their v1 lattice personalities:

- A: hydrophobic, flexible (no bond-angle preference);
- B: hydrophobic, fixed straight bond angle (180 degrees);
- C: hydrophobic, fixed right-angle turn (90 degrees);
- D: hydrophobic with negative charge;
- E: polar with positive charge;
- F: hydrophobic with strong spatial exclusion (cannot approach others).

D/E charge pairs are new energy terms: same-sign pairs repel, opposite-sign
pairs attract, with the same sin^2 contact-shaped envelope as the historical
same-category contact. F exclusion is a smooth truncated-logarithmic wall.
These v5 definitions are labelled as such in every dataset they produce.
"""
from __future__ import annotations
import math
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

DEG = math.pi / 180.0
MODEL_NAME = (
    "2D continuous force field, 13 residue letters; HPKRQIJ keep v2-v4 parameters, "
    "ABCDEF use v5-defined continuous parameters derived from their v1 roles"
)
ALGORITHM_VERSION = "multistart-continuous-annealing-1.0"

RESIDUES = {
    "H": {"category": "hydrophobic", "radius": 1.0, "min_angle": None, "max_angle": None,
          "charge": 0, "exclusion": False},
    "P": {"category": "polar", "radius": 1.0, "min_angle": None, "max_angle": None,
          "charge": 0, "exclusion": False},
    "K": {"category": "hydrophobic", "radius": 2.0, "min_angle": 150.0, "max_angle": 170.0,
          "charge": 0, "exclusion": False},
    "Q": {"category": "polar", "radius": 2.0, "min_angle": 150.0, "max_angle": 170.0,
          "charge": 0, "exclusion": False},
    "R": {"category": "hydrophobic", "radius": 1.5, "min_angle": 145.0, "max_angle": 145.0,
          "charge": 0, "exclusion": False},
    "I": {"category": "hydrophobic", "radius": 3.0, "min_angle": 150.0, "max_angle": 180.0,
          "charge": 0, "exclusion": False},
    "J": {"category": "polar", "radius": 2.0, "min_angle": 150.0, "max_angle": 150.0,
          "charge": 0, "exclusion": False},
    # v5-defined continuous parameters for the v1-only letters.
    "A": {"category": "hydrophobic", "radius": 1.0, "min_angle": None, "max_angle": None,
          "charge": 0, "exclusion": False},
    "B": {"category": "hydrophobic", "radius": 1.0, "min_angle": 180.0, "max_angle": 180.0,
          "charge": 0, "exclusion": False},
    "C": {"category": "hydrophobic", "radius": 1.0, "min_angle": 90.0, "max_angle": 90.0,
          "charge": 0, "exclusion": False},
    "D": {"category": "hydrophobic", "radius": 1.0, "min_angle": None, "max_angle": None,
          "charge": -1, "exclusion": False},
    "E": {"category": "polar", "radius": 1.0, "min_angle": None, "max_angle": None,
          "charge": 1, "exclusion": False},
    "F": {"category": "hydrophobic", "radius": 1.0, "min_angle": None, "max_angle": None,
          "charge": 0, "exclusion": True},
}
ALPHABET = frozenset(RESIDUES)
LETTERS = "".join(sorted(ALPHABET))
DEFAULTS = {
    "bond_length": 1.0, "bond_k": 80.0, "angle_k": 100.0,
    "collision_distance": 0.5, "collision_k": 120.0,
    "contact_strength": 0.5, "solvent_strength": 0.25,
    "interaction_min": 0.5, "interaction_max": 1.5, "cell_size": 1.5,
    # v5-defined charge and F-exclusion parameters.
    "charge_same": 2.0, "charge_opposite": -2.0,
    "exclusion_distance": 2.0, "exclusion_k": 120.0,
}
Point = Tuple[float, float]


def normalize_sequence(sequence: str, maximum: int = 5000) -> str:
    normalized = "".join(str(sequence).split()).upper()
    if len(normalized) < 2:
        raise ValueError("序列至少需要 2 个氨基酸。")
    if len(normalized) > maximum:
        raise ValueError(f"最多支持 {maximum} 个氨基酸。")
    invalid = set(normalized) - ALPHABET
    if invalid:
        raise ValueError(f"包含未知氨基酸：{''.join(sorted(invalid))}。可用字母：{LETTERS}")
    return normalized


def initial_positions(sequence: str) -> List[List[float]]:
    """Constrained residues turn right successively, forming helical segments."""
    sequence = normalize_sequence(sequence)
    positions = [[0.0, 0.0]]
    heading = 0.0
    for i in range(1, len(sequence)):
        if i >= 2:
            definition = RESIDUES[sequence[i - 1]]
            if definition["min_angle"] is not None:
                target = (definition["min_angle"] + definition["max_angle"]) * 0.5 * DEG
                heading += math.pi - target
        previous = positions[-1]
        positions.append([previous[0] + math.cos(heading), previous[1] + math.sin(heading)])
    return positions


def bond_angle_degrees(positions: Sequence[Sequence[float]], index: int) -> Optional[float]:
    if index <= 0 or index >= len(positions) - 1:
        return None
    center, previous, following = positions[index], positions[index - 1], positions[index + 1]
    ux, uy = previous[0] - center[0], previous[1] - center[1]
    vx, vy = following[0] - center[0], following[1] - center[1]
    denominator = math.hypot(ux, uy) * math.hypot(vx, vy)
    if denominator < 1e-12:
        return None
    cosine = max(-1.0, min(1.0, (ux * vx + uy * vy) / denominator))
    return math.acos(cosine) / DEG


def radius_of_gyration(positions: Sequence[Sequence[float]]) -> float:
    n = len(positions)
    center_x = sum(point[0] for point in positions) / n
    center_y = sum(point[1] for point in positions) / n
    return math.sqrt(sum((p[0] - center_x) ** 2 + (p[1] - center_y) ** 2 for p in positions) / n)


def _segments_intersect(a, b, c, d, epsilon=1e-10):
    def orientation(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    def on_segment(p, q, r):
        return (min(p[0], q[0]) - epsilon <= r[0] <= max(p[0], q[0]) + epsilon and
                min(p[1], q[1]) - epsilon <= r[1] <= max(p[1], q[1]) + epsilon)

    o1, o2 = orientation(a, b, c), orientation(a, b, d)
    o3, o4 = orientation(c, d, a), orientation(c, d, b)
    if (((o1 > epsilon and o2 < -epsilon) or (o1 < -epsilon and o2 > epsilon)) and
            ((o3 > epsilon and o4 < -epsilon) or (o3 < -epsilon and o4 > epsilon))):
        return True
    return ((abs(o1) <= epsilon and on_segment(a, b, c)) or
            (abs(o2) <= epsilon and on_segment(a, b, d)) or
            (abs(o3) <= epsilon and on_segment(c, d, a)) or
            (abs(o4) <= epsilon and on_segment(c, d, b)))


def count_bond_crossings(positions, cell_size=1.5):
    """Count non-adjacent bond intersections using a segment-AABB grid."""
    segment_count = len(positions) - 1
    if segment_count < 3:
        return 0
    grid = {}
    segment_cells = []
    for i in range(segment_count):
        a, b = positions[i], positions[i + 1]
        min_x, max_x = sorted((a[0], b[0]))
        min_y, max_y = sorted((a[1], b[1]))
        cells = [(x, y)
                 for x in range(math.floor(min_x / cell_size), math.floor(max_x / cell_size) + 1)
                 for y in range(math.floor(min_y / cell_size), math.floor(max_y / cell_size) + 1)]
        segment_cells.append(cells)
        for cell in cells:
            grid.setdefault(cell, []).append(i)
    crossings = 0
    for i, cells in enumerate(segment_cells):
        candidates = set()
        for cell in cells:
            candidates.update(grid[cell])
        for j in candidates:
            if j < i + 2:
                continue
            if _segments_intersect(positions[i], positions[i + 1], positions[j], positions[j + 1]):
                crossings += 1
    return crossings


def candidate_contact_pairs(sequence: str) -> List[Tuple[int, int, str]]:
    """Non-bonded pairs whose interaction can be attractive.

    Same-category pairs (excluding F) attract even when only one side is
    charged (e.g. D-H), matching the force field. Opposite-charge D-E pairs
    attract through the charge term. Same-charge D-D/E-E pairs and any pair
    involving F are never net-attractive, so they are not model candidates.
    """
    sequence = normalize_sequence(sequence)
    pairs = []
    for i in range(len(sequence)):
        definition_i = RESIDUES[sequence[i]]
        for j in range(i + 2, len(sequence)):
            definition_j = RESIDUES[sequence[j]]
            charge_i, charge_j = definition_i["charge"], definition_j["charge"]
            if charge_i and charge_j:
                if charge_i != charge_j:
                    pairs.append((i, j, "charge"))
                continue
            if sequence[i] == "F" or sequence[j] == "F":
                continue
            if definition_i["category"] == definition_j["category"]:
                pairs.append((i, j, definition_i["category"]))
    return pairs


class Fold:
    def __init__(self, sequence: str, positions: Optional[Sequence[Sequence[float]]] = None,
                 options: Optional[Dict[str, float]] = None) -> None:
        self.sequence = normalize_sequence(sequence)
        self.options = dict(DEFAULTS)
        if options:
            self.options.update(options)
        self.positions = ([[float(p[0]), float(p[1])] for p in positions]
                          if positions is not None else initial_positions(self.sequence))
        if len(self.positions) != len(self.sequence):
            raise ValueError("坐标数量必须与序列长度一致。")
        self.external_forces: Dict[int, Point] = {}

    def set_external_forces(self, forces: Iterable[Tuple[int, Point]]) -> None:
        self.external_forces = {}
        for index, force in forces:
            if index < 0 or index >= len(self.sequence):
                raise ValueError("外力残基索引无效。")
            self.external_forces[index] = (float(force[0]), float(force[1]))

    def clear_external_forces(self) -> None:
        self.external_forces.clear()

    def _grid(self) -> Dict[Tuple[int, int], List[int]]:
        cell_size = self.options["cell_size"]
        if cell_size < self.options["interaction_max"]:
            raise ValueError("网格尺寸不能小于最大作用距离。")
        grid: Dict[Tuple[int, int], List[int]] = {}
        for index, point in enumerate(self.positions):
            key = (math.floor(point[0] / cell_size), math.floor(point[1] / cell_size))
            grid.setdefault(key, []).append(index)
        return grid

    def compute(self):
        n = len(self.sequence)
        positions, options = self.positions, self.options
        forces = [[0.0, 0.0] for _ in range(n)]
        exposures, occlusion = [0.0] * n, [0.0] * n
        solvent_neighbors = {i: [] for i, r in enumerate(self.sequence)
                             if RESIDUES[r]["category"] == "polar"}
        bond_angles: List[Optional[float]] = [None] * n
        bond_energy = angle_energy = collision_energy = 0.0
        hydrophobic_energy = polar_energy = solvent_energy = 0.0
        charge_energy = exclusion_energy = 0.0
        hydrophobic_pairs = polar_pairs = collision_pairs = 0

        def add_radial_force(i, j, dx, dy, distance, derivative):
            factor = derivative / distance
            fx, fy = factor * dx, factor * dy
            forces[i][0] += fx
            forces[i][1] += fy
            forces[j][0] -= fx
            forces[j][1] -= fy

        for i in range(n - 1):
            dx = positions[i + 1][0] - positions[i][0]
            dy = positions[i + 1][1] - positions[i][1]
            distance = math.hypot(dx, dy)
            if distance < 1e-12:
                dx, dy, distance = 1e-12, 0.0, 1e-12
            extension = distance - options["bond_length"]
            bond_energy += 0.5 * options["bond_k"] * extension * extension
            add_radial_force(i, i + 1, dx, dy, distance, options["bond_k"] * extension)

        for i in range(1, n - 1):
            definition = RESIDUES[self.sequence[i]]
            if definition["min_angle"] is None:
                continue
            ux, uy = positions[i - 1][0] - positions[i][0], positions[i - 1][1] - positions[i][1]
            vx, vy = positions[i + 1][0] - positions[i][0], positions[i + 1][1] - positions[i][1]
            ru, rv = math.hypot(ux, uy), math.hypot(vx, vy)
            if ru < 1e-10 or rv < 1e-10:
                continue
            cosine = max(-1.0, min(1.0, (ux * vx + uy * vy) / (ru * rv)))
            theta = math.acos(cosine)
            bond_angles[i] = theta / DEG
            minimum, maximum = definition["min_angle"] * DEG, definition["max_angle"] * DEG
            deviation = theta - minimum if theta < minimum else theta - maximum if theta > maximum else 0.0
            if deviation == 0.0:
                continue
            angle_energy += 0.5 * options["angle_k"] * deviation * deviation
            derivative = options["angle_k"] * deviation
            sine = math.sqrt(max(0.0, 1.0 - cosine * cosine))
            if sine > 1e-8:
                gradient_u = (-(vx / (ru * rv) - cosine * ux / (ru * ru)) / sine,
                              -(vy / (ru * rv) - cosine * uy / (ru * ru)) / sine)
                gradient_v = (-(ux / (ru * rv) - cosine * vx / (rv * rv)) / sine,
                              -(uy / (ru * rv) - cosine * vy / (rv * rv)) / sine)
            else:
                normal = (-uy / ru, ux / ru)
                sign = -1.0 if theta > math.pi * 0.5 else 1.0
                gradient_u = (sign * normal[0] / ru, sign * normal[1] / ru)
                gradient_v = (sign * normal[0] / rv, sign * normal[1] / rv)
            previous_force = (-derivative * gradient_u[0], -derivative * gradient_u[1])
            next_force = (-derivative * gradient_v[0], -derivative * gradient_v[1])
            forces[i - 1][0] += previous_force[0]
            forces[i - 1][1] += previous_force[1]
            forces[i + 1][0] += next_force[0]
            forces[i + 1][1] += next_force[1]
            forces[i][0] -= previous_force[0] + next_force[0]
            forces[i][1] -= previous_force[1] + next_force[1]

        grid = self._grid()
        interaction_min, interaction_max = options["interaction_min"], options["interaction_max"]
        span = interaction_max - interaction_min
        for i in range(n):
            point = positions[i]
            cell_x, cell_y = math.floor(point[0] / self.options["cell_size"]), math.floor(point[1] / self.options["cell_size"])
            category_i = RESIDUES[self.sequence[i]]["category"]
            residue_i = self.sequence[i]
            definition_i = RESIDUES[residue_i]
            for gx in range(cell_x - 1, cell_x + 2):
                for gy in range(cell_y - 1, cell_y + 2):
                    for j in grid.get((gx, gy), ()):
                        if j <= i:
                            continue
                        dx, dy = positions[j][0] - point[0], positions[j][1] - point[1]
                        distance = math.hypot(dx, dy)
                        if distance >= interaction_max:
                            continue
                        if distance < 1e-12:
                            angle = (((i + 1) * 17 + (j + 1) * 31) % 360) * DEG
                            dx, dy, distance = math.cos(angle) * 1e-12, math.sin(angle) * 1e-12, 1e-12
                        bonded = j == i + 1
                        category_j = RESIDUES[self.sequence[j]]["category"]
                        residue_j = self.sequence[j]
                        definition_j = RESIDUES[residue_j]
                        if not bonded:
                            if distance < options["collision_distance"]:
                                collision_pairs += 1
                                cutoff = options["collision_distance"]
                                strength = options["collision_k"]
                                collision_energy += strength * (
                                    math.log(cutoff / distance) + distance / cutoff - 1.0
                                )
                                derivative = strength * (1.0 / cutoff - 1.0 / distance)
                                add_radial_force(i, j, dx, dy, distance, derivative)
                            if (category_i == category_j and distance > interaction_min
                                    and residue_i != "F" and residue_j != "F"):
                                phase = math.pi * (distance - interaction_min) / span
                                pair_energy = -options["contact_strength"] * math.sin(phase) ** 2
                                derivative = -options["contact_strength"] * math.pi * math.sin(2 * phase) / span
                                add_radial_force(i, j, dx, dy, distance, derivative)
                                if category_i == "hydrophobic":
                                    hydrophobic_energy += pair_energy
                                    hydrophobic_pairs += 1
                                else:
                                    polar_energy += pair_energy
                                    polar_pairs += 1
                            if (definition_i["exclusion"] or definition_j["exclusion"]):
                                exclusion_cutoff = options["exclusion_distance"]
                                if distance < exclusion_cutoff:
                                    exclusion_energy += options["exclusion_k"] * (
                                        math.log(exclusion_cutoff / distance)
                                        + distance / exclusion_cutoff - 1.0
                                    )
                                    derivative = options["exclusion_k"] * (
                                        1.0 / exclusion_cutoff - 1.0 / distance
                                    )
                                    add_radial_force(i, j, dx, dy, distance, derivative)
                            charge_i = definition_i["charge"]
                            charge_j = definition_j["charge"]
                            if charge_i and charge_j and distance > interaction_min:
                                phase = math.pi * (distance - interaction_min) / span
                                strength = (options["charge_same"] if charge_i * charge_j > 0
                                            else options["charge_opposite"])
                                charge_energy += strength * math.sin(phase) ** 2
                                derivative = strength * math.pi * math.sin(2 * phase) / span
                                add_radial_force(i, j, dx, dy, distance, derivative)
                        if distance > interaction_min:
                            phase = math.pi * (distance - interaction_min) / span
                            weight = 0.5 * (1.0 + math.cos(phase))
                            weight_derivative = -0.5 * math.pi * math.sin(phase) / span
                        else:
                            weight, weight_derivative = 1.0, 0.0
                        if category_i == "polar":
                            occlusion[i] += weight
                            solvent_neighbors[i].append((j, dx, dy, distance, weight_derivative))
                        if category_j == "polar":
                            occlusion[j] += weight
                            solvent_neighbors[j].append((i, -dx, -dy, distance, weight_derivative))

        for i, neighbors in solvent_neighbors.items():
            denominator = 1.0 + occlusion[i]
            exposures[i] = 1.0 / denominator
            solvent_energy += -options["solvent_strength"] / denominator
            energy_derivative = options["solvent_strength"] / (denominator * denominator)
            for j, dx, dy, distance, weight_derivative in neighbors:
                add_radial_force(i, j, dx, dy, distance, energy_derivative * weight_derivative)

        external_energy = 0.0
        for index, force in self.external_forces.items():
            external_energy -= force[0] * positions[index][0] + force[1] * positions[index][1]
            forces[index][0] += force[0]
            forces[index][1] += force[1]
        physical_total = (bond_energy + angle_energy + collision_energy +
                          hydrophobic_energy + polar_energy + solvent_energy +
                          charge_energy + exclusion_energy)
        max_force = max(math.hypot(force[0], force[1]) for force in forces)
        bond_crossings = count_bond_crossings(positions, self.options["cell_size"])
        return {
            "bond_crossings": bond_crossings,
            "collision_pairs": collision_pairs,
            "total": physical_total + external_energy,
            "physical_total": physical_total,
            "external_energy": external_energy,
            "bond_energy": bond_energy, "angle_energy": angle_energy,
            "collision_energy": collision_energy,
            "hydrophobic_energy": hydrophobic_energy, "polar_energy": polar_energy,
            "solvent_energy": solvent_energy,
            "charge_energy": charge_energy, "exclusion_energy": exclusion_energy,
            "hydrophobic_pairs": hydrophobic_pairs, "polar_pairs": polar_pairs,
            "forces": forces, "exposures": exposures, "bond_angles": bond_angles,
            "max_force": max_force,
        }

    def contact_pairs(self) -> List[Tuple[int, int, str]]:
        """Attractive non-bonded contacts.

        Same-category pairs attract (excluding F, and excluding same-charge
        D-D/E-E pairs whose charge repulsion dominates); opposite-charge D-E
        pairs attract through the charge term.
        """
        pairs = []
        interaction_min, interaction_max = self.options["interaction_min"], self.options["interaction_max"]
        grid = self._grid()
        for i, point in enumerate(self.positions):
            cell_x, cell_y = math.floor(point[0] / self.options["cell_size"]), math.floor(point[1] / self.options["cell_size"])
            definition_i = RESIDUES[self.sequence[i]]
            for gx in range(cell_x - 1, cell_x + 2):
                for gy in range(cell_y - 1, cell_y + 2):
                    for j in grid.get((gx, gy), ()):
                        if j < i + 2:
                            continue
                        definition_j = RESIDUES[self.sequence[j]]
                        charge_i, charge_j = definition_i["charge"], definition_j["charge"]
                        if charge_i and charge_j:
                            if charge_i == charge_j:
                                continue
                            kind = "charge"
                        elif (definition_i["category"] == definition_j["category"]
                                and self.sequence[i] != "F" and self.sequence[j] != "F"):
                            kind = definition_i["category"]
                        else:
                            continue
                        distance = math.hypot(self.positions[j][0] - point[0],
                                              self.positions[j][1] - point[1])
                        if interaction_min < distance < interaction_max:
                            pairs.append((i, j, kind))
        return pairs


class Relaxer:
    def __init__(self, fold: Fold) -> None:
        self.fold = fold
        self.reset_motion()

    def reset_motion(self) -> None:
        self.step_size = 0.03
        self.iterations = 0
        self.converged = False
        state = self.fold.compute()
        self._state = state
        self.last_energy = state["total"]
        self.last_max_force = state["max_force"]

    def step(self, tolerance: float = 1e-3):
        if self.converged:
            return self._state
        current = self._state
        self.last_max_force = current["max_force"]
        if current["max_force"] < tolerance:
            self.converged = True
            return current
        scale = self.step_size / current["max_force"]
        original = self.fold.positions
        self.fold.positions = [
            [point[0] + current["forces"][i][0] * scale,
             point[1] + current["forces"][i][1] * scale]
            for i, point in enumerate(original)
        ]
        trial = self.fold.compute()
        self.iterations += 1
        if (math.isfinite(trial["total"]) and
                trial["total"] <= current["total"] + 1e-10 and
                trial["bond_crossings"] <= current["bond_crossings"] and
                trial["collision_pairs"] <= current["collision_pairs"]):
            self.last_energy = trial["total"]
            self._state = trial
            self.step_size = min(0.08, self.step_size * 1.04)
            return trial
        self.fold.positions = original
        self.last_energy = current["total"]
        self._state = current
        self.step_size *= 0.5
        if self.step_size < 1e-9:
            self.converged = True
        return current

    def run(self, max_iterations: int, tolerance: float = 1e-3):
        state = self._state
        while not self.converged and self.iterations < max_iterations:
            state = self.step(tolerance)
        return state
