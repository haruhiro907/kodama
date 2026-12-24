use kce_core::*;
use std::{
    env,
    io::{self, BufRead, Write},
};
fn config(seed: u64, model: &str, drive: &str) -> CreatureConfig {
    let mut c = CreatureConfig::seeded(seed);
    c.model = serde_json::from_value(serde_json::json!(model)).unwrap();
    c.drive = serde_json::from_value(serde_json::json!(drive)).unwrap();
    c.algorithm = serde_json::from_value(serde_json::json!(if matches!(model, "kce0" | "kce1") {
        "fixed"
    } else if model == "kce2" {
        "bandit"
    } else {
        "q_learning"
    }))
    .unwrap();
    c
}
fn main() {
    if let Err(e) = run() {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
fn run() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = env::args().collect();
    match args.get(1).map(String::as_str).unwrap_or("demo") {
        "config" => println!(
            "{}",
            serde_json::to_string_pretty(&CreatureConfig::seeded(1))?
        ),
        "schema" => println!(
            "{}",
            serde_json::to_string_pretty(&schemars::schema_for!(Contract))?
        ),
        "benchmark" => {
            let split = args.get(2).map(String::as_str).unwrap_or("dev");
            if split != "dev" && split != "final" {
                return Err("split must be dev or final".into());
            }
            let base = if split == "dev" { 0 } else { 100 };
            let steps = args.get(3).map(|s| s.parse()).transpose()?.unwrap_or(400);
            let out = io::stdout();
            let mut out = io::BufWriter::new(out.lock());
            for seed in base..base + 10 {
                for model in ["kce0", "kce1", "kce2", "kce3", "kce4", "kce5"] {
                    for scenario in kce_simulator::SCENARIOS {
                        let c = config(seed, model, "quadratic");
                        writeln!(
                            out,
                            "{}",
                            serde_json::to_string(&kce_simulator::trial(c, scenario, steps))?
                        )?;
                    }
                }
                for (model, drive, algo, epsilon) in [
                    ("kce1", "nonlinear", "fixed", 0.04),
                    ("kce1", "urgent", "fixed", 0.04),
                    ("kce3", "quadratic", "sarsa", 0.04),
                    ("kce4", "quadratic", "bandit", 0.04),
                    ("kce5", "quadratic", "bandit", 0.04),
                    ("kce1", "quadratic", "fixed", 0.0),
                    ("kce5", "quadratic", "q_learning", 0.0),
                ] {
                    for scenario in kce_simulator::SCENARIOS {
                        let mut c = config(seed, model, drive);
                        c.algorithm = serde_json::from_value(serde_json::json!(algo))?;
                        c.exploration = epsilon;
                        let mut row = kce_simulator::trial(c, scenario, steps);
                        if epsilon == 0. {
                            row.model.push_str("/no_random");
                        }
                        writeln!(out, "{}", serde_json::to_string(&row)?)?;
                    }
                }
                for scenario in kce_simulator::SCENARIOS {
                    let mut c = config(seed, "kce5", "quadratic");
                    c.consolidate_during_sleep = false;
                    let mut row = kce_simulator::trial(c, scenario, steps);
                    row.model.push_str("/no_consolidation");
                    writeln!(out, "{}", serde_json::to_string(&row)?)?;
                }
            }
        }
        "language" => {
            let training="森のこだまは眠る。森のこだまは遊ぶ。小さなこだまは木の葉を見る。the little creature sleeps. the little creature plays. the forest is green. ";
            let heldout = "森のこだまは木の葉を見る。the little creature is green. ";
            let mut l = kce_language::Language::default();
            let mut curves = Vec::new();
            for epoch in 0..=20 {
                curves.push(serde_json::json!({"epoch":epoch,"unigram_bpc":l.cross_entropy(heldout,true),"variable_bpc":l.cross_entropy(heldout,false),"trained_chars":l.trained_chars,"vocabulary":l.vocabulary().len()}));
                if epoch < 20 {
                    l.ingest(training, &[]);
                }
            }
            println!(
                "{}",
                serde_json::to_string_pretty(
                    &serde_json::json!({"synthetic_training":training,"synthetic_heldout":heldout,"note":"heldout sentence recombines training fragments; narrow compositional test, not semantic understanding","curve":curves})
                )?
            );
        }
        "serve" => {
            let mut e = Engine::initialize(CreatureConfig::seeded(1))?;
            for line in io::stdin().lock().lines() {
                let line = line?;
                if line.len() > 2 * 1024 * 1024 {
                    println!("{{\"ok\":false,\"error\":\"request too large\"}}");
                    continue;
                }
                let response = handle(&mut e, &line);
                println!("{response}");
            }
        }
        "demo" => {
            let mut c = CreatureConfig::seeded(7);
            c.genome.lifespan = 12.;
            c.readable_ids.insert("sample".into());
            c.nest_ids.insert("nest".into());
            let mut e = Engine::initialize(c)?;
            e.ingest_text(AuthorizedText {
                source_id: "sample".into(),
                text: "森のこだま。森のこだま。森のこだま。".into(),
                export_approved_terms: vec!["こだま".into(), "森の".into()],
            })?;
            for _ in 0..14 {
                if e.get_state().alive {
                    e.observe(Observation {
                        source_id: Some("sample".into()),
                        food_available: true,
                        user_present: true,
                        ..Observation::empty()
                    })?;
                }
                for intent in e.tick(1.)? {
                    println!("{}", serde_json::to_string(&intent)?);
                    if intent.action != Action::ExportBone {
                        e.feedback(ActionResult {
                            intent_id: intent.id,
                            success: true,
                            effectiveness: 1.,
                        })?;
                    }
                }
            }
            println!(
                "{}",
                serde_json::to_string(
                    &serde_json::json!({"state":e.get_state(),"memorial":e.memorial(),"bone":e.bone()})
                )?
            );
        }
        _ => {
            return Err(
                "commands: demo | serve | schema | benchmark [dev|final] [steps] | language".into(),
            )
        }
    }
    Ok(())
}
fn handle(e: &mut Engine, line: &str) -> serde_json::Value {
    let run = || -> Result<serde_json::Value, Box<dyn std::error::Error>> {
        let v: serde_json::Value = serde_json::from_str(line)?;
        let arg = v.get("data").cloned().unwrap_or(serde_json::Value::Null);
        Ok(match v["method"].as_str().ok_or("missing method")? {
            "initialize" => {
                *e = Engine::initialize(serde_json::from_value(arg)?)?;
                serde_json::json!(e.get_state())
            }
            "observe" => {
                e.observe(serde_json::from_value(arg)?)?;
                serde_json::Value::Null
            }
            "tick" => serde_json::json!(e.tick(arg.as_f64().ok_or("tick data must be seconds")?)?),
            "feedback" => {
                e.feedback(serde_json::from_value(arg)?)?;
                serde_json::Value::Null
            }
            "interact" => {
                e.interact(serde_json::from_value(arg)?)?;
                serde_json::Value::Null
            }
            "ingest_text" => {
                e.ingest_text(serde_json::from_value(arg)?)?;
                serde_json::Value::Null
            }
            "get_state" => serde_json::json!(e.get_state()),
            "get_emotion" => serde_json::json!(e.get_emotion()),
            "get_explanation" => serde_json::json!(e.get_explanation()),
            "events" => serde_json::json!(e.drain_events()),
            "bone" => e.bone(),
            "memorial" => serde_json::json!(e.memorial()),
            "save" => serde_json::from_slice(&e.save()?)?,
            "load" => {
                e.load(&serde_json::to_vec(&arg)?)?;
                serde_json::Value::Null
            }
            _ => return Err("unknown method".into()),
        })
    };
    let mut run = run;
    match run() {
        Ok(data) => serde_json::json!({"ok":true,"data":data}),
        Err(error) => serde_json::json!({"ok":false,"error":error.to_string()}),
    }
}
