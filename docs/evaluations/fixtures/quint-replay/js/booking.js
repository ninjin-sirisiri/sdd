// A small booking feature. REPLAY_DRIFT breaks one rule on purpose.

const drift = (rule) => process.env.REPLAY_DRIFT === rule

export class Booking {
  seats = []
  waiting = []

  book(person) {
    const known = this.seats.includes(person) || this.waiting.includes(person)
    if (known && !drift("twice")) return "refused"
    if (this.seats.length < (drift("capacity") ? 3 : 2)) {
      this.seats.push(person)
      return "seated"
    }
    this.waiting.push(person)
    return "waiting"
  }

  cancel(person) {
    if (this.seats.includes(person)) {
      this.seats.splice(this.seats.indexOf(person), 1)
      if (this.waiting.length > 0) {
        this.seats.push(drift("order") ? this.waiting.pop() : this.waiting.shift())
      }
    } else if (this.waiting.includes(person)) {
      this.waiting.splice(this.waiting.indexOf(person), 1)
    } else {
      return "refused"
    }
    return "cancelled"
  }
}
