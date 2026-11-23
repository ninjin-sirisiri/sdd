// Read-only model of OpenCode v2.2.7's packages/util/src/patch.ts. Keep
// matching order, EOF behavior and BOM handling in sync with that executor.

type Chunk = { old: string[]; next: string[]; context?: string; eof?: boolean }
export type Hunk =
  | { type: "add"; path: string; content: string }
  | { type: "delete"; path: string }
  | { type: "update"; path: string; move?: string; chunks: Chunk[] }

const header = /^\*\*\* (Add|Delete|Update) File: /
const boundary = (line: string) => line === "*** End Patch" || header.test(line)
const contextLine = (line: string) => line === "@@" || line.startsWith("@@ ")

export function parsePatch(text: string): Hunk[] {
  const input = text.trim()
  const unwrapped = input.match(/^(?:cat\s+)?<<(['"]?)(\w+)\1\s*\n([\s\S]*?)\n\2\s*$/)?.[3] ?? input
  const lines = unwrapped.split("\n").map((line) => line.replace(/\r$/, ""))
  const end = lines.length - 1
  if (lines[0]?.trim() !== "*** Begin Patch" || lines[end]?.trim() !== "*** End Patch") {
    throw new Error("expected *** Begin Patch and *** End Patch boundaries")
  }
  const hunks: Hunk[] = []
  let i = 1
  if (/^\*\*\* Environment ID:\s*\S/.test(lines[i]?.trim() ?? "")) i++
  while (i < end) {
    const line = lines[i++]!.trim()
    const match = line.match(header)
    if (!match) throw new Error(`unexpected patch header: ${line}`)
    const path = line.slice(match[0].length).trim()
    if (match[1] === "Add") {
      const content: string[] = []
      while (i < end && !boundary(lines[i]!.trim())) {
        const added = lines[i++]!
        if (!added.startsWith("+")) throw new Error(`${path}: expected '+' in Add File`)
        content.push(added.slice(1))
      }
      const joined = content.join("\n")
      hunks.push({ type: "add", path, content: !joined || joined.endsWith("\n") ? joined : joined + "\n" })
      continue
    }
    if (match[1] === "Delete") {
      hunks.push({ type: "delete", path })
      continue
    }
    while (lines[i]?.trimEnd() === "*** End of File") i++
    let move: string | undefined
    const moveLine = lines[i]?.trimEnd()
    if (moveLine === "*** Move to:" || moveLine?.startsWith("*** Move to: ")) {
      move = moveLine.slice("*** Move to: ".length).trim()
      if (!move) throw new Error(`${path}: empty move destination`)
      i++
    }
    const chunks: Chunk[] = []
    let chunk: Chunk | undefined
    const populated = () => chunk && (chunk.old.length || chunk.next.length)
    while (i < end) {
      const body = lines[i++]!
      const marker = body.trimEnd()
      if (chunk?.eof && !marker) continue
      if (boundary(marker)) {
        i--
        break
      }
      if (marker === "*** End of File" && !chunk?.eof) {
        if (chunk && !populated()) throw new Error(`${path}: empty update chunk`)
        if (chunk) chunk.eof = true
        continue
      }
      if (contextLine(marker)) {
        if (chunk && !populated()) throw new Error(`${path}: empty update chunk`)
        chunk = { old: [], next: [], context: marker.slice(3) }
        chunks.push(chunk)
        continue
      }
      if (chunk?.eof || (body && !" +-".includes(body[0]!))) {
        throw new Error(`${path}: unexpected update line ${i}`)
      }
      if (!chunk) chunks.push(chunk = { old: [], next: [] })
      if (!body.startsWith("+")) chunk.old.push(body.slice(1))
      if (!body.startsWith("-")) chunk.next.push(body.slice(1))
    }
    if (!populated()) throw new Error(`${path}: empty update chunk`)
    hunks.push({ type: "update", path, move, chunks })
  }
  return hunks
}

const normalize = (line: string) => line.trim()
  .replace(/[‘’‚‛]/g, "'").replace(/[“”„‟]/g, '"').replace(/[‐‑‒–—―−]/g, "-")
  .replace(/[\u00A0\u2002-\u200A\u202F\u205F\u3000]/g, " ")

function seek(lines: string[], pattern: string[], start: number, eof = false) {
  if (!pattern.length) return -1
  const last = lines.length - pattern.length
  if (last < start) return -1
  for (const transform of [(line: string) => line, (line: string) => line.trimEnd(), (line: string) => line.trim(), normalize]) {
    for (let offset = eof ? last : start; offset <= last; offset++) {
      if (pattern.every((line, j) => transform(lines[offset + j]!) === transform(line))) return offset
    }
  }
  return -1
}

export const hasBom = (text: string) => text.startsWith("\uFEFF")
export const stripBom = (text: string) => text.replace(/^\uFEFF+/, "")
export const joinBom = (text: string, bom: boolean) => (bom ? "\uFEFF" : "") + stripBom(text)

export function derivePatch(hunk: Extract<Hunk, { type: "update" }>, original: string): string {
  const lines = stripBom(original).split("\n")
  if (lines.at(-1) === "") lines.pop()
  let start = 0
  const replacements: [number, number, string[]][] = []
  for (const chunk of hunk.chunks) {
    if (chunk.context) {
      start = seek(lines, [chunk.context], start) + 1
      if (!start) throw new Error(`${hunk.path}: cannot find patch context ${chunk.context}`)
    }
    let { old, next } = chunk
    if (!old.length) {
      replacements.push([lines.length, 0, next])
      continue
    }
    let found = seek(lines, old, start, chunk.eof)
    if (found === -1 && old.at(-1) === "") {
      old = old.slice(0, -1)
      if (next.at(-1) === "") next = next.slice(0, -1)
      found = seek(lines, old, start, chunk.eof)
    }
    if (found === -1) throw new Error(`${hunk.path}: cannot find expected patch lines`)
    replacements.push([found, old.length, next])
    start = found + old.length
  }
  for (const [at, count, next] of replacements.sort((a, b) => a[0] - b[0]).reverse()) {
    lines.splice(at, count, ...next)
  }
  if (lines.at(-1) !== "") lines.push("")
  const next = lines.join("\n")
  return joinBom(next, hasBom(original) || hasBom(next))
}
