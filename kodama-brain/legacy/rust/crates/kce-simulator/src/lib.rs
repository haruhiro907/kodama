use kce_core::*;
use serde::{Deserialize, Serialize};
use std::time::Instant;
#[derive(Debug, Clone, Copy, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Scenario {
    Abundant,
    Scarce,
    MovingFood,
    Caring,
    Quiet,
    NovelText,
    Anomaly,
    ShortLife,
}
pub const SCENARIOS: [Scenario; 8] = [
    Scenario::Abundant,
    Scenario::Scarce,
    Scenario::MovingFood,
    Scenario::Caring,
    Scenario::Quiet,
    Scenario::NovelText,
    Scenario::Anomaly,
    Scenario::ShortLife,
];
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Curve {
    pub tick: usize,
    pub safe_rate: f64,
    pub reward: f64,
    pub mean_drive: f64,
    pub health: f64,
    pub knowledge: u64,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Trial {
    pub model: String,
    pub drive: String,
    pub seed: u64,
    pub scenario: Scenario,
    pub steps: usize,
    pub survived: usize,
    pub death_cause: Option<String>,
    pub safe_rate: f64,
    pub mean_drive: f64,
    pub essential_correct: u64,
    pub essential_total: u64,
    pub essential_accuracy: Option<f64>,
    pub reward: f64,
    pub nominal_mse: Option<f64>,
    pub learned_mse: Option<f64>,
    pub diversity: usize,
    pub switch_rate: f64,
    pub decision_p95_us: f64,
    pub decision_samples: usize,
    pub snapshot_bytes: usize,
    pub curve: Vec<Curve>,
}
pub fn trial(mut config: CreatureConfig, scenario: Scenario, steps: usize) -> Trial {
    let seed = config.seed;
    let holdout = seed >= 100;
    let model = format!("{:?}/{:?}", config.model, config.algorithm);
    let drive = format!("{:?}", config.drive);
    config
        .readable_ids
        .extend(["food_a".into(), "food_b".into()]);
    config.nest_ids.insert("nest".into());
    if matches!(scenario, Scenario::ShortLife) {
        config.genome.lifespan = 80.;
    }
    let mut e = Engine::initialize(config).unwrap();
    let mut env = Random::new(seed.wrapping_add(10_000));
    let mut safe = 0;
    let mut survival = steps;
    let mut essential_total = 0;
    let mut essential_correct = 0;
    let mut latency = Vec::new();
    let mut curve = Vec::new();
    let mut reward = 0.;
    let mut drive_sum = 0.;
    for t in 0..steps {
        let food_r = env.unit();
        let effect_r = env.unit();
        let event_r = env.unit();
        let food = food_r
            > if matches!(scenario, Scenario::Scarce) {
                if holdout {
                    0.70
                } else {
                    0.62
                }
            } else if holdout {
                0.08
            } else {
                0.04
            };
        let user = matches!(scenario, Scenario::Caring)
            || (!matches!(scenario, Scenario::Quiet) && t % 10 == 0);
        let source = if matches!(scenario, Scenario::MovingFood)
            && t / if holdout { 45 } else { 60 } % 2 == 1
        {
            "food_b"
        } else {
            "food_a"
        };
        let alert = matches!(scenario, Scenario::Anomaly) && t % 70 == 35;
        if !e.get_state().alive {
            drive_sum += 10.;
            if t % 25 == 0 {
                curve.push(Curve {
                    tick: t + 1,
                    safe_rate: safe as f64 / (t + 1) as f64,
                    reward,
                    mean_drive: drive_sum / (t + 1) as f64,
                    health: 0.,
                    knowledge: e.get_state().knowledge,
                });
            }
            continue;
        }
        e.observe(Observation {
            source_id: Some(source.into()),
            food_available: food,
            user_present: user,
            file_changes: if alert { 80. } else { 4. + event_r * 4. },
            resource_load: 0.2,
            security_warning: false,
        })
        .unwrap();
        if matches!(scenario, Scenario::Caring) && t % if holdout { 11 } else { 8 } == 0 {
            e.interact(UserInteraction {
                text: String::new(),
                approval: 0.7,
                care: 0.8,
            })
            .unwrap();
        }
        if matches!(scenario, Scenario::NovelText) && t % 20 == 0 {
            e.ingest_text(AuthorizedText {
                source_id: source.into(),
                text: format!("森のこだまは休む。木の葉がゆれる。new pattern {t}"),
                export_approved_terms: vec![],
            })
            .unwrap();
        }
        let before = e.get_state();
        drive_sum += dynamics::drive(&before, Drive::Quadratic);
        if before.safe() {
            safe += 1;
        }
        let start = Instant::now();
        let intents = e.tick(1.).unwrap();
        latency.push(start.elapsed().as_secs_f64() * 1e6);
        if !e.get_state().alive {
            drive_sum += 10.;
            survival = t + 1;
        }
        for intent in intents {
            if intent.action == Action::ExportBone {
                continue;
            }
            let need_food = (before.energy < 0.2 || before.hunger > 0.8) && food;
            let need_sleep = before.fatigue > 0.8;
            if need_food || need_sleep {
                essential_total += 1;
                if (need_food && intent.action == Action::Eat)
                    || (need_sleep && matches!(intent.action, Action::Sleep | Action::Rest))
                {
                    essential_correct += 1;
                }
            }
            let efficiency = match intent.action {
                Action::Eat => {
                    if matches!(scenario, Scenario::MovingFood) && source == "food_b" {
                        0.55
                    } else {
                        0.7 + 0.3 * effect_r
                    }
                }
                Action::Play => 0.65 + 0.35 * effect_r,
                Action::Sleep => {
                    if holdout {
                        0.75 + 0.25 * effect_r
                    } else {
                        0.85 + 0.15 * effect_r
                    }
                }
                _ => 1.,
            };
            e.feedback(ActionResult {
                intent_id: intent.id,
                success: true,
                effectiveness: efficiency,
            })
            .unwrap();
        }
        reward += dynamics::drive(&before, Drive::Quadratic)
            - dynamics::drive(&e.get_state(), Drive::Quadratic);
        if t % 25 == 0 || t + 1 == steps {
            let s = e.get_state();
            curve.push(Curve {
                tick: t + 1,
                safe_rate: safe as f64 / (t + 1) as f64,
                reward,
                mean_drive: drive_sum / (t + 1) as f64,
                health: s.health,
                knowledge: s.knowledge,
            });
        }
    }
    let d = e.diagnostics();
    latency.sort_by(f64::total_cmp);
    let p95 = latency
        .get(((latency.len() as f64 * 0.95).ceil() as usize).saturating_sub(1))
        .copied()
        .unwrap_or(0.);
    Trial {
        model,
        drive,
        seed,
        scenario,
        steps,
        survived: survival,
        death_cause: e.memorial().map(|m| m.cause),
        safe_rate: safe as f64 / steps as f64,
        mean_drive: drive_sum / steps as f64,
        essential_correct,
        essential_total,
        essential_accuracy: if essential_total > 0 {
            Some(essential_correct as f64 / essential_total as f64)
        } else {
            None
        },
        reward,
        nominal_mse: if d.completed > 0 {
            Some(d.nominal_mse / d.completed as f64)
        } else {
            None
        },
        learned_mse: if d.completed > 0 {
            Some(d.learned_mse / d.completed as f64)
        } else {
            None
        },
        diversity: d.action_counts.iter().filter(|n| **n > 0).count(),
        switch_rate: if d.completed > 1 {
            d.switches as f64 / (d.completed - 1) as f64
        } else {
            0.
        },
        decision_p95_us: p95,
        decision_samples: latency.len(),
        snapshot_bytes: e.save().unwrap().len(),
        curve,
    }
}
