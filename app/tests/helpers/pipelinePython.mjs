import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { join } from 'node:path'

const root = fileURLToPath(new URL('../../../', import.meta.url))

export function pipelineJson(code) {
  return JSON.parse(execFileSync(process.env.PYTHON || join(root, '.venv/bin/python'), ['-c', code], {
    cwd: root,
    env: { ...process.env, PYTHONPATH: join(root, 'pipeline') },
    encoding: 'utf8',
  }))
}
