"""旧7方式を未使用seedで再測定する補助評価。選定後の再調整に使わない。"""

from common import freeze, save
from memory_eval import STRATEGIES, trial, vocabulary


def main():
    source = freeze(True)
    rows, words = [], []
    for seed in range(38000, 38010):
        rows.extend(trial(seed, strategy) for strategy in STRATEGIES)
        words.append(vocabulary(seed))
    save(
        "supplemental-existing-memory",
        rows,
        source,
        vocabulary=words,
        note="Exploratory supplemental check registered after primary finals, before execution; new seeds38000-38009; v04 evaluator unchanged; no selection or defaults changed.",
    )


if __name__ == "__main__":
    main()
