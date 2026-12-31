"""Replays the spec on the real code. Not named like a test, so pytest needs its path."""

import pytest
from pytest_quint_connect import quint_contract

from booking import Booking


class BookingDriver:
    # `arrivals` exists only in the spec, so quint-connect.json does not observe it.
    def __init__(self):
        self.booking = Booking()
        self.answer = "none"

    def step(self, step):
        if step.action == "book":
            self.answer = self.booking.book(step.args["person"])
        elif step.action == "cancel":
            self.answer = self.booking.cancel(step.args["person"])
        elif step.action != "init":
            raise ValueError(f"unknown action {step.action}")

    def observe(self):
        return {
            "seats": list(self.booking.seats),
            "waiting": list(self.booking.waiting),
            "answer": self.answer,
        }


@pytest.fixture
def booking_driver():
    return lambda context: BookingDriver()


test_booking = quint_contract("quint-connect.json", driver="booking_driver")
