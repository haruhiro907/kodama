"""エージェントには観測のみ、採点器には真値を渡すv0.3評価環境。"""

import sys
from math import ceil
from pathlib import Path
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simulator import CRISIS, NORMAL, action_effectiveness, environment

from kodama import CognitiveEngine, CreatureConfig
from kodama.cognition.goals import GOALS, goal_complete, need_values
from kodama.core.contracts import Action, ActionResult, AuthorizedText
from kodama.homeostasis.dynamics import calculate_drive

SCENARIOS = NORMAL + CRISIS + ("partial", "short_life")
BASE = dict(
    model="kce10",
    algorithm="lin_ucb",
    learning_retention=0.995,
    controller="completion",
    language_mode="ppm",
    grounding_mode="reward",
    vocabulary_replacement=True,
    detector="online_z",
)
PROFILES = {
    "v02": {},
    "goal": {"goal_policy": True},
    "belief": {"belief_policy": True},
    "grounding": {"context_grounding": True, "concept_learning": True},
    "world": {"adaptive_world": True},
    "replay": {"sleep_replay": True},
    "horizon": {"adaptive_world": True, "adaptive_horizon": True, "planning_horizon": 3},
    "integrated": {
        "goal_policy": True,
        "belief_policy": True,
        "context_grounding": True,
        "concept_learning": True,
        "adaptive_world": True,
        "sleep_replay": True,
    },
    "goal-belief": {"goal_policy": True, "belief_policy": True},
    "goal-world": {"goal_policy": True, "adaptive_world": True},
    "goal-grounding": {"goal_policy": True, "context_grounding": True, "concept_learning": True},
    "minimal": {
        "goal_policy": True,
        "belief_policy": True,
        "adaptive_world": True,
        "sleep_replay": True,
    },
    "oracle": {},
}


def run_trial(
    seed: int,
    profile: str,
    scenario: str,
    steps: int,
    changes: dict | None = None,
    holdout: bool = False,
    raw_latencies: bool = False,
) -> dict:
    values = CreatureConfig.seeded(
        seed,
        readable_ids=["food_a", "food_b"],
        nest_ids=["nest"],
        purpose="research",
        **(BASE | PROFILES.get(profile, {}) | (changes or {})),
    ).model_dump()
    values["genome"]["lifespan"] = 80.0 if scenario == "short_life" else max(steps + 1, 2000.0)
    engine = CognitiveEngine.create_research(CreatureConfig.model_validate(values))
    initial_audit = engine.get_cognition()
    assert initial_audit["life"]["experience_events"] == 0 and not any(engine.learner.visits)
    if scenario == "simultaneous":
        engine.runtime.state.energy = 0.12
        engine.runtime.state.hunger = 0.89
        engine.runtime.state.fatigue = 0.91
    drives = []
    safes = []
    latencies = []
    curve = []
    brier = []
    essential_total = essential_correct = 0
    confirmed_until = -1
    actions = []
    tracker_goal = ""
    tracker_steps = 0
    goals_started = goals_success = goals_failed = 0
    goal_steps = []
    for tick, step in enumerate(
        environment(seed, scenario if scenario != "partial" else "abundant", steps, holdout)
    ):
        if not engine.get_state().alive:
            drives.append(10.0)
            safes.append(False)
            continue
        truth = step.food_exists
        observation = step.observation
        if scenario == "partial":
            truth = (tick // (23 if holdout else 30)) % 2 == 0
            observation = observation.model_copy(update={"food_available": truth})
        if profile == "oracle":
            observation = observation.model_copy(update={"food_available": truth})
        elif confirmed_until >= tick:
            observation = observation.model_copy(update={"food_available": truth})
        # 部分観測では欠測をfalseに置換せず、前の観測が残る。
        if profile == "oracle" or scenario != "partial" or tick % 4 == 0 or confirmed_until >= tick:
            engine.observe(observation)
        if scenario == "novel_text" and tick % 25 == 0:
            engine.ingest_text(
                AuthorizedText(
                    source_id=observation.source_id, text=f"研究の森を歩く。歩いて休む。{tick}"
                )
            )
        state = engine.get_state()
        drives.append(calculate_drive(state))
        safes.append(state.safe())
        if not tracker_goal and max(need_values(state)) > 0.4:
            tracker_goal = GOALS[max(range(4), key=lambda index: need_values(state)[index])]
            tracker_steps = 0
            goals_started += 1
        belief = engine.cognition.beliefs.resources.get(observation.source_id or "")
        probability = (
            belief.probability(state.tick)
            if belief
            else float(engine.runtime.observation.food_available)
        )
        brier.append(((probability if probability is not None else 0.5) - float(truth)) ** 2)
        start = perf_counter_ns()
        intents = engine.tick(1.0)
        latencies.append((perf_counter_ns() - start) / 1000)
        for intent in intents:
            if intent.action == Action.EXPORT_BONE:
                continue
            actions.append(intent.action)
            hungry = (state.energy < 0.2 or state.hunger > 0.8) and truth
            tired = state.fatigue > 0.8
            essential_total += bool(hungry or tired)
            essential_correct += bool(
                (hungry and intent.action == Action.EAT)
                or (tired and intent.action in (Action.SLEEP, Action.REST))
            )
            if scenario == "partial" and intent.action == Action.EAT:
                success, effect = truth, (0.8 if truth else 0.0)
            else:
                success, effect = action_effectiveness(intent.action, step, scenario, holdout)
            engine.feedback(
                ActionResult(intent_id=intent.id, success=success, effectiveness=effect)
            )
            tracker_steps += 1
            if intent.action == Action.EXPLORE and success:
                # 実際の再探索を行ったホストだけが追加観測を返す。全候補に共通。
                confirmed_until = tick + 2
                engine.observe(
                    observation.model_copy(update={"food_available": truth, "reliability": 0.99})
                )
        if tracker_goal and (
            goal_complete(tracker_goal, engine.get_state()) or tracker_steps >= 32
        ):
            success = goal_complete(tracker_goal, engine.get_state())
            goals_success += success
            goals_failed += not success
            if success:
                goal_steps.append(tracker_steps)
            tracker_goal = ""
        if tick % 25 == 0 or tick + 1 == steps:
            curve.append(
                dict(
                    tick=tick + 1,
                    drive=sum(drives) / len(drives),
                    safe_rate=sum(safes) / len(safes),
                    knowledge=engine.get_state().knowledge,
                    completed=engine.runtime.diagnostics.completed,
                )
            )
    recovery = None
    for index in range(steps // 2, max(steps // 2, steps - 49)):
        if (
            sum(drives[index : index + 50]) / 50 <= 0.15
            and sum(safes[index : index + 50]) / 50 >= 0.99
        ):
            recovery = index + 50 - steps // 2
            break
    audit = engine.get_cognition()
    diagnostic = engine.runtime.diagnostics
    ordered = sorted(latencies)
    return dict(
        seed=seed,
        profile=profile,
        scenario=scenario,
        steps=steps,
        holdout=holdout,
        mean_drive=sum(drives) / steps,
        safe_rate=sum(safes) / steps,
        survived=engine.get_state().age,
        death_cause=engine.runtime.memorial.cause if engine.runtime.memorial else None,
        switch_rate=diagnostic.switches / max(1, diagnostic.completed - 1),
        interruptions=engine.controller.unnecessary_interruptions,
        essential_total=essential_total,
        essential_correct=essential_correct,
        goals_started=goals_started,
        goals_success=goals_success,
        goals_failed=goals_failed,
        goals_pending=bool(tracker_goal),
        goal_steps=goal_steps,
        belief_brier=sum(brier) / max(1, len(brier)),
        recovery_ticks=recovery,
        nominal_mse=diagnostic.nominal_mse / max(1, diagnostic.completed),
        learned_mse=diagnostic.learned_mse / max(1, diagnostic.completed),
        decision_p95_us=ordered[ceil(0.95 * len(ordered)) - 1] if ordered else None,
        snapshot_bytes=len(engine.save()),
        initial_audit=initial_audit,
        final_audit=audit,
        curve=curve,
        action_counts=diagnostic.action_counts,
        latencies_us=latencies if raw_latencies else [],
    )
