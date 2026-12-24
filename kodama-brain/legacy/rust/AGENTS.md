# KCE development

Read docs/PROGRESS.md and docs/EXPERIMENT_REPORT.md before continuing.
Production newborns must remain untrained. Keep experiment corpora and results out of constructors.
No I/O/network/process execution in core/learning/language/memory. Actions are intentions only.
Do not weaken safety masks for a reward or test. Checkpoints are private, bone is allowlisted export.
Before a final holdout, freeze source hashes and candidate selection. Never tune against holdout.
Run cargo fmt --all --check, cargo clippy --workspace --all-targets -- -D warnings, cargo test --workspace.
Record negative results and unmeasured targets explicitly. Do not overwrite prior experiment artifacts.
