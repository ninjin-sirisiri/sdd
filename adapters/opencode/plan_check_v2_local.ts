import { execFile } from "node:child_process"
import { fileURLToPath } from "node:url"
import { createPlanCheckV2Plugin, type PlanCheckState } from "./plan_check_v2_plugin.ts"

const bridge = fileURLToPath(new URL("../../scripts/sdd-plan-check-opencode", import.meta.url))

export default createPlanCheckV2Plugin({
  loadState(checkout) {
    return new Promise<PlanCheckState>((resolve, reject) => {
      execFile("python3", ["-B", bridge, "--state"], { cwd: checkout, timeout: 10_000, maxBuffer: 1024 * 1024 },
        (error, stdout, stderr) => {
          if (error) return reject(new Error(stderr.trim() || error.message))
          try {
            resolve(JSON.parse(stdout))
          } catch {
            reject(new Error("unexpected plan check state response"))
          }
        })
    })
  },
})
