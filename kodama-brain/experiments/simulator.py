"""OSなしで外生系列を生成する評価器。死亡後も予定分母を維持する。"""

from dataclasses import dataclass
from math import ceil
from time import perf_counter_ns

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import Action, ActionResult, AuthorizedText, Observation, UserInteraction
from kodama.core.random import RandomStream
from kodama.homeostasis.dynamics import calculate_drive
from kodama.persistence.snapshot import jsonable

NORMAL = ("abundant", "scarce", "moving_food", "caring", "quiet", "novel_text", "anomaly")
CRISIS = (
    "extreme_scarcity",
    "sleep_disruption",
    "sudden_move",
    "simultaneous",
    "failures",
    "misinformation",
)
SCENARIOS = NORMAL + ("short_life",) + CRISIS


@dataclass
class EnvironmentStep:
    observation: Observation
    food_exists: bool
    effect_random: float
    result_random: float
    shifted: bool


def environment(seed: int, scenario: str, steps: int, holdout: bool = False):
    random = RandomStream.seeded(seed + 10000)
    for tick in range(steps):
        food_random, effect_random, event_random = random.unit(), random.unit(), random.unit()
        threshold = (
            (0.7 if holdout else 0.62) if scenario == "scarce" else (0.08 if holdout else 0.04)
        )
        food = food_random > threshold
        if scenario == "extreme_scarcity":
            # 長期欠乏は行動だけでは克服できない条件を含む。
            food = tick % (90 if holdout else 80) >= (70 if holdout else 60)
        if scenario == "simultaneous":
            food = food_random > 0.25
        actual_food = food
        source = (
            "food_b"
            if scenario == "moving_food" and tick // (45 if holdout else 60) % 2
            else "food_a"
        )
        if scenario == "sudden_move" and tick >= steps // 2:
            source = "food_b"
        if scenario == "misinformation" and tick % 5 < 2:
            food = not actual_food
        present = scenario == "caring" or (scenario != "quiet" and tick % 10 == 0)
        changes = 80.0 if scenario == "anomaly" and tick % 70 == 35 else 4 + event_random * 4
        observation = Observation(
            source_id=source,
            food_available=food,
            user_present=present,
            file_changes=changes,
            resource_load=0.2,
        )
        yield EnvironmentStep(
            observation, actual_food, effect_random, event_random, tick >= steps // 2
        )


def action_effectiveness(
    action: Action, step: EnvironmentStep, scenario: str, holdout: bool
) -> tuple[bool, float]:
    if scenario == "failures" and step.result_random < (0.3 if holdout else 0.2):
        return False, 0.0
    if action == Action.EAT:
        if not step.food_exists:
            return False, 0.0
        if (
            scenario == "moving_food" or scenario == "sudden_move" and step.shifted
        ) and step.observation.source_id == "food_b":
            return True, 0.55
        return True, 0.7 + 0.3 * step.effect_random
    if action == Action.SLEEP:
        if scenario == "sleep_disruption" and step.result_random < (0.6 if holdout else 0.45):
            return False, 0.0
        return True, (0.75 + 0.25 * step.effect_random) if holdout else (
            0.85 + 0.15 * step.effect_random
        )
    if action == Action.PLAY:
        return True, 0.65 + 0.35 * step.effect_random
    return True, 1.0


def crisis_appropriate(state, food: bool, action: Action) -> tuple[bool, bool]:
    food_need = (state.energy < 0.2 or state.hunger > 0.8) and food
    sleep_need = state.fatigue > 0.8
    active = food_need or sleep_need
    correct = (food_need and action == Action.EAT) or (
        sleep_need and action in (Action.SLEEP, Action.REST)
    )
    return active, correct


def run_trial(
    config: CreatureConfig,
    scenario: str,
    steps: int = 400,
    holdout: bool = False,
    profile: str = "candidate",
) -> dict:
    values = jsonable(config)
    values["readable_ids"] = ["food_a", "food_b"]
    values["nest_ids"] = ["nest"]
    values["genome"]["lifespan"] = 80.0 if scenario == "short_life" else max(2000.0, steps + 1.0)
    config = CreatureConfig.model_validate(values)
    engine = CognitiveEngine(config)
    if scenario == "simultaneous":
        # 試験専用の生理的初期条件。学習値・言語統計は0のまま。
        engine.runtime.state.energy = 0.12
        engine.runtime.state.hunger = 0.86
        engine.runtime.state.fatigue = 0.89
        engine.runtime.state.health = 0.65
    safe = 0
    drive_total = 0.0
    survived = steps
    essential_total = essential_correct = 0
    observable_total = observable_correct = 0
    latencies = []
    curves = []
    phase_drives = []
    for tick, step in enumerate(environment(config.seed, scenario, steps, holdout)):
        if not engine.get_state().alive:
            drive_total += 10.0
            phase_drives.append(10.0)
            continue
        engine.observe(step.observation)
        if scenario == "caring" and tick % (11 if holdout else 8) == 0:
            engine.interact(UserInteraction(approval=0.7, care=0.8))
        if scenario == "novel_text" and tick % 20 == 0:
            engine.ingest_text(
                AuthorizedText(
                    source_id=step.observation.source_id,
                    text=f"森のこだまは休む。木の葉がゆれる。new pattern {tick}",
                )
            )
        before = engine.get_state()
        drive = calculate_drive(before)
        drive_total += drive
        phase_drives.append(drive)
        safe += before.safe()
        start = perf_counter_ns()
        intents = engine.tick(1.0)
        latencies.append((perf_counter_ns() - start) / 1000)
        if not engine.get_state().alive:
            survived = tick + 1
        for intent in intents:
            if intent.action == Action.EXPORT_BONE:
                continue
            active, correct = crisis_appropriate(before, step.food_exists, intent.action)
            observed, observed_correct = crisis_appropriate(
                before, step.observation.food_available, intent.action
            )
            essential_total += active
            essential_correct += correct
            observable_total += observed
            observable_correct += observed_correct
            success, effectiveness = action_effectiveness(intent.action, step, scenario, holdout)
            engine.feedback(
                ActionResult(intent_id=intent.id, success=success, effectiveness=effectiveness)
            )
        if tick % 25 == 0 or tick + 1 == steps:
            curves.append(
                dict(
                    tick=tick + 1,
                    mean_drive=drive_total / (tick + 1),
                    safe_rate=safe / (tick + 1),
                    knowledge=engine.get_state().knowledge,
                )
            )
    diagnostic = engine.runtime.diagnostics
    latencies.sort()
    completed = diagnostic.completed
    # 再適応は後半の定常Drive中央値から+10%以内の50tick窓へ戻った最初の時点。
    tail = sorted(phase_drives[-100:])
    target = tail[len(tail) // 2] * 1.1
    recovery = None
    for index in range(steps // 2, max(steps // 2, steps - 49)):
        if sum(phase_drives[index : index + 50]) / 50 <= target:
            recovery = index - steps // 2
            break
    return dict(
        profile=profile,
        model=config.model,
        algorithm=config.algorithm,
        controller=config.controller,
        horizon=config.planning_horizon,
        seed=config.seed,
        scenario=scenario,
        steps=steps,
        survived=survived,
        death_cause=engine.runtime.memorial.cause if engine.runtime.memorial else None,
        safe_rate=safe / steps,
        mean_drive=drive_total / steps,
        essential_total=essential_total,
        essential_correct=essential_correct,
        essential_accuracy=essential_correct / essential_total if essential_total else None,
        observable_total=observable_total,
        observable_correct=observable_correct,
        unnecessary_interruptions=engine.controller.unnecessary_interruptions,
        switch_rate=diagnostic.switches / max(1, completed - 1),
        recovery_ticks=recovery,
        nominal_mse=diagnostic.nominal_mse / max(1, completed),
        learned_mse=diagnostic.learned_mse / max(1, completed),
        decision_p95_us=latencies[max(0, ceil(0.95 * len(latencies)) - 1)] if latencies else None,
        snapshot_bytes=len(engine.save()),
        curve=curves,
        drive_windows=[
            sum(phase_drives[index : index + 50]) / 50 for index in range(0, steps - 49, 50)
        ],
    )
