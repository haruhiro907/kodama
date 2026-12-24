use kce_learning::Algorithm;
use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
#[derive(
    Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize, JsonSchema,
)]
#[serde(rename_all = "snake_case")]
pub enum Action {
    Move,
    Explore,
    Eat,
    Sleep,
    Play,
    Approach,
    Flee,
    ReturnNest,
    MoveNestFile,
    Generate,
    Excrete,
    Report,
    Rest,
    ExportBone,
}
pub const BEHAVIORS: [Action; 14] = [
    Action::Move,
    Action::Explore,
    Action::Eat,
    Action::Sleep,
    Action::Play,
    Action::Approach,
    Action::Flee,
    Action::ReturnNest,
    Action::MoveNestFile,
    Action::Generate,
    Action::Excrete,
    Action::Report,
    Action::Rest,
    Action::ExportBone,
];
impl Action {
    pub fn index(self) -> usize {
        self as usize
    }
}
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "snake_case")]
pub enum Model {
    Kce0,
    Kce1,
    Kce2,
    Kce3,
    Kce4,
    Kce5,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "snake_case")]
pub enum Drive {
    Quadratic,
    Nonlinear,
    Urgent,
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct Genome {
    pub curiosity: f64,
    pub playfulness: f64,
    pub sociability: f64,
    pub obedience: f64,
    pub bravery: f64,
    pub caution: f64,
    pub laziness: f64,
    pub intelligence_potential: f64,
    pub learning_rate: f64,
    pub adaptability: f64,
    pub memory_capacity: usize,
    pub metabolism_rate: f64,
    pub lifespan: f64,
    pub appearance_seed: u64,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct CreatureConfig {
    pub instance_id: String,
    pub seed: u64,
    pub model: Model,
    pub algorithm: Algorithm,
    pub drive: Drive,
    pub genome: Genome,
    pub readable_ids: BTreeSet<String>,
    pub nest_ids: BTreeSet<String>,
    pub exploration: f64,
    pub hysteresis: f64,
    pub consolidate_during_sleep: bool,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct CreatureState {
    pub energy: f64,
    pub hunger: f64,
    pub fatigue: f64,
    pub boredom: f64,
    pub curiosity: f64,
    pub loneliness: f64,
    pub stress: f64,
    pub health: f64,
    pub trust: f64,
    pub fear: f64,
    pub age: f64,
    pub knowledge: u64,
    pub memory_load: f64,
    pub alive: bool,
    pub tick: u64,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct Observation {
    pub source_id: Option<String>,
    pub food_available: bool,
    pub user_present: bool,
    pub file_changes: f64,
    pub resource_load: f64,
    pub security_warning: bool,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct ActionIntent {
    pub id: String,
    pub action: Action,
    pub target_id: Option<String>,
    pub duration: f64,
    pub payload: Option<serde_json::Value>,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct ActionResult {
    pub intent_id: String,
    pub success: bool,
    pub effectiveness: f64,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct UserInteraction {
    pub text: String,
    pub approval: f64,
    pub care: f64,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct AuthorizedText {
    pub source_id: String,
    pub text: String,
    pub export_approved_terms: Vec<String>,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct EmotionState {
    pub joy: f64,
    pub fear: f64,
    pub boredom: f64,
    pub attachment: f64,
    pub reason: String,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct CandidateScore {
    pub action: Action,
    pub homeostasis: f64,
    pub learned: f64,
    pub curiosity: f64,
    pub personality: f64,
    pub social: f64,
    pub cost: f64,
    pub risk: f64,
    pub total: f64,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct DecisionExplanation {
    pub tick: u64,
    pub selected: Option<Action>,
    pub reason: String,
    pub scores: Vec<CandidateScore>,
    pub rejected: Vec<Action>,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct EngineEvent {
    pub tick: u64,
    pub kind: String,
    pub detail: String,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct Memorial {
    pub version: u32,
    pub age: f64,
    pub cause: String,
    pub tick: u64,
}
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct Contract {
    pub config: CreatureConfig,
    pub state: CreatureState,
    pub genome: Genome,
    pub observation: Observation,
    pub intent: ActionIntent,
    pub result: ActionResult,
    pub interaction: UserInteraction,
    pub emotion: EmotionState,
    pub explanation: DecisionExplanation,
    pub authorized_text: AuthorizedText,
    pub event: EngineEvent,
    pub memorial: Memorial,
}

impl CreatureState {
    pub fn newborn() -> Self {
        Self {
            energy: 0.8,
            hunger: 0.2,
            fatigue: 0.15,
            boredom: 0.25,
            curiosity: 0.5,
            loneliness: 0.2,
            stress: 0.05,
            health: 1.,
            trust: 0.5,
            fear: 0.,
            age: 0.,
            knowledge: 0,
            memory_load: 0.,
            alive: true,
            tick: 0,
        }
    }
    pub fn vector(&self) -> [f64; 7] {
        [
            self.energy,
            self.hunger,
            self.fatigue,
            self.boredom,
            self.loneliness,
            self.stress,
            self.health,
        ]
    }
    pub fn set_vector(&mut self, v: [f64; 7]) {
        self.energy = v[0].clamp(0., 1.);
        self.hunger = v[1].clamp(0., 1.);
        self.fatigue = v[2].clamp(0., 1.);
        self.boredom = v[3].clamp(0., 1.);
        self.loneliness = v[4].clamp(0., 1.);
        self.stress = v[5].clamp(0., 1.);
        self.health = v[6].clamp(0., 1.);
    }
    pub fn features(&self) -> [f64; 10] {
        [
            1.,
            self.energy,
            self.hunger,
            self.fatigue,
            self.boredom,
            self.loneliness,
            self.stress,
            self.trust,
            self.fear,
            self.memory_load,
        ]
    }
    pub fn safe(&self) -> bool {
        self.alive
            && self.energy >= 0.15
            && self.hunger <= 0.85
            && self.fatigue <= 0.85
            && self.health >= 0.4
    }
}
impl Observation {
    pub fn empty() -> Self {
        Self {
            source_id: None,
            food_available: false,
            user_present: false,
            file_changes: 0.,
            resource_load: 0.,
            security_warning: false,
        }
    }
}
impl CreatureConfig {
    pub fn seeded(seed: u64) -> Self {
        let mut rng = crate::Random::new(seed);
        let mut f = || 0.2 + 0.6 * rng.unit();
        let genome = Genome {
            curiosity: f(),
            playfulness: f(),
            sociability: f(),
            obedience: f(),
            bravery: f(),
            caution: f(),
            laziness: f(),
            intelligence_potential: f(),
            learning_rate: 0.12,
            adaptability: f(),
            memory_capacity: 128,
            metabolism_rate: 0.8 + f() * 0.4,
            lifespan: 2000.,
            appearance_seed: seed,
        };
        Self {
            instance_id: format!("kodama-{seed:016x}"),
            seed,
            model: Model::Kce5,
            algorithm: Algorithm::Bandit,
            drive: Drive::Quadratic,
            genome,
            readable_ids: BTreeSet::new(),
            nest_ids: BTreeSet::new(),
            exploration: 0.04,
            hysteresis: 0.025,
            consolidate_during_sleep: true,
        }
    }
}
