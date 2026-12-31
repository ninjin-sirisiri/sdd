import { isDeepStrictEqual } from "node:util"
import { defineDriver, run, stateCheck } from "@firfi/quint-connect"
import { z } from "zod"
import { Booking } from "./booking.js"

// `arrivals` exists only in the spec, so it is not compared.
const Observed = z.object({
  seats: z.array(z.string()),
  waiting: z.array(z.string()),
  answer: z.string(),
})
const person = z.string()

// The library fails on an action that is not named here.
const driver = defineDriver({ init: {}, book: { person }, cancel: { person } }, () => {
  const booking = new Booking()
  let answer = "none"
  return {
    init: () => {},
    book: ({ person }) => { answer = booking.book(person) },
    cancel: ({ person }) => { answer = booking.cancel(person) },
    getState: () => ({ seats: [...booking.seats], waiting: [...booking.waiting], answer }),
  }
})

const result = await run({
  spec: "../booking.qnt",
  backend: "typescript",
  nTraces: 100,
  maxSamples: 100,
  maxSteps: 20,
  seed: "1",
  driver,
  stateCheck: stateCheck((raw) => Observed.parse(raw), isDeepStrictEqual),
})
console.log(`replayed ${result.tracesReplayed} traces`)
