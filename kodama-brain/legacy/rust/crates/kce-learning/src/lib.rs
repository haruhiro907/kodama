//! Bounded CPU-only online learners. All weights are zero at birth.
use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
pub const FEATURES: usize = 10;
pub const ACTIONS: usize = 14;
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "snake_case")]
pub enum Algorithm {
    Fixed,
    Bandit,
    QLearning,
    Sarsa,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Learner {
    pub algorithm: Algorithm,
    pub weights: Vec<[f64; FEATURES]>,
    pub visits: Vec<u64>,
    pub rate: f64,
}
impl Learner {
    pub fn new(algorithm: Algorithm, rate: f64) -> Self {
        Self {
            algorithm,
            weights: vec![[0.; FEATURES]; ACTIONS],
            visits: vec![0; ACTIONS],
            rate,
        }
    }
    pub fn value(&self, a: usize, x: &[f64; FEATURES]) -> f64 {
        self.weights[a]
            .iter()
            .zip(x)
            .map(|(w, x)| w * x)
            .sum::<f64>()
            .clamp(-2., 2.)
    }
    pub fn update(&mut self, a: usize, x: &[f64; FEATURES], reward: f64, bootstrap: f64) {
        if self.algorithm == Algorithm::Fixed {
            return;
        }
        let target = reward.clamp(-1., 1.)
            + if self.algorithm == Algorithm::Bandit {
                0.
            } else {
                0.9 * bootstrap
            };
        let error = (target - self.value(a, x)).clamp(-2., 2.);
        let norm = x.iter().map(|v| v * v).sum::<f64>().max(1.);
        for (w, v) in self.weights[a].iter_mut().zip(x) {
            *w = (*w + self.rate * error * v / norm).clamp(-3., 3.);
        }
        self.visits[a] += 1;
    }
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WorldModel {
    pub count: Vec<u64>,
    pub mean: Vec<[f64; 7]>,
    pub m2: Vec<[f64; 7]>,
}
impl Default for WorldModel {
    fn default() -> Self {
        Self {
            count: vec![0; ACTIONS],
            mean: vec![[0.; 7]; ACTIONS],
            m2: vec![[0.; 7]; ACTIONS],
        }
    }
}
impl WorldModel {
    pub fn observe(&mut self, a: usize, residual: [f64; 7]) {
        self.count[a] += 1;
        let n = self.count[a] as f64;
        for (i, r) in residual.iter().enumerate() {
            let d = r - self.mean[a][i];
            self.mean[a][i] += d / n;
            self.m2[a][i] += d * (r - self.mean[a][i]);
        }
    }
    pub fn correction(&self, a: usize) -> ([f64; 7], f64) {
        let n = self.count[a] as f64;
        let shrink = n / (n + 8.);
        let mut v = self.mean[a];
        for x in &mut v {
            *x *= shrink;
        }
        let u = if n > 1. {
            (self.m2[a].iter().sum::<f64>() / (7. * (n - 1.))).sqrt() + 0.1 / (n + 1.).sqrt()
        } else {
            0.2
        };
        (v, u)
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn experience_changes_preference_without_pretraining() {
        let x = [1.; FEATURES];
        let mut l = Learner::new(Algorithm::Bandit, 0.2);
        assert_eq!(l.value(0, &x), 0.);
        for _ in 0..100 {
            l.update(0, &x, 0.8, 0.);
            l.update(1, &x, -0.8, 0.);
        }
        assert!(l.value(0, &x) > 0.7);
        assert!(l.value(1, &x) < -0.7);
    }
    #[test]
    fn q_and_sarsa_use_bootstrap_but_bandit_does_not() {
        let x = [1.; FEATURES];
        let mut b = Learner::new(Algorithm::Bandit, 0.1);
        let mut q = Learner::new(Algorithm::QLearning, 0.1);
        let mut s = Learner::new(Algorithm::Sarsa, 0.1);
        b.update(0, &x, 0., 1.);
        q.update(0, &x, 0., 1.);
        s.update(0, &x, 0., 0.5);
        assert_eq!(b.value(0, &x), 0.);
        assert!(q.value(0, &x) > s.value(0, &x));
        assert!(s.value(0, &x) > 0.);
    }
    #[test]
    fn residual_model_reduces_prediction_error() {
        let mut w = WorldModel::default();
        assert_eq!(w.correction(0).0, [0.; 7]);
        for _ in 0..100 {
            w.observe(0, [-0.1; 7]);
        }
        let (delta, u) = w.correction(0);
        assert!(delta[0] < -0.09);
        assert!(u < 0.02);
    }
}
