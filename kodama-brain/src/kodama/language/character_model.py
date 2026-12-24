"""コールドスタートの文字統計。語彙候補・共起は意味や事実ではない。"""

from collections.abc import Callable
from dataclasses import dataclass, field
from math import log2
from typing import Any

UNICODE_SCALARS = 0x110000 - 0x800


@dataclass
class CharacterModel:
    order: int = 4
    mode: str = "legacy"
    replacement: bool = False
    contexts: dict[str, dict[str, int]] = field(default_factory=dict)
    candidates: dict[str, int] = field(default_factory=dict)
    edges: dict[str, int] = field(default_factory=dict)
    approved: set[str] = field(default_factory=set)
    trained_chars: int = 0

    def probability(self, history: str, character: str, unigram: bool = False) -> float:
        if self.mode == "ppm" and not unigram:
            distribution = self._ppm_distribution(history)
            return distribution.get(character, distribution.get("\ud800", 1 / UNICODE_SCALARS))
        probability = 1 / UNICODE_SCALARS
        for length in range(1 if unigram else min(self.order, len(history)) + 1):
            context = history[-length:] if length else ""
            counts = self.contexts.get(context)
            if counts:
                probability = (counts.get(character, 0) + 2 * probability) / (
                    sum(counts.values()) + 2.0
                )
        return probability

    def _ppm_distribution(self, history: str) -> dict[str, float]:
        """PPM-C escape + exclusion。未出文字にもUnicode一様事前質量を残す。"""
        alphabet = set(self.contexts.get("", {}))
        distribution = {character: 1 / UNICODE_SCALARS for character in alphabet}
        unseen = 1 / UNICODE_SCALARS
        for length in range(min(self.order, len(history)) + 1):
            context = history[-length:] if length else ""
            counts = self.contexts.get(context, {})
            if not counts:
                continue
            total = sum(counts.values())
            distinct = len(counts)
            denominator = total + distinct
            lower_unseen_mass = max(
                1e-15, 1 - sum(distribution.get(character, unseen) for character in counts)
            )
            escape = distinct / denominator
            distribution = {
                character: (
                    counts[character] / denominator
                    if character in counts
                    else escape * probability / lower_unseen_mass
                )
                for character, probability in distribution.items()
            }
            unseen = escape * unseen / lower_unseen_mass
        distribution["\ud800"] = unseen  # Unicode scalarに含まれない内部の未出文字bucket。
        return distribution

    def cross_entropy(self, text: str, unigram: bool = False) -> float | None:
        if not text:
            return None
        return sum(
            -log2(
                max(
                    self.probability(text[max(0, index - self.order) : index], character, unigram),
                    1e-300,
                )
            )
            for index, character in enumerate(text)
        ) / len(text)

    def ingest(self, text: str, approved: list[str]) -> float:
        characters = text[:8192]
        previous_candidates = len(self.candidates)
        transition_count = sum(len(counts) for counts in self.contexts.values())
        for index, character in enumerate(characters):
            for length in range(min(self.order, index) + 1):
                context = characters[index - length : index]
                if context in self.contexts or len(self.contexts) < 4096:
                    counts = self.contexts.setdefault(context, {})
                    if character in counts or (len(counts) < 256 and transition_count < 32768):
                        if character not in counts:
                            transition_count += 1
                        counts[character] = counts.get(character, 0) + 1
            for length in range(2, min(5, len(characters) - index) + 1):
                token = characters[index : index + length]
                if not token.isspace() and (
                    token in self.candidates or len(self.candidates) < 2048
                ):
                    self.candidates[token] = self.candidates.get(token, 0) + 1
        self.trained_chars += len(characters)
        for term in approved:
            if 2 <= len(term) <= 32 and term in text and len(self.approved) < 256:
                self.approved.add(term)
        words = sorted(
            (
                (word, count)
                for word, count in self.candidates.items()
                if count >= 3 and word in text
            ),
            key=lambda item: (-item[1], item[0]),
        )[:24]
        for index, (first, _) in enumerate(words):
            for second, _ in words[index + 1 :]:
                edge = "\x1f".join(sorted((first, second)))
                if edge in self.edges or len(self.edges) < 4096:
                    self.edges[edge] = self.edges.get(edge, 0) + 1
        novelty = max(0, len(self.candidates) - previous_candidates) / max(1, len(characters))
        if self.replacement and len(self.candidates) >= 2048:
            # 語彙枠の一部を空ける。公開許可語は優先保持し、古い候補の固定化を避ける。
            removable = sorted(
                (word for word in self.candidates if word not in self.approved),
                key=lambda word: (self.candidates[word], word),
            )[:256]
            for word in removable:
                del self.candidates[word]
        return novelty

    def vocabulary(self) -> dict[str, int]:
        return {word: count for word, count in sorted(self.candidates.items()) if count >= 3}

    def related(self, word: str) -> list[tuple[str, int]]:
        neighbors = []
        for edge, count in self.edges.items():
            first, second = edge.split("\x1f", 1)
            if first == word:
                neighbors.append((second, count))
            elif second == word:
                neighbors.append((first, count))
        return sorted(neighbors, key=lambda item: (-item[1], item[0]))[:16]

    def generate(self, max_chars: int, random: Callable[[], float]) -> str:
        alphabet = sorted(self.contexts.get("", {}))
        if not alphabet:
            return ""
        output = ""
        for _ in range(min(max_chars, 512)):
            probabilities = [
                self.probability(output[-self.order :], character) for character in alphabet
            ]
            threshold = random() * sum(probabilities)
            chosen = alphabet[-1]
            for character, probability in zip(alphabet, probabilities, strict=True):
                threshold -= probability
                if threshold <= 0:
                    chosen = character
                    break
            output += chosen
        return output

    def safe_export(self) -> dict[str, Any]:
        vocabulary = {
            word: count for word, count in self.vocabulary().items() if word in self.approved
        }
        edges = {
            edge: count
            for edge, count in sorted(self.edges.items())
            if all(word in vocabulary for word in edge.split("\x1f", 1))
        }
        return dict(
            format="kce.bone",
            version=1,
            relation_kind="cooccurrence_not_fact",
            vocabulary=vocabulary,
            edges=edges,
        )
