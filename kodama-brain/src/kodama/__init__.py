"""KODAMA Cognitive Engine。Python本番実装、外部LLM・OS操作なし。"""

from kodama.config import CreatureConfig, Genome
from kodama.engine import CognitiveEngine

__version__ = "0.2.0"
__all__ = ["CognitiveEngine", "CreatureConfig", "Genome"]
