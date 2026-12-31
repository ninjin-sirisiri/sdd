//! A small booking feature. `REPLAY_DRIFT` breaks one rule on purpose.

fn drift(rule: &str) -> bool {
    std::env::var("REPLAY_DRIFT").is_ok_and(|value| value == rule)
}

#[derive(Default)]
pub struct Booking {
    seats: Vec<String>,
    waiting: Vec<String>,
}

impl Booking {
    pub fn seats(&self) -> &[String] {
        &self.seats
    }

    pub fn waiting(&self) -> &[String] {
        &self.waiting
    }

    pub fn book(&mut self, person: &str) -> &'static str {
        let known = self.seats.iter().chain(&self.waiting).any(|p| p == person);
        if known && !drift("twice") {
            return "refused";
        }
        let capacity = if drift("capacity") { 3 } else { 2 };
        if self.seats.len() < capacity {
            self.seats.push(person.to_string());
            "seated"
        } else {
            self.waiting.push(person.to_string());
            "waiting"
        }
    }

    pub fn cancel(&mut self, person: &str) -> &'static str {
        if let Some(seat) = self.seats.iter().position(|p| p == person) {
            self.seats.remove(seat);
            if !self.waiting.is_empty() {
                let next = if drift("order") { self.waiting.len() - 1 } else { 0 };
                let promoted = self.waiting.remove(next);
                self.seats.push(promoted);
            }
        } else if let Some(place) = self.waiting.iter().position(|p| p == person) {
            self.waiting.remove(place);
        } else {
            return "refused";
        }
        "cancelled"
    }
}
