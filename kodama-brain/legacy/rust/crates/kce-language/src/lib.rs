//! Character statistics only; no tokenizer, corpus or pretrained parameters.
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
const ALPHABET: f64 = (0x110000 - 0x800) as f64;
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Language {
    pub order: usize,
    pub contexts: BTreeMap<String, BTreeMap<char, u64>>,
    pub candidates: BTreeMap<String, u64>,
    pub edges: BTreeMap<String, u64>,
    pub approved: BTreeSet<String>,
    pub trained_chars: u64,
}
impl Default for Language {
    fn default() -> Self {
        Self {
            order: 4,
            contexts: BTreeMap::new(),
            candidates: BTreeMap::new(),
            edges: BTreeMap::new(),
            approved: BTreeSet::new(),
            trained_chars: 0,
        }
    }
}
impl Language {
    pub fn probability(&self, history: &[char], c: char, unigram: bool) -> f64 {
        let mut p = 1. / ALPHABET;
        for n in 0..=if unigram {
            0
        } else {
            self.order.min(history.len())
        } {
            let key: String = history[history.len() - n..].iter().collect();
            if let Some(counts) = self.contexts.get(&key) {
                let total = counts.values().sum::<u64>() as f64;
                let seen = *counts.get(&c).unwrap_or(&0) as f64;
                p = (seen + 2. * p) / (total + 2.);
            }
        }
        p
    }
    pub fn cross_entropy(&self, text: &str, unigram: bool) -> Option<f64> {
        let chars: Vec<_> = text.chars().collect();
        if chars.is_empty() {
            return None;
        }
        Some(
            chars
                .iter()
                .enumerate()
                .map(|(i, c)| -self.probability(&chars[..i], *c, unigram).log2())
                .sum::<f64>()
                / chars.len() as f64,
        )
    }
    pub fn ingest(&mut self, text: &str, approved: &[String]) -> f64 {
        let chars: Vec<_> = text.chars().take(8192).collect();
        let before = self.candidates.len();
        for i in 0..chars.len() {
            for n in 0..=self.order.min(i) {
                let k: String = chars[i - n..i].iter().collect();
                if self.contexts.contains_key(&k) || self.contexts.len() < 4096 {
                    let counts = self.contexts.entry(k).or_default();
                    if counts.contains_key(&chars[i]) || counts.len() < 256 {
                        *counts.entry(chars[i]).or_default() += 1;
                    }
                }
            }
            for n in 2..=5.min(chars.len() - i) {
                let token: String = chars[i..i + n].iter().collect();
                if !token.chars().all(|c| c.is_whitespace())
                    && (self.candidates.contains_key(&token) || self.candidates.len() < 2048)
                {
                    *self.candidates.entry(token).or_default() += 1;
                }
            }
        }
        self.trained_chars += chars.len() as u64;
        for t in approved {
            if (2..=32).contains(&t.chars().count())
                && text.contains(t)
                && self.approved.len() < 256
            {
                self.approved.insert(t.clone());
            }
        }
        // Associations are document co-occurrence, never factual relations.
        let mut words: Vec<_> = self
            .candidates
            .iter()
            .filter(|(w, n)| **n >= 3 && text.contains(w.as_str()))
            .map(|(w, n)| (w.clone(), *n))
            .collect();
        words.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
        words.truncate(24);
        for i in 0..words.len() {
            for j in i + 1..words.len() {
                let (a, b) = if words[i].0 < words[j].0 {
                    (&words[i].0, &words[j].0)
                } else {
                    (&words[j].0, &words[i].0)
                };
                let key = format!("{a}\u{1f}{b}");
                if self.edges.contains_key(&key) || self.edges.len() < 4096 {
                    *self.edges.entry(key).or_default() += 1;
                }
            }
        }
        self.candidates.len().saturating_sub(before) as f64 / (chars.len().max(1) as f64)
    }
    pub fn vocabulary(&self) -> BTreeMap<String, u64> {
        self.candidates
            .iter()
            .filter(|(_, n)| **n >= 3)
            .map(|(w, n)| (w.clone(), *n))
            .collect()
    }
    pub fn related(&self, word: &str) -> Vec<(String, u64)> {
        let mut out: Vec<(String, u64)> = Vec::new();
        for (edge, n) in &self.edges {
            let Some((a, b)) = edge.split_once('\u{1f}') else {
                continue;
            };
            if a == word {
                out.push((b.into(), *n));
            } else if b == word {
                out.push((a.into(), *n));
            }
        }
        out.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
        out.truncate(16);
        out
    }
    pub fn generate(&self, max_chars: usize, mut random: impl FnMut() -> f64) -> String {
        let alphabet: Vec<char> = self
            .contexts
            .get("")
            .map(|m| m.keys().copied().collect())
            .unwrap_or_default();
        if alphabet.is_empty() {
            return String::new();
        }
        let mut out = Vec::new();
        for _ in 0..max_chars.min(512) {
            let probs: Vec<f64> = alphabet
                .iter()
                .map(|c| self.probability(&out, *c, false))
                .collect();
            let mut r = random() * probs.iter().sum::<f64>();
            let mut chosen = *alphabet.last().unwrap();
            for (c, p) in alphabet.iter().zip(probs) {
                r -= p;
                if r <= 0. {
                    chosen = *c;
                    break;
                }
            }
            out.push(chosen);
        }
        out.iter().collect()
    }
    pub fn safe_export(&self) -> serde_json::Value {
        let vocab: BTreeMap<_, _> = self
            .vocabulary()
            .into_iter()
            .filter(|(w, _)| self.approved.contains(w))
            .collect();
        let edges: BTreeMap<_, _> = self
            .edges
            .iter()
            .filter(|(k, _)| {
                k.split_once('\u{1f}')
                    .is_some_and(|(a, b)| vocab.contains_key(a) && vocab.contains_key(b))
            })
            .collect();
        serde_json::json!({"format":"kce.bone","version":1,"relation_kind":"cooccurrence_not_fact","vocabulary":vocab,"edges":edges})
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn cold_and_normalized() {
        let mut l = Language::default();
        assert!(l.generate(10, || 0.5).is_empty());
        assert!(l.vocabulary().is_empty());
        l.ingest("ab ab ab", &[]);
        let seen = l.contexts[""].keys();
        let mass: f64 = seen.clone().map(|c| l.probability(&['a'], *c, false)).sum();
        let unseen = l.probability(&['a'], '猫', false);
        assert!((mass + (ALPHABET - seen.count() as f64) * unseen - 1.).abs() < 1e-9);
        assert_eq!(l.safe_export()["vocabulary"], serde_json::json!({}));
    }
}
