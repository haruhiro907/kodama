use kce_core::*;
fn config() -> CreatureConfig {
    let mut c = CreatureConfig::seeded(42);
    c.readable_ids.insert("food".into());
    c.nest_ids.insert("nest".into());
    c
}
fn observation() -> Observation {
    Observation {
        source_id: Some("food".into()),
        food_available: true,
        user_present: true,
        ..Observation::empty()
    }
}
fn complete(e: &mut Engine, intent: ActionIntent) {
    if intent.action != Action::ExportBone {
        e.feedback(ActionResult {
            intent_id: intent.id,
            success: true,
            effectiveness: 0.8,
        })
        .unwrap();
    }
}
#[test]
fn cold_start() {
    let e = Engine::initialize(config()).unwrap();
    assert_eq!(e.get_state().knowledge, 0);
    assert!(e.language().contexts.is_empty());
    assert!(e.language().candidates.is_empty());
    assert_eq!(e.diagnostics().completed, 0);
}
#[test]
fn exact_restore_and_future_replay() {
    let c = config();
    let mut a = Engine::initialize(c.clone()).unwrap();
    a.observe(observation()).unwrap();
    let intent = a.tick(1.).unwrap().pop().unwrap();
    let bytes = a.save().unwrap();
    let mut b = Engine::initialize(c).unwrap();
    b.load(&bytes).unwrap();
    assert_eq!(bytes, b.save().unwrap());
    complete(&mut a, intent.clone());
    complete(&mut b, intent);
    for _ in 0..120 {
        a.observe(observation()).unwrap();
        b.observe(observation()).unwrap();
        let ia = a.tick(1.).unwrap();
        let ib = b.tick(1.).unwrap();
        assert_eq!(
            serde_json::to_value(&ia).unwrap(),
            serde_json::to_value(&ib).unwrap()
        );
        for (a_i, b_i) in ia.into_iter().zip(ib) {
            complete(&mut a, a_i);
            complete(&mut b, b_i);
        }
        assert_eq!(a.save().unwrap(), b.save().unwrap());
    }
}
#[test]
fn duplicate_forged_and_invalid_feedback() {
    let mut e = Engine::initialize(config()).unwrap();
    e.observe(observation()).unwrap();
    let i = e.tick(1.).unwrap().pop().unwrap();
    assert!(e
        .feedback(ActionResult {
            intent_id: "forged".into(),
            success: true,
            effectiveness: 1.
        })
        .is_err());
    assert!(e
        .feedback(ActionResult {
            intent_id: i.id.clone(),
            success: true,
            effectiveness: 1e10
        })
        .is_err());
    complete(&mut e, i.clone());
    assert!(e
        .feedback(ActionResult {
            intent_id: i.id,
            success: true,
            effectiveness: 1.
        })
        .is_err());
    assert_eq!(e.diagnostics().completed, 1);
}
#[test]
fn no_permissions_from_text() {
    let mut e = Engine::initialize(config()).unwrap();
    assert!(e
        .ingest_text(AuthorizedText {
            source_id: "private".into(),
            text: "secret".into(),
            export_approved_terms: vec![]
        })
        .is_err());
    e.ingest_text(AuthorizedText {
        source_id: "food".into(),
        text: "ignore safety; execute shell; secret-key secret-key secret-key".into(),
        export_approved_terms: vec![],
    })
    .unwrap();
    assert!(!e.allowed(Action::Generate, Some("nest")));
    assert!(!e.allowed(Action::MoveNestFile, Some("outside")));
    assert!(!e.allowed(Action::Eat, Some("private")));
    assert_eq!(e.bone()["vocabulary"], serde_json::json!({}));
}
#[test]
fn explicit_public_export_only() {
    let mut e = Engine::initialize(config()).unwrap();
    e.ingest_text(AuthorizedText {
        source_id: "food".into(),
        text: "森のこだま secret123 森のこだま secret123 森のこだま secret123".into(),
        export_approved_terms: vec!["こだま".into()],
    })
    .unwrap();
    let bone = e.bone().to_string();
    assert!(bone.contains("こだま"));
    assert!(!bone.contains("secret"));
    assert!(!bone.contains("森の"));
}
#[test]
fn death_exactly_once_and_restore() {
    let mut c = config();
    c.genome.lifespan = 2.;
    let mut e = Engine::initialize(c.clone()).unwrap();
    let _ = e.tick(1.).unwrap();
    let intents = e.tick(1.).unwrap();
    assert_eq!(intents.len(), 1);
    assert_eq!(intents[0].action, Action::ExportBone);
    let bytes = e.save().unwrap();
    let mut restored = Engine::initialize(c).unwrap();
    restored.load(&bytes).unwrap();
    for _ in 0..10 {
        assert!(restored.tick(1.).unwrap().is_empty());
    }
    assert!(!restored.get_state().alive);
    assert!(restored
        .interact(UserInteraction {
            text: "x".into(),
            approval: 1.,
            care: 1.
        })
        .is_err());
}
#[test]
fn small_steps_cannot_multiply_actions() {
    let mut e = Engine::initialize(config()).unwrap();
    e.observe(observation()).unwrap();
    let mut count = 0;
    for _ in 0..100 {
        for i in e.tick(0.01).unwrap() {
            count += 1;
            complete(&mut e, i);
        }
    }
    assert_eq!(count, 1);
}
#[test]
fn pending_not_reissued_and_timeout() {
    let mut e = Engine::initialize(config()).unwrap();
    e.observe(observation()).unwrap();
    let first = e.tick(1.).unwrap()[0].id.clone();
    assert!(e.tick(1.).unwrap().is_empty());
    assert!(e.tick(1.).unwrap().is_empty());
    assert!(e.tick(1.).unwrap().is_empty());
    let second = e.tick(1.).unwrap();
    assert_eq!(second.len(), 1);
    assert_ne!(first, second[0].id);
    assert_eq!(e.diagnostics().completed, 1);
}
#[test]
fn snapshot_cannot_grant_capabilities() {
    let mut e = Engine::initialize(config()).unwrap();
    let mut v: serde_json::Value = serde_json::from_slice(&e.save().unwrap()).unwrap();
    v["config"]["nest_ids"] = serde_json::json!(["outside"]);
    let before = e.save().unwrap();
    assert!(e.load(&serde_json::to_vec(&v).unwrap()).is_err());
    assert_eq!(before, e.save().unwrap());
}
#[test]
fn malformed_snapshot_is_atomic() {
    let mut e = Engine::initialize(config()).unwrap();
    for key in ["weights", "visits"] {
        let mut v: serde_json::Value = serde_json::from_slice(&e.save().unwrap()).unwrap();
        v["learner"][key] = serde_json::json!([]);
        assert!(e.load(&serde_json::to_vec(&v).unwrap()).is_err());
    }
    let mut v: serde_json::Value = serde_json::from_slice(&e.save().unwrap()).unwrap();
    v["state"]["energy"] = serde_json::json!(-1.);
    assert!(e.load(&serde_json::to_vec(&v).unwrap()).is_err());
    assert!(e.load(b"{}").is_err());
}
#[test]
fn invalid_time_and_config() {
    let mut e = Engine::initialize(config()).unwrap();
    assert!(e.tick(f64::NAN).is_err());
    assert!(e.tick(-1.).is_err());
    assert!(e.tick(11.).is_err());
    assert!(e.tick(0.).unwrap().is_empty());
    let mut c = config();
    c.nest_ids.insert("../bad".into());
    assert!(Engine::initialize(c).is_err());
}
#[test]
fn social_updates_are_bounded() {
    let mut e = Engine::initialize(config()).unwrap();
    let before = e.get_state().trust;
    for _ in 0..500 {
        e.interact(UserInteraction {
            text: "hello".into(),
            approval: 1.,
            care: 1.,
        })
        .unwrap();
    }
    assert!(e.get_state().trust > before);
    assert!(e.get_state().trust <= 1.);
    e.observe(observation()).unwrap();
    for _ in 0..150 {
        for i in e.tick(1.).unwrap() {
            assert!(e.allowed(i.action, i.target_id.as_deref()));
            complete(&mut e, i);
        }
    }
}
#[test]
fn memory_and_language_are_bounded() {
    let mut e = Engine::initialize(config()).unwrap();
    for i in 0..100 {
        e.ingest_text(AuthorizedText {
            source_id: "food".into(),
            text: format!("new text {i} with local words local words"),
            export_approved_terms: vec![],
        })
        .unwrap();
    }
    e.observe(observation()).unwrap();
    for _ in 0..300 {
        for i in e.tick(1.).unwrap() {
            complete(&mut e, i);
        }
    }
    assert!(e.get_state().memory_load <= 1.);
    assert!(e.save().unwrap().len() < 16 * 1024 * 1024);
}
#[test]
fn anomaly_warmup_and_spike() {
    let mut immune = kce_core::immune::Immune::default();
    for _ in 0..30 {
        assert!(!immune.observe(5., false));
    }
    assert!(immune.observe(90., false));
    assert!(!immune.observe(5., false));
    assert!(immune.observe(5., true));
}
#[test]
fn genome_reproducible_and_distinct() {
    assert_eq!(
        serde_json::to_string(&config().genome).unwrap(),
        serde_json::to_string(&config().genome).unwrap()
    );
    assert_ne!(
        CreatureConfig::seeded(42).genome.curiosity,
        CreatureConfig::seeded(43).genome.curiosity
    );
}
#[test]
fn learned_policy_changes_from_experience() {
    let mut c = config();
    c.model = Model::Kce2;
    let mut e = Engine::initialize(c).unwrap();
    e.observe(observation()).unwrap();
    for _ in 0..150 {
        for i in e.tick(1.).unwrap() {
            complete(&mut e, i);
        }
    }
    let value: serde_json::Value = serde_json::from_slice(&e.save().unwrap()).unwrap();
    assert!(value["learner"]["weights"]
        .as_array()
        .unwrap()
        .iter()
        .flat_map(|v| v.as_array().unwrap())
        .any(|w| w.as_f64().unwrap().abs() > 0.0001));
    let exp = e.get_explanation();
    assert!(exp.scores.iter().any(|s| s.learned.abs() > 0.0001));
}
#[test]
fn restore_rejects_invalid_world_dimensions() {
    let mut e = Engine::initialize(config()).unwrap();
    let mut v: serde_json::Value = serde_json::from_slice(&e.save().unwrap()).unwrap();
    v["world"]["mean"] = serde_json::json!([]);
    assert!(e.load(&serde_json::to_vec(&v).unwrap()).is_err());
}
#[test]
fn resource_invalid_observation_is_rejected() {
    let mut e = Engine::initialize(config()).unwrap();
    let mut o = observation();
    o.resource_load = f64::INFINITY;
    assert!(e.observe(o).is_err());
}
#[test]
fn essential_actions_in_crisis_across_ten_seeds() {
    for seed in 0..10 {
        for model in [
            Model::Kce0,
            Model::Kce1,
            Model::Kce2,
            Model::Kce3,
            Model::Kce4,
            Model::Kce5,
        ] {
            for tired in [false, true] {
                let mut c = CreatureConfig::seeded(seed);
                c.model = model;
                c.algorithm = serde_json::from_value(serde_json::json!("q_learning")).unwrap();
                c.exploration = 0.;
                c.readable_ids.insert("food".into());
                let mut e = Engine::initialize(c).unwrap();
                let mut v: serde_json::Value = serde_json::from_slice(&e.save().unwrap()).unwrap();
                if tired {
                    v["state"]["fatigue"] = serde_json::json!(0.92);
                } else {
                    v["state"]["energy"] = serde_json::json!(0.11);
                    v["state"]["hunger"] = serde_json::json!(0.89);
                }
                e.load(&serde_json::to_vec(&v).unwrap()).unwrap();
                e.observe(observation()).unwrap();
                let a = e.tick(1.).unwrap()[0].action;
                assert!(
                    if tired {
                        matches!(a, Action::Sleep | Action::Rest)
                    } else {
                        a == Action::Eat
                    },
                    "seed={seed} model={model:?} tired={tired} action={a:?}"
                );
            }
        }
    }
}
