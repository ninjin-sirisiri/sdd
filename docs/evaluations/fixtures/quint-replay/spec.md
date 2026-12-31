# 予約とキャンセル待ち

**Quint:** required

再生の見本に使う、小さな予約機能の設計書である。席は2つある。予約すると、席が空いていれば席を取り、空いていなければ待ち行列の最後に並ぶ。取り消しは、席を取った人も、待っている人もできる。

Quint の `arrivals` は、今の予約を、予約した順に並べた名簿である。順番を決まりの中で比べるためだけに使う。本物のコードにはないので、再生では比べない。席と待ち行列の中身と順番、最後の返事は、すべて比べる。

```quint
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
```

`AC-01`: 席を取った人は、いつでも2人以下である。

```quint
  invariant withinCapacity = seats.length() <= 2
  observation seatsAreFull = waiting.length() > 0
```

`AC-02`: 席が空いたら、先に待った人から席を取る。席を取った人と待っている人を続けて並べると、いつでも予約した順になる。

```quint
  invariant firstComeFirstSeated = seats.concat(waiting) == arrivals
  observation twoAreWaiting = waiting.length() == 2
  observation waiterGotSeat = answer == "cancelled" and seats.length() == 2
```

`AC-03`: 同じ人は、席と待ち行列を合わせて1つしか持てない。2つ目の予約は断る。

```quint
  invariant neverTwice = {
    val everyone = seats.concat(waiting)
    everyone.indices().forall(i => everyone.indices().forall(j =>
      i != j implies everyone[i] != everyone[j]))
  }
  observation secondWasRefused = answer == "refused" and seats.length() > 0
}
```
