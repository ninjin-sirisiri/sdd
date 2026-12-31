// Generated from spec.md by quint-spec. Do not edit.
module booking {
  val PEOPLE = Set("a", "b", "c", "d")

  var seats: List[str]
  var waiting: List[str]
  var answer: str
  var arrivals: List[str]

  def has(people, person) = people.indices().exists(i => people[i] == person)

  action init = all {
    seats' = [], waiting' = [], answer' = "none", arrivals' = [],
  }

  action refuse = all {
    seats' = seats, waiting' = waiting, answer' = "refused", arrivals' = arrivals,
  }

  action book = {
    nondet person = PEOPLE.oneOf()
    if (has(seats, person) or has(waiting, person)) refuse
    else all {
      seats' = if (seats.length() < 2) seats.append(person) else seats,
      waiting' = if (seats.length() < 2) waiting else waiting.append(person),
      answer' = if (seats.length() < 2) "seated" else "waiting",
      arrivals' = arrivals.append(person),
    }
  }

  action cancel = {
    nondet person = PEOPLE.oneOf()
    val others = seats.select(p => p != person)
    val promoted = has(seats, person) and waiting.length() > 0
    if (not(has(seats, person)) and not(has(waiting, person))) refuse
    else all {
      seats' = if (promoted) others.append(waiting[0]) else others,
      waiting' = if (promoted) waiting.tail() else waiting.select(p => p != person),
      answer' = "cancelled", arrivals' = arrivals.select(p => p != person),
    }
  }

  action step = any { book, cancel }
  invariant withinCapacity = seats.length() <= 2
  observation seatsAreFull = waiting.length() > 0
  invariant firstComeFirstSeated = seats.concat(waiting) == arrivals
  observation twoAreWaiting = waiting.length() == 2
  observation waiterGotSeat = answer == "cancelled" and seats.length() == 2
  invariant neverTwice = {
    val everyone = seats.concat(waiting)
    everyone.indices().forall(i => everyone.indices().forall(j =>
      i != j implies everyone[i] != everyone[j]))
  }
  observation secondWasRefused = answer == "refused" and seats.length() > 0
}
