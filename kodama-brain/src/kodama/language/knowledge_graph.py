"""共起からPPMIを算出する。グラフは関連度であり事実知識ではない。"""

from math import log2


def positive_pmi(edges: dict[str, int]) -> dict[tuple[str, str], float]:
    """PPMI(i,j)=max(0,log2(Cij ΣC / (Ci Cj)))。無向辺を対称行列とみなす。"""
    marginal: dict[str, int] = {}
    for edge, count in edges.items():
        first, second = edge.split("\x1f", 1)
        marginal[first] = marginal.get(first, 0) + count
        marginal[second] = marginal.get(second, 0) + count
    total = sum(marginal.values())
    if not total:
        return {}
    result = {}
    for edge, count in edges.items():
        first, second = edge.split("\x1f", 1)
        result[first, second] = max(0.0, log2(count * total / (marginal[first] * marginal[second])))
    return result


def segment_by_frequency(text: str, frequencies: dict[str, int]) -> list[str]:
    """学習候補の頻度を使う最短経路分割。手動の日本語辞書は用いない。"""
    if not text:
        return []
    total = max(1, sum(frequencies.values()))
    costs = [float("inf")] * (len(text) + 1)
    costs[0] = 0.0
    previous = [0] * (len(text) + 1)
    for end in range(1, len(text) + 1):
        for length in range(1, min(5, end) + 1):
            token = text[end - length : end]
            if length > 1 and token not in frequencies:
                continue
            cost = (
                costs[end - length]
                - log2((frequencies.get(token, 0) + 1) / (total + len(frequencies) + 1))
                + 0.5
            )
            if cost < costs[end]:
                costs[end] = cost
                previous[end] = end - length
    tokens = []
    position = len(text)
    while position:
        start = previous[position]
        tokens.append(text[start:position])
        position = start
    return tokens[::-1]
