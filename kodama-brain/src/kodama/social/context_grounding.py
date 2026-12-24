"""文字列・文脈・行動・結果の有限な連想記憶。意味辞書は持たない。"""

from dataclasses import dataclass, field
from math import log, sqrt

from kodama.core.contracts import CreatureState


def physiological_context(state: CreatureState) -> str:
    return f"{int(state.hunger > 0.5)}:{int(state.fatigue > 0.5)}"


def character_grams(text: str) -> set[str]:
    return {text[index : index + 2] for index in range(max(1, len(text) - 1))}


@dataclass
class Association:
    evidence: list[float] = field(default_factory=lambda: [0.0] * 14)
    visits: list[int] = field(default_factory=lambda: [0] * 14)
    outcomes: list[list[float]] = field(default_factory=lambda: [[0.0] * 7 for _ in range(14)])
    concepts: dict[str, int] = field(default_factory=dict)


@dataclass
class GroundedExecution:
    cue: str
    context: str
    action: int
    outcome: list[float]
    concept: int | None
    tick: int


@dataclass
class ContextGrounding:
    associations: dict[str, Association] = field(default_factory=dict)
    cue: str = ""
    pending_cue: str = ""
    executed: GroundedExecution | None = None
    updates: int = 0
    rejected_feedback: int = 0

    def instruction(self, text: str) -> None:
        self.cue = text[:64]
        self.pending_cue = self.cue

    def executed_action(
        self, action: int, before: CreatureState, after: CreatureState, concept: int | None
    ) -> None:
        # 未評価の古い行動に後続の無関係な評価を付けない。
        self.executed = None
        if self.pending_cue:
            self.executed = GroundedExecution(
                self.pending_cue,
                physiological_context(before),
                action,
                [a - b for a, b in zip(after.vector(), before.vector(), strict=True)],
                concept,
                after.tick,
            )
            self.pending_cue = ""

    def evaluate(self, approval: float, state: CreatureState) -> bool:
        execution = self.executed
        self.executed = None
        if execution is None or state.tick - execution.tick > 8:
            self.rejected_feedback += 1
            return False
        key = execution.context + "\x1f" + execution.cue
        if key not in self.associations and len(self.associations) >= 128:
            # 強い既知関連は保持し、最小経験量の関連から置換する。
            weakest = min(self.associations, key=lambda key: sum(self.associations[key].visits))
            del self.associations[weakest]
        record = self.associations.setdefault(key, Association())
        action = execution.action
        # 有界なEMAで連打と誤った単発評価の影響を制限し、反転を訂正可能にする。
        record.evidence[action] += 0.2 * (approval - record.evidence[action])
        record.visits[action] += 1
        count = record.visits[action]
        record.outcomes[action] = [
            old + (new - old) / count
            for old, new in zip(record.outcomes[action], execution.outcome, strict=True)
        ]
        if execution.concept is not None:
            name = str(execution.concept)
            record.concepts[name] = record.concepts.get(name, 0) + 1
            if len(record.concepts) > 32:
                del record.concepts[min(record.concepts, key=lambda key: record.concepts[key])]
        self.updates += 1
        return True

    def infer(self, text: str, state: CreatureState) -> tuple[list[float], float, float]:
        context = physiological_context(state)
        query = character_grams(text)
        combined = [0.0] * 14
        weight_total = 0.0
        for key, record in self.associations.items():
            known_context, known_text = key.split("\x1f", 1)
            grams = character_grams(known_text)
            similarity = (
                1.0 if text == known_text else len(query & grams) / max(1, len(query | grams))
            )
            if similarity < 0.4:
                continue
            context_weight = 1.0 if known_context == context else 0.1
            evidence = sum(record.visits)
            weight = similarity * context_weight * evidence / (evidence + 3)
            weight_total += weight
            for action, value in enumerate(record.evidence):
                confidence = record.visits[action] / (record.visits[action] + 2)
                combined[action] += weight * confidence * value
        if weight_total:
            combined = [value / weight_total for value in combined]
        positive = [max(0.0, value) for value in combined]
        total = sum(positive)
        entropy = (
            -sum(value / total * log(value / total) for value in positive if value > 0)
            if total
            else log(14)
        )
        confidence = (weight_total / (weight_total + 1)) * (1 - entropy / log(14)) if total else 0.0
        return combined, confidence, entropy

    def uncertainty(self, text: str, state: CreatureState) -> float:
        values, confidence, _ = self.infer(text, state)
        return 1 - confidence if any(values) else 1.0

    def outcome_confidence(self, text: str, state: CreatureState) -> float:
        """経験数に基づく関連の信頼度。確率校正された意味確信度ではない。"""
        _, confidence, _ = self.infer(text, state)
        return sqrt(max(0.0, confidence))
