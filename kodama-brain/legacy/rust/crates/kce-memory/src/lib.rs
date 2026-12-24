use serde::{Deserialize, Serialize};
use std::collections::VecDeque;
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Episode {
    pub tick: u64,
    pub action: usize,
    pub reward: f64,
    pub novelty: f64,
    pub count: u32,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Memory {
    pub capacity: usize,
    pub sensory: VecDeque<String>,
    pub working: Option<usize>,
    pub episodes: VecDeque<Episode>,
    pub discarded: u64,
}
impl Memory {
    pub fn new(capacity: usize) -> Self {
        Self {
            capacity,
            sensory: VecDeque::new(),
            working: None,
            episodes: VecDeque::new(),
            discarded: 0,
        }
    }
    pub fn sense(&mut self, s: String) {
        self.sensory.push_back(s.chars().take(128).collect());
        while self.sensory.len() > 8 {
            self.sensory.pop_front();
        }
    }
    pub fn remember(&mut self, e: Episode) {
        self.episodes.push_back(e);
        self.consolidate(false);
    }
    pub fn consolidate(&mut self, sleep: bool) {
        if sleep {
            let mut merged: VecDeque<Episode> = VecDeque::new();
            for e in self.episodes.drain(..) {
                if let Some(last) = merged.back_mut() {
                    if last.action == e.action && (last.reward - e.reward).abs() < 0.02 {
                        last.reward = (last.reward * last.count as f64 + e.reward * e.count as f64)
                            / (last.count + e.count) as f64;
                        last.count += e.count;
                        last.tick = e.tick;
                        self.discarded += 1;
                        continue;
                    }
                }
                merged.push_back(e);
            }
            self.episodes = merged;
        }
        while self.episodes.len() > self.capacity {
            let now = self.episodes.back().map_or(0, |e| e.tick);
            let i = self
                .episodes
                .iter()
                .enumerate()
                .min_by(|(_, a), (_, b)| {
                    let score = |e: &Episode| {
                        e.reward.abs()
                            + e.novelty
                            + 0.1 * (e.count as f64).ln_1p()
                            + 1. / (1. + now.saturating_sub(e.tick) as f64)
                    };
                    score(a).total_cmp(&score(b))
                })
                .map(|(i, _)| i)
                .unwrap();
            self.episodes.remove(i);
            self.discarded += 1;
        }
    }
    pub fn load(&self) -> f64 {
        self.episodes.len() as f64 / self.capacity as f64
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn capacity_and_salience() {
        let mut m = Memory::new(3);
        m.remember(Episode {
            tick: 0,
            action: 0,
            reward: 1.,
            novelty: 1.,
            count: 1,
        });
        for tick in 1..20 {
            m.remember(Episode {
                tick,
                action: 1,
                reward: 0.,
                novelty: 0.,
                count: 1,
            });
        }
        assert_eq!(m.episodes.len(), 3);
        assert!(m.episodes.iter().any(|e| e.reward == 1.));
        m.consolidate(true);
        assert!(m.episodes.len() <= 3);
        assert!(m.discarded > 0);
    }
}
