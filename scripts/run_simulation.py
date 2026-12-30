"""Grid loader and runner for ExperimentGuard ADEMP Plan 1."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml
from scipy.optimize import brentq
from scipy.stats import norm

GRID_PATH = Path(__file__).resolve().parents[1] / "config" / "grid.yaml"
ALPHA = 0.05


@dataclass(frozen=True, slots=True)
class Scenario:
    """One scenario in the 270-scenario simulation grid."""

    scenario_id: int
    block: str
    n_per_arm: int
    p0: float
    effect_key: str
    theta: float
    relative_lift: float
    cluster_size: int
    treatment_loss: float
    n_looks: int
    rho: float

    @property
    def runnable(self) -> bool:
        """True if this scenario can run on today's simulator (K = 1 and rho = 0)."""
        return self.n_looks == 1 and self.rho == 0.0


def _solve_delta(n_per_arm: int, p0: float, power: float) -> float:
    """Solve for the absolute effect delta achieving target power at alpha=0.05."""
    z_alpha = float(norm.ppf(1.0 - ALPHA / 2.0))
    z_beta = float(norm.ppf(power))

    def residual(delta: float) -> float:
        p1 = p0 + delta
        se1 = ((p0 * (1.0 - p0) + p1 * (1.0 - p1)) / n_per_arm) ** 0.5
        return delta - (z_alpha + z_beta) * se1

    return float(brentq(residual, 1e-12, 1.0 - p0 - 1e-12))


def load_grid(path: Path = GRID_PATH) -> list[Scenario]:
    """Expand config/grid.yaml into 270 frozen Scenario dataclasses.

    Validates every computed delta (rounded to 5 decimals) against the YAML table.
    """
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    n_values: list[int] = raw["n_per_arm"]
    p0_values: list[float] = raw["baseline_rates"]
    effect_keys: list[str] = raw["effects_keys"]
    table: dict[int, dict[float, dict[str, float]]] = raw["effects"]

    computed: dict[tuple[int, float, str], float] = {}
    for n in n_values:
        for p0 in p0_values:
            for key in effect_keys:
                if key == "null":
                    delta = 0.0
                elif key in ("d50", "d80"):
                    power = 0.5 if key == "d50" else 0.8
                    delta = _solve_delta(n, p0, power)
                    expected = float(table[n][p0][key])
                    if round(delta, 5) != expected:
                        raise ValueError(
                            f"effects table mismatch for (n={n}, p0={p0}, {key}): "
                            f"computed {round(delta, 5):.5f}, table has {expected:.5f}"
                        )
                else:
                    raise ValueError(f"unknown effect key: {key!r}")
                computed[(n, p0, key)] = delta

    scenarios: list[Scenario] = []
    scenario_id = 1
    for block in raw["blocks"]:
        name: str = block["name"]
        failure_factor: str = block["failure_factor"]
        defaults: dict = block["defaults"]
        levels: list = block["levels"]

        for n in n_values:
            for p0 in p0_values:
                for key in effect_keys:
                    theta = computed[(n, p0, key)]
                    relative_lift = theta / p0
                    for level in levels:
                        params = dict(defaults)
                        if failure_factor != "none":
                            params[failure_factor] = level
                        scenarios.append(
                            Scenario(
                                scenario_id=scenario_id,
                                block=name,
                                n_per_arm=n,
                                p0=p0,
                                effect_key=key,
                                theta=theta,
                                relative_lift=relative_lift,
                                cluster_size=int(params["cluster_size"]),
                                treatment_loss=float(params["treatment_loss"]),
                                n_looks=int(params["n_looks"]),
                                rho=float(params["rho"]),
                            )
                        )
                        scenario_id += 1

    return scenarios
