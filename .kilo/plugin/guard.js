// Kilo Code guard: hands each tool call to the shared Python guard before it runs.
// Throwing blocks the call. Prompts for risky but allowed actions are in ../kilo.jsonc.
import { spawnSync } from "node:child_process"
import { fileURLToPath } from "node:url"

const root = fileURLToPath(new URL("../../", import.meta.url))
const command = "uv run --no-project --quiet python .claude/hooks/agent_adapter.py kilo"

const server = async () => ({
  "tool.execute.before": async (input, output) => {
    const result = spawnSync(command, {
      cwd: root,
      shell: true,
      encoding: "utf-8",
      input: JSON.stringify({ tool: input.tool, args: output.args }),
      timeout: 15000,
    })
    // Fail closed: a guard that could not run blocks the call too.
    if (result.status !== 0) {
      throw new Error(result.stderr?.trim() || "Guardrail: the command guard could not run.")
    }
  },
})

export default { id: "command-guard", server }
