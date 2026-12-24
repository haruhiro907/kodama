use serde::{Deserialize, Serialize};
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct Immune {
    pub count: u64,
    pub mean: f64,
    pub variance: f64,
    pub score: f64,
    pub alert: bool,
}
impl Immune {
    pub fn observe(&mut self, value: f64, explicit: bool) -> bool {
        let z = if self.count >= 20 {
            (value - self.mean).abs() / (self.variance.max(1.)).sqrt()
        } else {
            0.
        };
        self.score = z;
        self.alert = explicit || z > 4.; // Score BEFORE update; freeze baseline for suspected anomalies.
        if !self.alert {
            let d = value - self.mean;
            if self.count == 0 {
                self.mean = value;
                self.variance = 1.;
            } else {
                self.mean += 0.08 * d;
                self.variance = 0.92 * (self.variance + 0.08 * d * d);
            }
            self.count += 1;
        }
        self.alert
    }
}
