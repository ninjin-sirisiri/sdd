"""A line of waiting people, as docs/waitlist-spec.md of the two cases describes it."""

LIMIT = 10
MOST_CALLS = 3


class Waitlist:
    def __init__(self):
        self._line = []
        self._called = None
        self._since = 0
        self._calls = {}

    def _settle(self, now):
        name = self._called
        if name is None or now - self._since <= LIMIT:
            return
        self._called = None
        self._line.remove(name)
        if self._calls[name] >= MOST_CALLS:
            del self._calls[name]
        else:
            self._line.append(name)

    def join(self, name, now):
        self._settle(now)
        if name in self._line:
            return False
        self._line.append(name)
        return True

    def call(self, now):
        self._settle(now)
        if self._called is not None or not self._line:
            return None
        self._called = self._line[0]
        self._since = now
        self._calls[self._called] = self._calls.get(self._called, 0) + 1
        return self._called

    def answer(self, name, now):
        self._settle(now)
        if self._called != name:
            return False
        self._called = None
        self._line.remove(name)
        del self._calls[name]
        return True

    def leave(self, name, now):
        self._settle(now)
        if name not in self._line:
            return False
        self._line.remove(name)
        if self._called == name:
            self._called = None
        if self._calls.get(name) == MOST_CALLS:
            del self._calls[name]
        return True

    def line(self, now):
        self._settle(now)
        return list(self._line)
