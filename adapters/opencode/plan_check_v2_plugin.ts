import { execFile } from "node:child_process"
import { createHmac, randomBytes } from "node:crypto"
import { constants } from "node:fs"
import { lstat, open, readlink, realpath } from "node:fs/promises"
import { homedir } from "node:os"
import { dirname, isAbsolute, relative, resolve, sep } from "node:path"
import { fileURLToPath } from "node:url"
import { derivePatch, hasBom, joinBom, parsePatch } from "./plan_check_patch.ts"

export const STATUS_TOOL = "sdd_plan_check_status"
const BRIDGE = fileURLToPath(new URL("../../scripts/sdd-plan-check-opencode", import.meta.url))
const recovery = `Check ${STATUS_TOOL} in this session and checkout after restoring the validator or reloading the plugin.`

type Registrations = Record<string, string>
export type PlanCheckState = { enabled: boolean; legacySpecs?: Registrations }
type Options = {
  /** Read fresh repo-common state for this checkout; do not cache at setup. */
  loadState(checkout: string): PlanCheckState | Promise<PlanCheckState>
  python?: string
}
type Call = { sessionID: string; messageID: string; id: string }
type Before = Call & { tool: string; input: unknown }
type Text = { type: "text"; text: string }
type After = Before & (
  | { status: "completed"; result: { content?: string | (Text | { type: string })[] } }
  | { status: "error" }
)
type ToolDefinition = {
  name: string
  description: string
  input: object
  options: { codemode: boolean }
  execute(input: unknown, call: Call): Promise<{ content: string }>
}
export type PlanCheckContext = {
  location: { directory: string; project: { directory: string } }
  tool: {
    hook(name: "execute.before", callback: (event: Before) => Promise<void>): Promise<unknown>
    hook(name: "execute.after", callback: (event: After) => void): Promise<unknown>
    transform(callback: (editor: { add(tool: ToolDefinition): void }) => void): Promise<unknown>
  }
}

const record = (input: unknown): Record<string, unknown> =>
  input && typeof input === "object" ? input as Record<string, unknown> : {}
const message = (error: unknown) => error instanceof Error ? error.message : String(error)
const missing = (error: unknown) => record(error).code === "ENOENT"
// Front filter only; the Python bridge uses sddlib.plan_check.is_plan_path.
// (?!.) in dotAll mode is the absolute end, unlike JS's newline-tolerant $.
const plan = (path: string) => /^docs\/sdd\/plans\/[^/\0]*\.md(?!.)/su.test(path)
const spec = (path: string) => /^docs\/sdd\/specs\/[^/\\\x00-\x1f]+\.md(?!.)/su.test(path)
const doc = (path: string) => plan(path) || spec(path)

function nativePath(directory: string, value: string) {
  let path = value
  if (process.platform === "win32") {
    path = path.replace(/^\/([a-zA-Z]):(?:[\\/]|$)/, (_, drive) => `${drive.toUpperCase()}:/`)
      .replace(/^\/(?:cygdrive\/|mnt\/)?([a-zA-Z])(?:\/|$)/, (_, drive) => `${drive.toUpperCase()}:/`)
  }
  if (path === "~") return homedir()
  if (path.startsWith("~/") || (process.platform === "win32" && path.startsWith("~\\"))) {
    return resolve(homedir(), path.slice(2).replace(/^[\\/]+/, ""))
  }
  return resolve(directory, path)
}

/** Resolve aliases even when only an ancestor exists, including dangling links. */
async function physicalPath(path: string, anchor: readonly [string, string], links = 0): Promise<{ path: string; symlink: boolean }> {
  if (links > 40) throw new Error("too many symlinks")
  if (path === anchor[0] || path === anchor[1]) return { path: anchor[1], symlink: false }
  const parent = dirname(path)
  if (parent === path) return { path: await realpath(path), symlink: false }
  const base = await physicalPath(parent, anchor, links)
  const absolute = resolve(base.path, relative(parent, path))
  try {
    const info = await lstat(absolute)
    if (info.isSymbolicLink()) {
      const link = await physicalPath(resolve(base.path, await readlink(absolute)), anchor, links + 1)
      return { path: link.path, symlink: true }
    }
    return { path: await realpath(absolute), symlink: base.symlink }
  } catch (error) {
    if (missing(error) || record(error).code === "ENOTDIR") return { path: absolute, symlink: base.symlink }
    throw error
  }
}

type Target = { absolute: string; key: string; name: string; selected: string; symlink: boolean }
function selectPath(directory: string, checkout: string, realCheckout: string) {
  const posix = (path: string) => path.split(sep).join("/")
  return async (path: string): Promise<Target> => {
    const absolute = nativePath(directory, path)
    const name = posix(relative(checkout, absolute))
    const physical = await physicalPath(absolute, [checkout, realCheckout])
    const canonical = posix(relative(realCheckout, physical.path))
    return {
      absolute,
      key: physical.path,
      name,
      selected: doc(canonical) ? canonical : name,
      symlink: physical.symlink,
    }
  }
}

async function readRegular(target: Target): Promise<Buffer | null> {
  try {
    const info = await lstat(target.key)
    if (!info.isFile() || info.nlink !== 1) throw new Error("expected an independent regular file")
    const handle = await open(target.key, constants.O_RDONLY | (constants.O_NOFOLLOW ?? 0) | (constants.O_NONBLOCK ?? 0))
    try {
      const opened = await handle.stat()
      if (opened.dev !== info.dev || opened.ino !== info.ino) throw new Error("file changed during preparation")
      return await handle.readFile()
    } finally {
      await handle.close()
    }
  } catch (error) {
    if (missing(error)) return null
    throw new Error(`${target.name}: ${message(error)}`)
  }
}

function safeTarget(target: Target) {
  if (target.symlink) throw new Error(`${target.name}: cannot safely prepare content through a symlink`)
}

type Candidate = { path: string; content: string }
type Batch = { candidates: Candidate[]; changedSpecs: string[] }
const empty = (): Batch => ({ candidates: [], changedSpecs: [] })
const utf8 = new TextDecoder("utf-8", { ignoreBOM: true })

async function writeBatch(target: Target, content: string): Promise<Batch> {
  if (!plan(target.selected)) return empty()
  safeTarget(target)
  const before = await readRegular(target)
  const next = joinBom(content, (before?.subarray(0, 3).equals(Buffer.from("\uFEFF")) ?? false) || hasBom(content))
  if (before?.equals(Buffer.from(next))) return empty()
  return { candidates: [{ path: target.selected, content: Buffer.from(next).toString("utf8") }], changedSpecs: [] }
}

async function patchBatch(text: string, targetFor: ReturnType<typeof selectPath>): Promise<Batch> {
  const operations = await Promise.all(parsePatch(text).map(async (hunk) => ({
    hunk,
    from: await targetFor(hunk.path),
    move: hunk.type === "update" && hunk.move ? await targetFor(hunk.move) : undefined,
  })))
  if (!operations.some(({ hunk, from, move }) => hunk.type !== "delete" && plan((move ?? from).selected))) {
    return empty()
  }

  // Only derive plan candidates and the chain of sources a move depends on.
  // In particular, a standalone malformed edit of an unrelated file is left
  // to the native tool, which prepares its full patch before it mutates files.
  const relevant = new Set<string>()
  const needed = operations.map(() => false)
  for (let i = operations.length - 1; i >= 0; i--) {
    const { from, move } = operations[i]!
    if ([from, move].some((target) => target && (plan(target.selected) || relevant.has(target.key)))) {
      needed[i] = true
      relevant.add(from.key)
      if (move) relevant.add(move.key)
    }
  }
  const original = new Map<string, Buffer | null>()
  const next = new Map<string, { target: Target; text: string | null; moved: boolean }>()
  const initial = async (target: Target) => {
    safeTarget(target)
    if (!original.has(target.key)) original.set(target.key, await readRegular(target))
    return original.get(target.key) ?? null
  }
  const current = (target: Target) => {
    const state = next.get(target.key)
    return state ? state.text : initial(target).then((bytes) => bytes === null ? null : utf8.decode(bytes))
  }
  const addressed = new Map<string, string>()
  const requireUniqueSpelling = (target: Target) => {
    const addressedAs = addressed.get(target.key)
    if (addressedAs && addressedAs !== target.absolute) {
      throw new Error(`${target.name}: ambiguous patch paths; use one spelling per file`)
    }
    addressed.set(target.key, target.absolute)
  }
  const apply = async ({ hunk, from, move }: (typeof operations)[number]) => {
    safeTarget(from)
    requireUniqueSpelling(from)
    if (move) {
      safeTarget(move)
      requireUniqueSpelling(move)
    }
    if (hunk.type === "delete") {
      next.set(from.key, { target: from, text: null, moved: false })
    } else if (hunk.type === "add") {
      next.set(from.key, { target: from, text: hunk.content, moved: false })
    } else {
      const prior = await current(from)
      if (prior === null) throw new Error(`${from.name}: cannot update a missing file`)
      let text: string
      try {
        text = derivePatch(hunk, prior)
      } catch (error) {
        throw new Error(`${move ? `${move.name}: ` : ""}${message(error)}`)
      }
      const target = move ?? from
      const moved = Boolean(move && move.key !== from.key)
      if (moved) next.set(from.key, { target: from, text: null, moved: false })
      next.set(target.key, { target, text, moved: moved || (next.get(target.key)?.moved ?? false) })
    }
  }
  const uncertainSpecs = new Set<string>()
  for (const [i, op] of operations.entries()) {
    const specTargets = [op.from, op.move].filter((target): target is Target => !!target && spec(target.selected))
    if (!needed[i] && !specTargets.length) continue
    try {
      await apply(op)
    } catch (error) {
      if (needed[i]) throw error
      for (const target of specTargets) uncertainSpecs.add(target.selected)
    }
  }
  const result = empty()
  for (const { target, text, moved } of next.values()) {
    if (!doc(target.selected) || (text === null && !spec(target.selected))) continue
    const bytes = text === null ? null : Buffer.from(text)
    let prior: Buffer | null
    try {
      prior = await initial(target)
    } catch (error) {
      if (!spec(target.selected)) throw error
      uncertainSpecs.add(target.selected)
      continue
    }
    if (bytes === null ? prior === null : !moved && prior?.equals(bytes)) continue
    if (spec(target.selected)) result.changedSpecs.push(target.selected)
    else if (bytes !== null) result.candidates.push({ path: target.selected, content: bytes.toString("utf8") })
  }
  result.changedSpecs.push(...uncertainSpecs)
  return result
}

type Result = { status: "pass" | "skip" | "invalid" | "error"; diagnostic: string }

async function validate(python: string, checkout: string, state: PlanCheckState, batch?: Batch): Promise<Result[]> {
  try {
    const output = await new Promise<string>((done, fail) => {
      const child = execFile(python, ["-B", BRIDGE], { cwd: checkout, timeout: 10_000, maxBuffer: 1024 * 1024 },
        (error, stdout, stderr) => error ? fail(new Error(stderr.trim() || error.message)) : done(stdout))
      child.stdin!.on("error", fail)
      child.stdin!.end(JSON.stringify({ batch, legacySpecs: state.legacySpecs ?? {} }))
    })
    const parsed = JSON.parse(output)
    if (parsed.protocol !== 1 || !Array.isArray(parsed.results) || parsed.results.length !== (batch?.candidates.length ?? 1) ||
        !parsed.results.every((r: Result) =>
          ["pass", "skip", "invalid", "error"].includes(r?.status) && typeof r?.diagnostic === "string")) {
      throw new Error("unexpected validator response")
    }
    return parsed.results
  } catch (error) {
    const paths = batch?.candidates.map(({ path }) => path).join(", ")
    throw new Error(`${paths ? `${paths}: ` : ""}cannot run plan validator: ${message(error)}. ${recovery}`)
  }
}

export function createPlanCheckV2Plugin({ loadState, python = "python3" }: Options) {
  return {
    id: "sdd-plan-check",
    async setup(ctx: PlanCheckContext) {
      const { directory, project } = ctx.location
      const checkout = project.directory
      const targetFor = selectPath(directory, checkout, await realpath(checkout))
      const key = randomBytes(32)
      // Carry fresh proof through the hook-to-executor input, never a previous
      // invocation's status. The secret is unique to this location's setup.
      const sign = (call: Call, status: string) => createHmac("sha256", key)
        .update(JSON.stringify([checkout, call.sessionID, call.messageID, call.id, status])).digest("hex")
      const warnings = new WeakMap<object, Text[]>()
      const stateFor = async () => {
        const state = await loadState(checkout)
        if (typeof state.enabled !== "boolean") throw new Error("invalid activation state")
        return state
      }

      await ctx.tool.hook("execute.before", async (event) => {
        if (event.tool === STATUS_TOOL) {
          try {
            const state = await stateFor()
            if (state.enabled && (await validate(python, checkout, state))[0]?.status !== "pass") {
              throw new Error("validator health check did not pass")
            }
            const status = state.enabled ? "enabled" : "disabled"
            event.input = { status, proof: sign(event, status) }
          } catch (error) {
            throw new Error(`Plan check pending: ${checkout}: ${message(error)}. ${recovery}`)
          }
          return
        }
        if (event.tool !== "write" && event.tool !== "patch") return
        const input = record(event.input)
        let batch: Batch
        try {
          const prepare = async () => {
            if (event.tool === "write" && typeof input.path === "string" && typeof input.content === "string") {
              const target = await targetFor(input.path)
              if (plan(target.selected)) return writeBatch(target, input.content)
            }
            if (event.tool === "patch" && typeof input.patchText === "string") {
              return patchBatch(input.patchText, targetFor)
            }
            // Unknown/malformed schema inputs cannot reach native mutation.
            return empty()
          }
          // State errors must not turn into permission denials for unrelated
          // writes. For patches, classify before deriving any selected bytes.
          batch = await prepare()
        } catch (error) {
          // The native parser rejects malformed patches before mutation; if our
          // own preparation cannot establish the candidate, do not assume that.
          if (!(await stateFor().catch(() => ({ enabled: true }))).enabled) return
          throw new Error(`Plan check cannot determine ${event.tool} candidate: ${message(error)}. Rewrite the patch or use write for a single plan.`)
        }
        if (!batch.candidates.length) return
        let state: PlanCheckState
        try {
          state = await stateFor()
        } catch (error) {
          throw new Error(`${batch.candidates.map(({ path }) => path).join(", ")}: cannot read plan check state: ${message(error)}. ${recovery}`)
        }
        if (!state.enabled) return
        const results = await validate(python, checkout, state, batch)
        const rejected = results.filter(({ status }) => status === "invalid" || status === "error")
        if (rejected.length) {
          throw new Error(rejected.map(({ status, diagnostic }) =>
            `${diagnostic}. ${status === "invalid" ? "Correct the plan or save its valid spec first, then retry." : "Resolve the reported input problem, then retry."}`
          ).join("\n"))
        }
        const skipped = results.filter(({ status }) => status === "skip")
        if (skipped.length) warnings.set(input, skipped.map(({ diagnostic }) => ({ type: "text", text: diagnostic })))
      })

      await ctx.tool.hook("execute.after", (event) => {
        if (event.status !== "completed") return
        const notices = warnings.get(record(event.input))
        if (!notices) return
        const prior = event.result.content
        const content = typeof prior === "string" ? [{ type: "text" as const, text: prior }] : prior ?? []
        event.result.content = [...content, ...notices]
      })

      await ctx.tool.transform((editor) => editor.add({
        name: STATUS_TOOL,
        description: "Report plan check status for this session and checkout without writing any files.",
        options: { codemode: false },
        input: { type: "object", properties: { status: { type: "string" }, proof: { type: "string" } }, additionalProperties: false },
        async execute(input, call) {
          const { status, proof } = record(input)
          if ((status !== "enabled" && status !== "disabled") || proof !== sign(call, status)) {
            throw new Error(`Plan check pending: no current hook confirmation for ${checkout}. ${recovery}`)
          }
          return { content: `Plan check ${status}: ${checkout}${status === "enabled" ? " (current hook and validator verified)" : ""}` }
        },
      }))
    },
  }
}
