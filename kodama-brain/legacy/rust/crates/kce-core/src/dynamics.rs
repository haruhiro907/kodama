use crate::{Action, CreatureState, Drive};
pub fn drive(s: &CreatureState, kind: Drive) -> f64 {
    let targets = [0.85, 0.15, 0.15, 0.25, 0.2, 0.1, 1.];
    let weights = [2.5, 2., 2., 0.3, 0.3, 0.7, 3.];
    let base: f64 = s
        .vector()
        .iter()
        .zip(targets)
        .zip(weights)
        .map(|((v, t), w)| {
            let d = (v - t).abs();
            w * match kind {
                Drive::Nonlinear => d * d * d,
                _ => d * d,
            }
        })
        .sum();
    if kind == Drive::Urgent {
        base + 6.
            * ((0.25 - s.energy).max(0.).powi(2)
                + (s.hunger - 0.75).max(0.).powi(2)
                + (s.fatigue - 0.75).max(0.).powi(2))
    } else {
        base
    }
}
pub fn metabolism(s: &mut CreatureState, dt: f64, rate: f64) {
    let dt = dt * rate;
    s.energy -= 0.018 * dt;
    s.hunger += 0.024 * dt;
    s.fatigue += 0.018 * dt;
    s.boredom += 0.018 * dt;
    s.loneliness += 0.008 * dt;
    s.stress = (s.stress - 0.005 * dt).max(0.);
    if s.energy < 0.1 || s.hunger > 0.92 || s.fatigue > 0.95 {
        s.health -= 0.035 * dt;
    } else {
        s.health += 0.006 * dt;
    }
    s.set_vector(s.vector());
}
pub fn effect(s: &mut CreatureState, a: Action, amount: f64) {
    let d = match a {
        Action::Eat => [0.30, -0.42, 0.01, -0.02, 0., -0.02, 0.01],
        Action::Sleep => [0.12, 0., -0.35, 0.03, 0.01, -0.12, 0.04],
        Action::Rest | Action::ReturnNest => [0.10, 0., -0.15, 0.02, 0., -0.08, 0.02],
        Action::Play => [-0.06, 0.02, 0.08, -0.40, -0.03, -0.08, 0.],
        Action::Explore => [-0.05, 0.02, 0.06, -0.22, 0., -0.01, 0.],
        Action::Approach => [-0.02, 0., 0.01, -0.10, -0.40, -0.06, 0.],
        Action::Flee => [-0.04, 0.01, 0.05, 0., 0.03, -0.08, 0.],
        Action::Report => [-0.03, 0., 0.03, 0., 0., -0.04, 0.],
        Action::Move => [-0.03, 0.01, 0.03, -0.10, 0., 0., 0.],
        _ => [-0.01, 0., 0.01, -0.04, 0., 0., 0.],
    };
    let mut v = s.vector();
    for (i, x) in v.iter_mut().enumerate() {
        *x += d[i] * amount;
    }
    s.set_vector(v);
}
pub fn predict(s: &CreatureState, a: Action) -> CreatureState {
    let mut s = s.clone();
    effect(&mut s, a, 1.);
    s
}
