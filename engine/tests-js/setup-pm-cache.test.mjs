import { existsSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { load } from 'js-yaml'
import { expect, it } from 'vitest'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const workflowPath = path.join(root, '.github/workflows/quality.yml')
const workflow = load(readFileSync(workflowPath, 'utf8'))

it('keeps the active CI workflow and reviewed actions under the repository root', () => {
  expect(existsSync(path.join(root, 'engine/.github'))).toBe(false)
  expect(workflow.permissions).toEqual({ contents: 'read' })

  const uses = Object.values(workflow.jobs).flatMap(job => (job.steps ?? [])
    .map(step => step.uses)
    .filter(Boolean))
  expect(uses.length).toBeGreaterThan(0)
  for (const reference of uses) {
    expect(reference).toMatch(/^[^@]+@[0-9a-f]{40}$/)
    expect(reference).not.toMatch(/^\.\//)
  }
})

it('does not restore or save caches through the retired engine setup action', () => {
  const steps = Object.values(workflow.jobs).flatMap(job => job.steps ?? [])

  expect(steps.some(step => step.uses?.startsWith('./.github/actions/'))).toBe(false)
  expect(steps.some(step => step.uses?.startsWith('actions/cache'))).toBe(false)
  expect(existsSync(path.join(root, 'engine/.github/actions/setup-pm/action.yml'))).toBe(false)
})
