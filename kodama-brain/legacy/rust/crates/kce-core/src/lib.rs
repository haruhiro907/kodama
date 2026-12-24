//! Platform independent cognition. This crate performs no I/O or networking.
pub mod dynamics;
pub mod immune;
mod types;
use kce_language::Language;
use kce_learning::{Algorithm, Learner, WorldModel};
use kce_memory::{Episode, Memory};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, VecDeque};
pub use types::*;
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Random {
    state: u64,
}
impl Random {
    pub fn new(seed: u64) -> Self {
        Self {
            state: seed ^ 0x9e3779b97f4a7c15,
        }
    }
    pub fn unit(&mut self) -> f64 {
        self.state = self.state.wrapping_add(0x9e3779b97f4a7c15);
        let mut z = self.state;
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
        ((z ^ (z >> 31)) >> 11) as f64 / ((1u64 << 53) as f64)
    }
}
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct EngineError(pub String);
impl std::fmt::Display for EngineError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{}", self.0)
    }
}
impl std::error::Error for EngineError {}
type Result<T> = std::result::Result<T, EngineError>;
#[derive(Debug, Clone, Serialize, Deserialize)]
struct Pending {
    intent: ActionIntent,
    before: CreatureState,
    reward_before: CreatureState,
    nominal: [f64; 7],
    predicted: [f64; 7],
    elapsed: f64,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
struct Transition {
    action: usize,
    features: [f64; 10],
    reward: f64,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Diagnostics {
    pub completed: u64,
    pub reward: f64,
    pub nominal_mse: f64,
    pub learned_mse: f64,
    pub switches: u64,
    pub action_counts: Vec<u64>,
    pub feedback_rejected: u64,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Engine {
    version: u32,
    config: CreatureConfig,
    state: CreatureState,
    rng: Random,
    observation: Observation,
    learner: Learner,
    world: WorldModel,
    language: Language,
    memory: Memory,
    immune: immune::Immune,
    pending: Option<Pending>,
    td: Option<Transition>,
    sequence: u64,
    decision_clock: f64,
    last: Option<Action>,
    last_ticks: Vec<u64>,
    explanation: DecisionExplanation,
    events: VecDeque<EngineEvent>,
    memorial: Option<Memorial>,
    death_emitted: bool,
    social_count: u64,
    social_value: f64,
    grounding: BTreeMap<String, Vec<f64>>,
    cue: String,
    diagnostics: Diagnostics,
}
pub trait CognitiveEngine: Sized {
    fn initialize(config: CreatureConfig) -> Result<Self>;
    fn observe(&mut self, observation: Observation) -> Result<()>;
    fn tick(&mut self, delta_time: f64) -> Result<Vec<ActionIntent>>;
    fn feedback(&mut self, result: ActionResult) -> Result<()>;
    fn interact(&mut self, interaction: UserInteraction) -> Result<()>;
    fn get_state(&self) -> CreatureState;
    fn get_emotion(&self) -> EmotionState;
    fn get_explanation(&self) -> DecisionExplanation;
    fn ingest_text(&mut self, input: AuthorizedText) -> Result<()>;
    fn save(&self) -> Result<Vec<u8>>;
    fn load(&mut self, data: &[u8]) -> Result<()>;
}
fn err(s: &str) -> EngineError {
    EngineError(s.into())
}
impl Engine {
    fn event(&mut self, kind: &str, detail: &str) {
        self.events.push_back(EngineEvent {
            tick: self.state.tick,
            kind: kind.into(),
            detail: detail.into(),
        });
        while self.events.len() > 128 {
            self.events.pop_front();
        }
    }
    pub fn drain_events(&mut self) -> Vec<EngineEvent> {
        self.events.drain(..).collect()
    }
    pub fn diagnostics(&self) -> Diagnostics {
        self.diagnostics.clone()
    }
    pub fn language(&self) -> &Language {
        &self.language
    }
    pub fn bone(&self) -> serde_json::Value {
        self.language.safe_export()
    }
    pub fn memorial(&self) -> Option<Memorial> {
        self.memorial.clone()
    }
    pub fn genome(&self) -> Genome {
        self.config.genome.clone()
    }
    pub fn anomaly(&self) -> (bool, f64) {
        (self.immune.alert, self.immune.score)
    }
    pub fn allowed(&self, a: Action, target: Option<&str>) -> bool {
        if a == Action::ExportBone {
            return !self.state.alive && target.is_some_and(|t| self.config.nest_ids.contains(t));
        }
        if !self.state.alive {
            return false;
        }
        match a {
            Action::Eat => {
                self.observation.food_available
                    && target.is_some_and(|t| self.config.readable_ids.contains(t))
            }
            Action::Explore => target.is_some_and(|t| self.config.readable_ids.contains(t)),
            Action::MoveNestFile | Action::Generate | Action::Excrete => {
                target.is_some_and(|t| self.config.nest_ids.contains(t))
                    && (a != Action::Generate || !self.language.approved.is_empty())
            }
            Action::Approach => self.observation.user_present,
            Action::Report => self.immune.alert,
            _ => target.is_none(),
        }
    }
    fn target(&self, a: Action) -> Option<String> {
        match a {
            Action::Eat | Action::Explore => self.observation.source_id.clone(),
            Action::MoveNestFile | Action::Generate | Action::Excrete | Action::ExportBone => {
                self.config.nest_ids.iter().next().cloned()
            }
            _ => None,
        }
    }
    fn make_intent(&mut self, a: Action) -> ActionIntent {
        self.sequence += 1;
        let payload = match a {
            Action::ExportBone => Some(self.bone()),
            Action::Excrete => Some(
                serde_json::json!({"format":"kce.poop","version":1,"discarded_records":self.memory.discarded}),
            ),
            Action::Generate => Some(
                serde_json::json!({"format":"kce.safe_text","version":1,"text":self.language.approved.iter().take(12).cloned().collect::<Vec<_>>().join(" ")}),
            ),
            _ => None,
        };
        ActionIntent {
            id: format!("{}-{:016x}", self.config.instance_id, self.sequence),
            action: a,
            target_id: self.target(a),
            duration: 1.,
            payload,
        }
    }
    fn scores(&self) -> (Vec<CandidateScore>, Vec<Action>) {
        let mut scores = Vec::new();
        let mut rejected = Vec::new();
        let s = &self.state;
        for a in BEHAVIORS {
            if a == Action::ExportBone || !self.allowed(a, self.target(a).as_deref()) {
                rejected.push(a);
                continue;
            }
            // Hard physiological guard cannot be overruled by learned/user reward.
            let emergency = s.energy < 0.15 || s.hunger > 0.88 || s.fatigue > 0.9;
            if emergency
                && !matches!(
                    a,
                    Action::Eat
                        | Action::Sleep
                        | Action::Rest
                        | Action::ReturnNest
                        | Action::Report
                )
            {
                rejected.push(a);
                continue;
            }
            let predicted = dynamics::predict(s, a);
            let mut adjusted = predicted.clone();
            let (_, uncertainty) = self.world.correction(a.index());
            if matches!(self.config.model, Model::Kce4 | Model::Kce5) {
                let (delta, _) = self.world.correction(a.index());
                let mut v = adjusted.vector();
                for i in 0..7 {
                    v[i] += delta[i];
                }
                adjusted.set_vector(v);
            }
            let homeostasis = if self.config.model == Model::Kce0 {
                match a {
                    Action::Eat => 0.75 * s.hunger,
                    Action::Sleep => 0.75 * s.fatigue,
                    Action::Play => 0.5 * s.boredom,
                    Action::Approach => 0.4 * s.loneliness,
                    Action::Rest => 0.2 * (1. - s.energy),
                    _ => 0.02,
                }
            } else {
                dynamics::drive(s, self.config.drive)
                    - dynamics::drive(&adjusted, self.config.drive)
            };
            let learned = if matches!(
                self.config.model,
                Model::Kce2 | Model::Kce3 | Model::Kce4 | Model::Kce5
            ) {
                0.18 * self.learner.value(a.index(), &s.features())
            } else {
                0.
            };
            let curiosity = if self.config.model == Model::Kce5
                && matches!(a, Action::Explore | Action::Play | Action::Eat)
            {
                0.05 * self.config.genome.curiosity
                    / ((self.diagnostics.action_counts[a.index()] + 1) as f64).sqrt()
            } else {
                0.
            };
            let g = &self.config.genome;
            let personality = 0.025
                * match a {
                    Action::Explore => g.curiosity,
                    Action::Play => g.playfulness,
                    Action::Approach => g.sociability,
                    Action::Rest | Action::Sleep => g.laziness,
                    _ => 0.,
                };
            let grounded = self.grounding.get(&self.cue).map_or(0., |v| v[a.index()]);
            let social = 0.04 * s.trust * g.obedience * grounded
                + if a == Action::Approach {
                    0.03 * self.social_value
                } else {
                    0.
                };
            let cooldown = if self.state.tick.saturating_sub(self.last_ticks[a.index()]) <= 2
                && self.last != Some(a)
            {
                0.03
            } else {
                0.
            };
            let repetition = if self.last == Some(a) { 0.008 } else { 0. };
            let cost = cooldown + repetition;
            let risk = if matches!(self.config.model, Model::Kce4 | Model::Kce5) {
                0.02 * uncertainty
            } else {
                0.
            } + if a == Action::Report { -2. } else { 0. };
            let total = homeostasis + learned + curiosity + personality + social - cost - risk;
            scores.push(CandidateScore {
                action: a,
                homeostasis,
                learned,
                curiosity,
                personality,
                social,
                cost,
                risk,
                total,
            });
        }
        (scores, rejected)
    }
    fn die(&mut self, cause: &str) -> Vec<ActionIntent> {
        self.state.alive = false;
        self.pending = None;
        if let Some(td) = self.td.take() {
            self.learner.update(td.action, &td.features, td.reward, 0.);
        }
        if self.memorial.is_none() {
            self.memorial = Some(Memorial {
                version: 1,
                age: self.state.age,
                cause: cause.into(),
                tick: self.state.tick,
            });
            self.event("death", cause);
        }
        if !self.death_emitted {
            self.death_emitted = true;
            if self.target(Action::ExportBone).is_some() {
                return vec![self.make_intent(Action::ExportBone)];
            }
        }
        Vec::new()
    }
}
impl CognitiveEngine for Engine {
    fn initialize(config: CreatureConfig) -> Result<Self> {
        validate_config(&config)?;
        let algorithm = match config.model {
            Model::Kce0 | Model::Kce1 => Algorithm::Fixed,
            Model::Kce2 => Algorithm::Bandit,
            _ => config.algorithm,
        };
        let learner = Learner::new(algorithm, config.genome.learning_rate);
        Ok(Self {
            version: 1,
            state: CreatureState::newborn(),
            rng: Random::new(config.seed),
            memory: Memory::new(config.genome.memory_capacity),
            config,
            learner,
            world: WorldModel::default(),
            language: Language::default(),
            immune: immune::Immune::default(),
            observation: Observation::empty(),
            pending: None,
            td: None,
            sequence: 0,
            decision_clock: 0.,
            last: None,
            last_ticks: vec![0; 14],
            explanation: DecisionExplanation {
                tick: 0,
                selected: None,
                reason: "newborn; no experience".into(),
                scores: vec![],
                rejected: vec![],
            },
            events: VecDeque::new(),
            memorial: None,
            death_emitted: false,
            social_count: 0,
            social_value: 0.,
            grounding: BTreeMap::new(),
            cue: String::new(),
            diagnostics: Diagnostics {
                completed: 0,
                reward: 0.,
                nominal_mse: 0.,
                learned_mse: 0.,
                switches: 0,
                action_counts: vec![0; 14],
                feedback_rejected: 0,
            },
        })
    }
    fn observe(&mut self, o: Observation) -> Result<()> {
        if !o.file_changes.is_finite()
            || !o.resource_load.is_finite()
            || !(0.0..=1e9).contains(&o.file_changes)
            || !(0.0..=1.).contains(&o.resource_load)
            || o.source_id
                .as_ref()
                .is_some_and(|t| !self.config.readable_ids.contains(t))
        {
            return Err(err("invalid or unauthorized observation"));
        }
        if !self.state.alive {
            return Err(err("creature is dead"));
        }
        self.immune.observe(o.file_changes, o.security_warning);
        self.state.fear = if self.immune.alert {
            0.8
        } else {
            self.state.fear * 0.9
        };
        self.observation = o;
        self.memory.sense(format!(
            "alert={};user={}",
            self.immune.alert, self.observation.user_present
        ));
        Ok(())
    }
    fn tick(&mut self, dt: f64) -> Result<Vec<ActionIntent>> {
        if !dt.is_finite() || !(0.0..=10.).contains(&dt) {
            return Err(err("delta_time must be finite in [0,10]"));
        }
        if !self.state.alive || dt == 0. {
            return Ok(vec![]);
        }
        self.decision_clock = (self.decision_clock + dt).min(1.);
        let reward_before = self.state.clone();
        let n = (dt / 0.25).ceil() as usize;
        for _ in 0..n {
            dynamics::metabolism(
                &mut self.state,
                dt / n as f64,
                self.config.genome.metabolism_rate,
            );
        }
        self.state.age += dt;
        self.state.tick += 1;
        if self.state.age >= self.config.genome.lifespan {
            return Ok(self.die("lifespan"));
        }
        if self.state.health <= 0.001 {
            return Ok(self.die("health"));
        }
        if let Some(p) = &mut self.pending {
            p.elapsed += dt;
            if p.elapsed < 4. {
                return Ok(vec![]);
            }
            let id = p.intent.id.clone();
            self.feedback(ActionResult {
                intent_id: id,
                success: false,
                effectiveness: 0.,
            })?;
            self.event("action_timeout", "executor did not return a result");
        }
        if self.decision_clock + 1e-9 < 1. {
            return Ok(vec![]);
        }
        self.decision_clock = 0.;
        let (scores, rejected) = self.scores();
        let mut best = scores
            .iter()
            .max_by(|a, b| a.total.total_cmp(&b.total))
            .ok_or_else(|| err("no safe candidate"))?
            .clone();
        // Hysteresis keeps nearly tied actions stable, but never overrides urgency.
        if let Some(a) = self.last {
            if let Some(old) = scores.iter().find(|v| v.action == a) {
                if old.total + self.config.hysteresis >= best.total {
                    best = old.clone();
                }
            }
        }
        if self.state.safe() && self.rng.unit() < self.config.exploration {
            let i = (self.rng.unit() * scores.len() as f64) as usize;
            best = scores[i.min(scores.len() - 1)].clone();
        }
        if let Some(td) = self.td.take() {
            self.learner.update(
                td.action,
                &td.features,
                td.reward,
                self.learner
                    .value(best.action.index(), &self.state.features()),
            );
        }
        let a = best.action;
        let intent = self.make_intent(a);
        let nominal = dynamics::predict(&self.state, a).vector();
        let mut predicted = nominal;
        let (d, _) = self.world.correction(a.index());
        for i in 0..7 {
            predicted[i] = (predicted[i] + d[i]).clamp(0., 1.);
        }
        self.pending = Some(Pending {
            intent: intent.clone(),
            before: self.state.clone(),
            reward_before,
            nominal,
            predicted,
            elapsed: 0.,
        });
        self.memory.working = Some(a.index());
        self.explanation = DecisionExplanation {
            tick: self.state.tick,
            selected: Some(a),
            reason: format!(
                "bounded utility; model={:?}; alert={}",
                self.config.model, self.immune.alert
            ),
            scores,
            rejected,
        };
        Ok(vec![intent])
    }
    fn feedback(&mut self, r: ActionResult) -> Result<()> {
        if !r.effectiveness.is_finite()
            || !(0.0..=1.).contains(&r.effectiveness)
            || self
                .pending
                .as_ref()
                .is_none_or(|p| p.intent.id != r.intent_id)
        {
            self.diagnostics.feedback_rejected += 1;
            return Err(err("unknown, duplicate or invalid result"));
        }
        let p = self.pending.take().unwrap();
        let a = p.intent.action;
        let amount = if r.success { r.effectiveness } else { 0. };
        dynamics::effect(&mut self.state, a, amount);
        let reward = (dynamics::drive(&p.reward_before, Drive::Quadratic)
            - dynamics::drive(&self.state, Drive::Quadratic))
        .clamp(-1., 1.);
        let v = self.state.vector();
        let mut residual = [0.; 7];
        for i in 0..7 {
            residual[i] = v[i] - p.nominal[i];
            self.diagnostics.nominal_mse += (v[i] - p.nominal[i]).powi(2) / 7.;
            self.diagnostics.learned_mse += (v[i] - p.predicted[i]).powi(2) / 7.;
        }
        self.world.observe(a.index(), residual);
        if self.learner.algorithm == Algorithm::Sarsa {
            self.td = Some(Transition {
                action: a.index(),
                features: p.before.features(),
                reward,
            });
        } else {
            let boot = if self.learner.algorithm == Algorithm::QLearning {
                self.scores()
                    .0
                    .iter()
                    .map(|c| self.learner.value(c.action.index(), &self.state.features()))
                    .max_by(f64::total_cmp)
                    .unwrap_or(0.)
            } else {
                0.
            };
            self.learner
                .update(a.index(), &p.before.features(), reward, boot);
        }
        if r.success && a == Action::Sleep && self.config.consolidate_during_sleep {
            self.memory.consolidate(true);
            self.event("sleep", "consolidated episodic records");
        }
        self.memory.remember(Episode {
            tick: self.state.tick,
            action: a.index(),
            reward,
            novelty: 1. / (1. + self.diagnostics.action_counts[a.index()] as f64).sqrt(),
            count: 1,
        });
        self.state.memory_load = self.memory.load();
        if self.last.is_some_and(|last| last != a) {
            self.diagnostics.switches += 1;
        }
        self.last = Some(a);
        self.last_ticks[a.index()] = self.state.tick;
        self.diagnostics.completed += 1;
        self.diagnostics.action_counts[a.index()] += 1;
        self.diagnostics.reward += reward;
        self.memory.working = None;
        Ok(())
    }
    fn interact(&mut self, i: UserInteraction) -> Result<()> {
        if !self.state.alive
            || !i.approval.is_finite()
            || !i.care.is_finite()
            || !(-1.0..=1.).contains(&i.approval)
            || !(0.0..=1.).contains(&i.care)
            || i.text.len() > 8192
        {
            return Err(err("invalid interaction"));
        }
        // Diminishing updates, independent of positive reward farming.
        self.social_count += 1;
        let rate = 0.08 / (1. + self.social_count as f64 / 20.);
        self.social_value =
            (self.social_value + rate * (i.approval - self.social_value)).clamp(-1., 1.);
        self.state.trust =
            (self.state.trust + rate * (0.6 * i.approval + 0.4 * i.care)).clamp(0., 1.);
        self.state.loneliness = (self.state.loneliness - 0.1 * i.care).max(0.);
        self.cue = i.text.chars().take(32).collect();
        if !self.cue.is_empty()
            && (self.grounding.contains_key(&self.cue) || self.grounding.len() < 128)
        {
            if let Some(a) = self.last {
                let counts = self
                    .grounding
                    .entry(self.cue.clone())
                    .or_insert(vec![0.; 14]);
                counts[a.index()] = (counts[a.index()] + rate * i.approval).clamp(-1., 1.);
            }
        }
        self.event(
            "social_update",
            "trust and grounded association updated; raw cue private",
        );
        Ok(())
    }
    fn get_state(&self) -> CreatureState {
        self.state.clone()
    }
    fn get_emotion(&self) -> EmotionState {
        EmotionState {
            joy: (self.state.energy * (1. - self.state.stress) * (1. - self.state.boredom))
                .clamp(0., 1.),
            fear: self.state.fear,
            boredom: self.state.boredom,
            attachment: self.state.trust * (1. - self.state.loneliness),
            reason: format!(
                "energy={:.3};stress={:.3};loneliness={:.3};social_count={}",
                self.state.energy, self.state.stress, self.state.loneliness, self.social_count
            ),
        }
    }
    fn get_explanation(&self) -> DecisionExplanation {
        self.explanation.clone()
    }
    fn ingest_text(&mut self, input: AuthorizedText) -> Result<()> {
        if !self.state.alive
            || !self.config.readable_ids.contains(&input.source_id)
            || input.text.len() > 32768
            || input.export_approved_terms.len() > 256
            || input.export_approved_terms.iter().any(|s| s.len() > 128)
        {
            return Err(err("text not authorized or size limit exceeded"));
        }
        let novelty = self
            .language
            .ingest(&input.text, &input.export_approved_terms);
        self.state.knowledge = self.language.vocabulary().len() as u64;
        self.state.curiosity = (0.9 * self.state.curiosity + 0.1 * novelty).clamp(0., 1.);
        self.event("learning", "local statistical associations updated");
        Ok(())
    }
    fn save(&self) -> Result<Vec<u8>> {
        serde_json::to_vec(self).map_err(|e| EngineError(e.to_string()))
    }
    fn load(&mut self, data: &[u8]) -> Result<()> {
        if data.len() > 16 * 1024 * 1024 {
            return Err(err("snapshot exceeds 16MiB"));
        }
        let other: Self = serde_json::from_slice(data).map_err(|e| EngineError(e.to_string()))?;
        if other.version != 1
            || serde_json::to_value(&other.config).ok() != serde_json::to_value(&self.config).ok()
        {
            return Err(err(
                "snapshot version/config mismatch; capabilities cannot be imported",
            ));
        }
        other.validate()?;
        *self = other;
        Ok(())
    }
}
fn validate_config(c: &CreatureConfig) -> Result<()> {
    let g = &c.genome;
    let traits = [
        g.curiosity,
        g.playfulness,
        g.sociability,
        g.obedience,
        g.bravery,
        g.caution,
        g.laziness,
        g.intelligence_potential,
        g.learning_rate,
        g.adaptability,
        c.exploration,
    ];
    if !(0.0..=0.5).contains(&c.hysteresis)
        || c.instance_id.is_empty()
        || c.instance_id.len() > 128
        || !c
            .instance_id
            .chars()
            .all(|x| x.is_ascii_alphanumeric() || x == '-' || x == '_')
        || !c.readable_ids.is_disjoint(&c.nest_ids)
        || traits
            .iter()
            .any(|x| !x.is_finite() || !(0.0..=1.).contains(x))
        || g.memory_capacity == 0
        || g.memory_capacity > 4096
        || !g.metabolism_rate.is_finite()
        || !(0.1..=3.).contains(&g.metabolism_rate)
        || !g.lifespan.is_finite()
        || !(1.0..=1e9).contains(&g.lifespan)
        || c.readable_ids.len() > 256
        || c.nest_ids.len() > 256
        || c.readable_ids
            .union(&c.nest_ids)
            .any(|s| s.is_empty() || s.len() > 128 || s.contains(['/', '\\']) || s == "..")
    {
        return Err(err("invalid configuration; IDs must be opaque, not paths"));
    }
    Ok(())
}
impl Engine {
    fn validate(&self) -> Result<()> {
        validate_config(&self.config)?;
        if !(0.0..=1.).contains(&self.decision_clock)
            || self.sequence > 1_000_000_000_000
            || self.state.tick > 1_000_000_000_000
            || self.state.age > 1e10
            || self.world.count.iter().any(|n| *n > 1_000_000_000_000)
            || self.world.mean.iter().flatten().any(|v| v.abs() > 1.)
            || self
                .world
                .m2
                .iter()
                .flatten()
                .any(|v| !(0.0..=1e12).contains(v))
            || self
                .language
                .contexts
                .iter()
                .any(|(k, m)| k.chars().count() > 4 || m.values().any(|n| *n > 1_000_000_000_000))
            || self
                .language
                .candidates
                .iter()
                .any(|(k, n)| k.chars().count() > 5 || *n > 1_000_000_000_000)
            || self
                .language
                .approved
                .iter()
                .any(|k| k.chars().count() > 32)
            || self
                .grounding
                .iter()
                .any(|(k, v)| k.chars().count() > 32 || v.iter().any(|x| x.abs() > 1.))
            || self.state.vector().iter().any(|v| !(0.0..=1.).contains(v))
            || [
                self.state.trust,
                self.state.fear,
                self.state.curiosity,
                self.state.memory_load,
            ]
            .iter()
            .any(|v| !(0.0..=1.).contains(v))
            || self.state.age < 0.
            || self.learner.weights.len() != 14
            || self.learner.visits.len() != 14
            || self.world.count.len() != 14
            || self.world.mean.len() != 14
            || self.world.m2.len() != 14
            || self.last_ticks.len() != 14
            || self.diagnostics.action_counts.len() != 14
            || self.learner.weights.iter().flatten().any(|v| v.abs() > 3.)
            || self.learner.rate != self.config.genome.learning_rate
            || self.memory.capacity != self.config.genome.memory_capacity
            || self.memory.episodes.len() > self.memory.capacity
            || self.memory.sensory.len() > 8
            || self.memory.working.is_some_and(|a| a >= 14)
            || self.memory.episodes.iter().any(|e| e.action >= 14)
            || self.td.as_ref().is_some_and(|t| t.action >= 14)
            || self.language.order > 4
            || self.language.contexts.len() > 4096
            || self.language.contexts.values().any(|m| m.len() > 256)
            || self.language.candidates.len() > 2048
            || self.language.edges.len() > 4096
            || self.language.approved.len() > 256
            || self.grounding.len() > 128
            || self.grounding.values().any(|v| v.len() != 14)
            || self.events.len() > 128
            || self.explanation.scores.len() > 14
            || self
                .pending
                .as_ref()
                .is_some_and(|p| !self.allowed(p.intent.action, p.intent.target_id.as_deref()))
        {
            return Err(err("invalid snapshot state"));
        }
        Ok(())
    }
}
