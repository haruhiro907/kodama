"""エージェントには観測のみ、採点器には真値を渡すv0.3評価環境。"""

import sys
from math import ceil
from pathlib import Path
from time import perf_counter_ns

sys.path.append(str(Path(__file__).resolve().parents[1]))
from simulator import CRISIS, NORMAL, action_effectiveness, environment

from kodama import CognitiveEngine, CreatureConfig
from kodama.cognition.goals import GOALS, goal_complete, need_values
from kodama.core.contracts import Action, ActionResult, AuthorizedText, UserInteraction
from kodama.homeostasis.dynamics import calculate_drive, emergency
from kodama.utility.action_selection import completed

SCENARIOS = NORMAL + CRISIS + ("partial", "short_life")
ADDITIONAL = (
    "accurate",
    "gradual_effect",
    "return_effect",
    "preference_shift",
    "serial_instructions",
    "instruction_conflict",
    "capacity_pressure",
    "dual_needs",
    "no_recheck",
)
EXTENDED_SCENARIOS = SCENARIOS + ADDITIONAL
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
V03 = dict(goal_policy=True, belief_policy=True, adaptive_world=True, sleep_replay=True)
EXEC = V03 | dict(executive_policy=True)
PROFILES = {
    "v02": {},
    "v03": V03,
    "oracle": EXEC,
    "E": EXEC,
    "G": EXEC | dict(goal_commitment=True),
    "I": EXEC | dict(intent_arbitration=True, context_grounding=True),
    "C": V03 | dict(change_detection=True),
    "L": EXEC | dict(adaptive_learning=True),
    "M": EXEC | dict(episodic_retrieval=True),
    "P": EXEC | dict(active_perception=True),
    "M-fifo": EXEC | dict(episodic_retrieval=True, memory_strategy="fifo"),
    "GL": EXEC | dict(goal_commitment=True, adaptive_learning=True),
    "GLC": EXEC | dict(goal_commitment=True, adaptive_learning=True, change_detection=True),
    "GL-simple": EXEC
    | dict(
        goal_commitment=True,
        adaptive_learning=True,
        belief_policy=False,
        sleep_replay=False,
        use_world_model=False,
    ),
    "G-simple": EXEC
    | dict(goal_commitment=True, belief_policy=False, sleep_replay=False, use_world_model=False),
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
    if scenario == "capacity_pressure":
        values["genome"]["memory_capacity"] = 32
    engine = CognitiveEngine.create_research(CreatureConfig.model_validate(values))
    initial_audit = engine.get_cognition()
    initial_executive = engine.get_executive()
    assert initial_audit["life"]["experience_events"] == 0 and not any(engine.learner.visits)
    if scenario == "simultaneous":
        engine.runtime.state.energy = 0.12
        engine.runtime.state.hunger = 0.89
        engine.runtime.state.fatigue = 0.91
    if scenario == "dual_needs":
        engine.runtime.state.energy = 0.25
        engine.runtime.state.hunger = 0.75
        engine.runtime.state.fatigue = 0.7
    segments = segments_completed = 0
    segment_action = None
    segment_events = []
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
        environment(
            seed,
            "abundant" if scenario in ADDITIONAL or scenario == "partial" else scenario,
            steps,
            holdout,
        )
    ):
        if not engine.get_state().alive:
            drives.append(10.0)
            safes.append(False)
            continue
        truth = step.food_exists
        observation = step.observation
        if scenario in ("partial", "no_recheck"):
            truth = (tick // (23 if holdout else 30)) % 2 == 0
            observation = observation.model_copy(update={"food_available": truth})
        if scenario == "accurate":
            observation = observation.model_copy(update={"reliability": 0.99})
        if (
            scenario in ("serial_instructions", "instruction_conflict", "preference_shift")
            and tick % 16 == 0
        ):
            cue_index = (tick // 16) % 4
            engine.interact(
                UserInteraction(text=["zunaka", "memori", "talupo", "nosira"][cue_index], care=0.8)
            )
        if scenario == "instruction_conflict" and tick % 80 == 40:
            engine.runtime.state.fatigue = 0.94
        if scenario == "capacity_pressure" and tick % 2 == 0:
            text = " ".join(
                "".join(chr(0x4E00 + (tick * 40 + j * 5 + k) % 15000) for k in range(5))
                for j in range(8)
            )
            engine.ingest_text(AuthorizedText(source_id=observation.source_id, text=text * 3))
        if profile == "oracle":
            observation = observation.model_copy(update={"food_available": truth})
        elif confirmed_until >= tick:
            observation = observation.model_copy(update={"food_available": truth})
        # 部分観測では欠測をfalseに置換せず、前の観測が残る。
        if (
            profile == "oracle"
            or scenario not in ("partial", "no_recheck")
            or tick % 4 == 0
            or confirmed_until >= tick
        ):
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
            decision_state = engine.get_state()
            if segment_action != intent.action:
                if segment_action is not None:
                    done = completed(segment_action, decision_state)
                    segments_completed += done
                    segment_events.append(
                        dict(
                            tick=tick,
                            previous=segment_action,
                            chosen=intent.action,
                            completed=done,
                            urgent=emergency(decision_state),
                            goal=engine.get_executive()["trace"]["goal"],
                            reason=engine.controller.reason,
                        )
                    )
                segments += 1
                segment_action = intent.action
            actions.append(intent.action)
            hungry = (state.energy < 0.2 or state.hunger > 0.8) and truth
            tired = state.fatigue > 0.8
            essential_total += bool(hungry or tired)
            essential_correct += bool(
                (hungry and intent.action == Action.EAT)
                or (tired and intent.action in (Action.SLEEP, Action.REST))
            )
            if scenario in ("partial", "no_recheck") and intent.action == Action.EAT:
                success, effect = truth, (0.8 if truth else 0.0)
            else:
                success, effect = action_effectiveness(intent.action, step, scenario, holdout)
            if scenario in ("gradual_effect", "return_effect"):
                effect *= (
                    (1 - 0.6 * tick / max(1, steps - 1))
                    if scenario == "gradual_effect"
                    else (0.4 if steps // 3 <= tick < 2 * steps // 3 else 1)
                )
            engine.feedback(
                ActionResult(intent_id=intent.id, success=success, effectiveness=effect)
            )
            if scenario in ("serial_instructions", "instruction_conflict", "preference_shift"):
                target_action = [Action.EAT, Action.SLEEP, Action.PLAY, Action.APPROACH][
                    ((tick // 16) % 4)
                    if scenario != "preference_shift"
                    else (2 if tick < steps // 2 else 3)
                ]
                engine.interact(
                    UserInteraction(approval=1.0 if intent.action == target_action else -0.2)
                )
            tracker_steps += 1
            if intent.action == Action.EXPLORE and success and scenario != "no_recheck":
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
        if tick % 25 == 0 or tick + 1 in (1, 4, 16, 64, 256, 1024, 4096) or tick + 1 == steps:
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
        initial_executive=initial_executive,
        action_segments=segments,
        completed_segments=segments_completed
        + bool(segment_action and completed(segment_action, engine.get_state())),
        segment_events=segment_events,
        final_audit=audit,
        executive=engine.get_executive(),
        curve=curve,
        action_counts=diagnostic.action_counts,
        latencies_us=latencies if raw_latencies else [],
    )
