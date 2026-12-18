import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { load } from 'js-yaml'
import { expect, it } from 'vitest'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const workflow = load(readFileSync(path.join(root, '.github/workflows/quality.yml'), 'utf8'))

it('prepares CI Python from the pinned interpreter and uv version', () => {
  const steps = Object.values(workflow.jobs).flatMap(job => job.steps ?? [])
  const python = steps.find(step => step.name === 'Set up Python')
  const uv = steps.find(step => step.name === 'Set up uv')
  const install = steps.find(step => step.name === 'Install locked Hermes development and test dependencies')

  expect(python?.uses).toMatch(/^actions\/setup-python@[0-9a-f]{40}$/)
  expect(python?.with?.['python-version']).toBe('3.14')
  expect(uv?.uses).toMatch(/^astral-sh\/setup-uv@[0-9a-f]{40}$/)
  expect(uv?.with).toEqual({ version: '0.13.12', 'enable-cache': false })
  expect(install?.['working-directory']).toBe('engine')
  expect(install?.run).toContain('uv sync --locked')
  expect(install?.run).toContain('--no-install-project')
  expect(install?.['continue-on-error']).toBeUndefined()
})

it('uses no post-action cache cleanup for removed engine-only automation', () => {
  const steps = Object.values(workflow.jobs).flatMap(job => job.steps ?? [])

  expect(steps.some(step => step.uses === './.github/actions/setup-pm')).toBe(false)
  expect(steps.some(step => step.uses?.includes('setup-pm'))).toBe(false)
  expect(steps.some(step => step.run?.includes('pm.build_env --exact-lock'))).toBe(false)
})
