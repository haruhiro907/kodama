"""有限容量の保持と変化追従を別の関連課題で測る。意味理解とは扱わない。"""

import argparse
from collections import OrderedDict

from common import freeze, save

from kodama.core.random import RandomStream


def trial(seed, strategy):
    random = RandomStream.seeded(seed + 800000)
    memory = OrderedDict()
    long_term = {}
    correct = 0
    post_change = []
    for tick in range(2048):
        context = int(random.unit() * (8 if random.unit() < 0.8 else 128))
        target = (context + seed) % 2
        if tick >= 1024 and context < 4:
            target = 1 - target
        record = memory.get(context, long_term.get(context))
        values = list(record[0]) if record else [0.0, 0.0]
        if strategy == "time_decay" and record:
            values = [v * 0.98 ** (tick - record[1]) for v in values]
        guessed = int(values[1] > values[0])
        correct += guessed == target
        if tick >= 1024:
            post_change.append(guessed == target)
        action = int(random.unit() * 2)
        reward = 1.0 if action == target else -1.0
        rate = 0.2
        if strategy == "retention_bandit":
            values = [v * 0.95 for v in values]
        if strategy == "adaptive_forget" and abs(reward - values[action]) > 1.2:
            values = [v * 0.25 for v in values]
            rate = 0.5
        values[action] += rate * (reward - values[action])
        if context not in memory and len(memory) >= (8 if strategy == "short_long" else 16):
            key, removed = memory.popitem(last=False)
            if strategy == "short_long":
                if key not in long_term and len(long_term) >= 8:
                    del long_term[next(iter(long_term))]
                long_term[key] = removed
        memory[context] = (values, tick)
        if strategy in ["lru", "time_decay", "adaptive_forget"]:
            memory.move_to_end(context)
        if strategy == "sleep" and tick % 32 == 31:
            # 同じ容量のまま、最近参照された経験を前方へまとめる。
            memory = OrderedDict(sorted(memory.items(), key=lambda x: x[1][1]))
    recovery = next(
        (i + 64 for i in range(len(post_change) - 63) if sum(post_change[i : i + 64]) / 64 >= 0.75),
        None,
    )
    return dict(
        seed=seed,
        strategy=strategy,
        accuracy=correct / 2048,
        post_change_accuracy=sum(post_change) / len(post_change),
        recovery=recovery,
        records=len(memory) + len(long_term),
        capacity=16,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    source = freeze(args.final)
    rows = [
        trial(seed, strategy)
        for seed in (range(34000, 34010) if args.final else range(20300, 20305))
        for strategy in [
            "fifo",
            "lru",
            "time_decay",
            "retention_bandit",
            "short_long",
            "sleep",
            "adaptive_forget",
        ]
    ]
    save(
        args.name,
        rows,
        source,
        final=args.final,
        note="External balanced action/outcome stream. 128 contexts, hot8, capacity16. Common recovery goal: 64-step rolling accuracy >=75%. No mechanism promoted by this proxy alone.",
    )


if __name__ == "__main__":
    main()
