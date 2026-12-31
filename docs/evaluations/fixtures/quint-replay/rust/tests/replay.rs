use booking::Booking;
use quint_connect::*;
use serde::Deserialize;

// `arrivals` exists only in the spec, so it is not compared.
#[derive(Eq, PartialEq, Deserialize, Debug)]
struct Observed {
    seats: Vec<String>,
    waiting: Vec<String>,
    answer: String,
}

#[derive(Default)]
struct BookingDriver {
    booking: Booking,
    answer: String,
}

impl State<BookingDriver> for Observed {
    fn from_driver(driver: &BookingDriver) -> Result<Self> {
        Ok(Observed {
            seats: driver.booking.seats().to_vec(),
            waiting: driver.booking.waiting().to_vec(),
            answer: driver.answer.clone(),
        })
    }
}

impl Driver for BookingDriver {
    type State = Observed;

    // `switch!` fails on an action that is not named here.
    fn step(&mut self, step: &Step) -> Result {
        switch!(step {
            init => {
                self.booking = Booking::default();
                self.answer = "none".to_string();
            },
            book(person: String) => { self.answer = self.booking.book(&person).to_string(); },
            cancel(person: String) => { self.answer = self.booking.cancel(&person).to_string(); },
        })
    }
}

#[quint_run(spec = "../booking.qnt", max_samples = 100, max_steps = 20, seed = "0x1")]
fn replay() -> impl Driver {
    BookingDriver::default()
}
