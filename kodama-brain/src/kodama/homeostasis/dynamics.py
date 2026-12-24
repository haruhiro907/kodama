"""既知の代謝と行動効果。本能として与える数値を学習残差から分離する。"""

from kodama.core.contracts import Action, CreatureState

TARGETS = (0.85, 0.15, 0.15, 0.25, 0.2, 0.1, 1.0)
WEIGHTS = (2.5, 2.0, 2.0, 0.3, 0.3, 0.7, 3.0)
DEFAULT_EFFECT = (-0.01, 0.0, 0.01, -0.04, 0.0, 0.0, 0.0)
EFFECTS = {
    Action.EAT: (0.30, -0.42, 0.01, -0.02, 0.0, -0.02, 0.01),
    Action.SLEEP: (0.12, 0.0, -0.35, 0.03, 0.01, -0.12, 0.04),
    Action.REST: (0.10, 0.0, -0.15, 0.02, 0.0, -0.08, 0.02),
    Action.RETURN_NEST: (0.10, 0.0, -0.15, 0.02, 0.0, -0.08, 0.02),
    Action.PLAY: (-0.06, 0.02, 0.08, -0.40, -0.03, -0.08, 0.0),
    Action.EXPLORE: (-0.05, 0.02, 0.06, -0.22, 0.0, -0.01, 0.0),
    Action.APPROACH: (-0.02, 0.0, 0.01, -0.10, -0.40, -0.06, 0.0),
    Action.FLEE: (-0.04, 0.01, 0.05, 0.0, 0.03, -0.08, 0.0),
    Action.REPORT: (-0.03, 0.0, 0.03, 0.0, 0.0, -0.04, 0.0),
    Action.MOVE: (-0.03, 0.01, 0.03, -0.10, 0.0, 0.0, 0.0),
}


def calculate_drive(state: CreatureState, kind: str = "quadratic") -> float:
    """D(s)=Σw|s-target|^p。入力は生理状態、出力は不均衡の大きさ。"""
    exponent = 3 if kind == "nonlinear" else 2
    total = sum(
        weight * abs(value - target) ** exponent
        for value, target, weight in zip(state.vector(), TARGETS, WEIGHTS, strict=True)
    )
    if kind == "urgent":
        total += 6 * (
            max(0.25 - state.energy, 0.0) ** 2
            + max(state.hunger - 0.75, 0.0) ** 2
            + max(state.fatigue - 0.75, 0.0) ** 2
        )
    return total


def metabolize(state: CreatureState, seconds: float, rate: float) -> None:
    """小刻みの既知代謝。信頼・年齢・知識を目標値へ回帰させない。"""
    elapsed = seconds * rate
    state.energy -= 0.018 * elapsed
    state.hunger += 0.024 * elapsed
    state.fatigue += 0.018 * elapsed
    state.boredom += 0.018 * elapsed
    state.loneliness += 0.008 * elapsed
    state.stress = max(0.0, state.stress - 0.005 * elapsed)
    unhealthy = state.energy < 0.1 or state.hunger > 0.92 or state.fatigue > 0.95
    state.health += (-0.035 if unhealthy else 0.006) * elapsed
    state.set_vector(state.vector())


def apply_effect(state: CreatureState, action: Action, effectiveness: float = 1.0) -> None:
    state.set_vector(
        [
            value + delta * effectiveness
            for value, delta in zip(
                state.vector(), EFFECTS.get(action, DEFAULT_EFFECT), strict=True
            )
        ]
    )


def predict_effect(state: CreatureState, action: Action) -> CreatureState:
    prediction = state.model_copy()
    apply_effect(prediction, action)
    return prediction


def emergency(state: CreatureState) -> bool:
    return state.energy < 0.15 or state.hunger > 0.88 or state.fatigue > 0.9
