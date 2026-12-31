"""A small booking feature. ``REPLAY_DRIFT`` breaks one rule on purpose."""

import os


def drift(rule):
    return os.environ.get("REPLAY_DRIFT") == rule


class Booking:
    def __init__(self):
        self.seats = []
        self.waiting = []

    def book(self, person):
        if person in self.seats + self.waiting and not drift("twice"):
            return "refused"
        if len(self.seats) < (3 if drift("capacity") else 2):
            self.seats.append(person)
            return "seated"
        self.waiting.append(person)
        return "waiting"

    def cancel(self, person):
        if person in self.seats:
            self.seats.remove(person)
            if self.waiting:
                self.seats.append(self.waiting.pop(-1 if drift("order") else 0))
        elif person in self.waiting:
            self.waiting.remove(person)
        else:
            return "refused"
        return "cancelled"
