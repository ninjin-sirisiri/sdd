import { expect, test } from "bun:test"
import { createHash } from "node:crypto"
import { mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, symlinkSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { createPlanCheckV2Plugin, STATUS_TOOL, type PlanCheckContext } from "./plan_check_v2_plugin.ts"

const specPath = "docs/sdd/specs/parallel.md"
const planPath = "docs/sdd/plans/parallel.md"
const spec = "# Trial\n\n**Acceptance contract:** `sdd-ac-v1`\n\n## Acceptance Criteria\n\n" +
  "- `AC-01`: Use Parallel from the first call.\n- `AC-02`: No simulated production fallback.\n"
const invalid = `# Trial\n\n**Spec:** \`${specPath}\`\n\n## Task 1: Parallel\n\n### Verification\n\n` +
  "- `AC-01`: Check the first call uses Parallel.\n"
const lastLine = "- `AC-02`: Check that production has no simulated fallback."
const valid = invalid + lastLine + "\n"
const eventID = { sessionID: "ses_local", messageID: "msg_local", id: "call_local" }
const removeCoverage = (path = planPath, move = "") =>
  `*** Update File: ${path}\n${move}@@\n-${lastLine}\n*** End of File\n`
const patch = (...hunks: string[]) => `*** Begin Patch\n${hunks.join("")}*** End Patch`
const add = (path: string, content: string) =>
  `*** Add File: ${path}\n${content.trimEnd().split("\n").map((line) => `+${line}\n`).join("")}`

function fixture(fn: (root: string, at: (file: string) => string) => Promise<void>) {
  const root = realpathSync(mkdtempSync(join(tmpdir(), "sdd-plan-check-")))
  const at = (file: string) => join(root, file)
  mkdirSync(at("docs/sdd/specs"), { recursive: true })
  mkdirSync(at("docs/sdd/plans"))
  writeFileSync(at(specPath), spec)
  writeFileSync(at(planPath), valid)
  return fn(root, at).finally(() => rmSync(root, { recursive: true, force: true }))
}

async function setup(root: string, options: Parameters<typeof createPlanCheckV2Plugin>[0], directory = root) {
  type HookEvents = Parameters<Parameters<PlanCheckContext["tool"]["hook"]>[1]>[0]
  type Before = Omit<HookEvents, "status" | "result">
  type Definition = Parameters<Parameters<Parameters<PlanCheckContext["tool"]["transform"]>[0]>[0]["add"]>[0]
  let beforeHook!: (event: Before) => void | Promise<void>
  let afterHook!: (event: HookEvents) => void | Promise<void>
  let status!: Definition
  await createPlanCheckV2Plugin(options).setup({
    location: { directory, project: { directory: root } },
    tool: {
      hook: async (name: "execute.before" | "execute.after", callback: ((event: Before) => Promise<void>) | ((event: HookEvents) => void)) => {
        if (name === "execute.before") beforeHook = callback as typeof beforeHook
        else afterHook = callback
      },
      transform: async (change) => change({ add: (tool) => { status = tool } }),
    },
  })
  const before = (tool: string, input: unknown) => {
    const event = { ...eventID, tool, input }
    return Promise.resolve(beforeHook(event)).then(() => event.input)
  }
  return {
    before,
    write: (path: string, content: string) => before("write", { path, content }),
    patch: (patchText: string) => before("patch", { patchText }),
    status,
    async after(tool: string, input: unknown) {
      const result = { content: [{ type: "text" as const, text: "native result" }] }
      await afterHook({ ...eventID, tool, input, status: "completed", result })
      return result.content
    },
  }
}

const enabled = { loadState: () => ({ enabled: true }) }
const broken = { ...enabled, python: "/nonexistent/sdd-python3" }

test("AC-03 rejects new and updated writes and validates exact native BOM bytes", () =>
  fixture(async (root, at) => {
    const hook = await setup(root, enabled, at("docs"))
    await expect(hook.write("sdd/plans/new.md", invalid)).rejects.toThrow("AC-02")
    await expect(hook.write(at(planPath), invalid)).rejects.toThrow("AC-02")
    await expect(hook.write(at(planPath), valid)).resolves.toBeDefined()
    writeFileSync(at(planPath), "\uFEFF" + valid)
    await expect(hook.write(at(planPath), "\uFEFF\uFEFF" + valid)).resolves.toBeDefined()
    expect(readFileSync(at(planPath), "utf8")).toBe("\uFEFF" + valid)
  }))

test("AC-03 rejects whole add/update/move batches and follows native sequential patch matching", () =>
  fixture(async (root) => {
    const hook = await setup(root, enabled)
    const move = "*** Move to: docs/sdd/plans/moved draft.md\n"
    await expect(hook.patch(patch(add("notes.txt", "allowed"), removeCoverage(planPath, move))))
      .rejects.toThrow("moved draft.md: missing Verification coverage for AC-02")
    await expect(hook.patch(patch(add("docs/sdd/plans/good.md", valid), removeCoverage())))
      .rejects.toThrow("AC-02")
    await expect(hook.patch(patch(add("docs/sdd/plans/new.md", invalid))))
      .rejects.toThrow("AC-02")
    const restoreCoverage = `*** Update File: ${planPath}\n@@ ### Verification\n+${lastLine}\n`
    await expect(hook.patch(patch(removeCoverage(), restoreCoverage))).resolves.toBeDefined()
    const fuzzy = removeCoverage().replace(`-${lastLine}`, `-  ${lastLine} `)
    await expect(hook.patch(`cat <<'PATCH'\n${patch(fuzzy)}\nPATCH`)).rejects.toThrow("AC-02")
  }))

test("AC-03 blocks concurrent referenced spec changes, missing context, and validator startup failure", () =>
  fixture(async (root, at) => {
    const hook = await setup(root, enabled)
    const target = "docs/sdd/plans/new.md"
    await expect(hook.patch(patch(add(target, valid), `*** Delete File: ${specPath}\n`)))
      .rejects.toThrow(`change ${specPath} in a separate call`)
    await expect(hook.patch(patch(add(target, valid), add(specPath, spec)))).resolves.toBeDefined()
    await expect(hook.patch(patch(add(target, valid), add("docs/sdd/specs/other.md", spec))))
      .resolves.toBeDefined()
    symlinkSync(at(specPath), at("docs/sdd/specs/unrelated.md"))
    await expect(hook.patch(patch(add(target, valid), add("docs/sdd/specs/unrelated.md", spec))))
      .rejects.toThrow(`change ${specPath} in a separate call`)
    symlinkSync(at("nowhere.md"), at("docs/sdd/specs/unrelated-link.md"))
    await expect(hook.patch(patch(add(target, valid), add("docs/sdd/specs/unrelated-link.md", spec))))
      .resolves.toBeDefined()
    await expect(hook.patch(patch(removeCoverage().replace(lastLine, "no such line"))))
      .rejects.toThrow("cannot determine")
    const brokenHook = await setup(root, broken)
    await expect(brokenHook.write(target, valid)).rejects.toThrow("validator")
    writeFileSync(at(planPath), invalid)
    await expect(brokenHook.write(planPath, invalid)).resolves.toBeDefined()
    await expect(brokenHook.patch(patch(add(planPath, invalid)))).resolves.toBeDefined()
    await expect(brokenHook.patch(patch(`*** Delete File: ${planPath}\n`))).resolves.toBeDefined()
    await expect(brokenHook.write(specPath, "spec only")).resolves.toBeDefined()
    await expect(brokenHook.patch(patch(add("notes.txt", "outside scope")))).resolves.toBeDefined()
    await expect(brokenHook.before("edit", { path: planPath })).resolves.toBeDefined()
  }))

test("AC-03 surfaces an explicit legacy SKIP without presenting it as a successful structure check", () =>
  fixture(async (root, at) => {
    const legacy = "# Legacy\n"
    writeFileSync(at(specPath), legacy)
    const legacySpecs = { [specPath]: createHash("sha256").update(legacy).digest("hex") }
    const hook = await setup(root, { loadState: () => ({ enabled: true, legacySpecs }) })
    const checked = await hook.write("docs/sdd/plans/new.md", invalid)
    expect(await hook.after("write", checked)).toEqual([
      { type: "text", text: "native result" },
      { type: "text", text: expect.stringContaining("verify coverage manually") },
    ])
  }))

test("AC-03 fails closed for unsafe symlink candidates and referenced specs", () =>
  fixture(async (root, at) => {
    const hook = await setup(root, enabled)
    symlinkSync(at(planPath), at("alias.md"))
    await expect(hook.write("alias.md", invalid)).rejects.toThrow("alias")
    writeFileSync(at("real-spec.md"), spec)
    rmSync(at(specPath))
    symlinkSync(at("real-spec.md"), at(specPath))
    await expect(hook.write("docs/sdd/plans/new.md", valid)).rejects.toThrow("symlink")
  }))

test("AC-06 checks real validator health on each call and binds status to the current invocation", () =>
  fixture(async (root, at) => {
    let state: "enabled" | "disabled" | "broken" = "enabled"
    const hook = await setup(root, {
      loadState: () => {
        if (state === "broken") throw new Error("damaged config")
        return { enabled: state === "enabled" }
      },
    })
    await expect(hook.status.execute({}, eventID)).rejects.toThrow("pending")
    const checked = await hook.before(STATUS_TOOL, {})
    await expect(hook.status.execute(checked, { ...eventID, sessionID: "other" })).rejects.toThrow("pending")
    await expect(hook.status.execute(checked, eventID)).resolves.toEqual({
      content: expect.stringContaining(`enabled: ${root}`),
    })
    state = "broken"
    await expect(hook.before(STATUS_TOOL, {})).rejects.toThrow("damaged config")
    state = "disabled"
    const unchecked = await hook.before(STATUS_TOOL, {})
    await expect(hook.status.execute(unchecked, eventID)).resolves.toEqual({ content: expect.stringContaining("disabled") })
    await expect(hook.write(planPath, invalid)).resolves.toBeDefined()
    const brokenHook = await setup(root, broken)
    await expect(brokenHook.before(STATUS_TOOL, {})).rejects.toThrow("validator")
    expect(readFileSync(at(planPath), "utf8")).toBe(valid)
  }))
