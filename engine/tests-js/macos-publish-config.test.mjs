/** The local ZAUR workspace must not generate Hermes Electron release feeds. */
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { expect, it } from 'vitest'

const root = fileURLToPath(new URL('../', import.meta.url))

it.each([
  ['bundled', 'v0.28.0'],
  ['light', 'canary.20260906T000000Z-v0.29.0']
])('Electron packaging fails closed for the %s macOS variant', (variant, tag) => {
  const result = spawnSync(process.execPath, ['-e', "require('./apps/desktop/electron-builder.config.cjs')"], {
    cwd: root,
    encoding: 'utf8',
    env: { ...process.env, HERMES_DESKTOP_VARIANT: variant, HERMES_PAYLOAD_TAG: tag }
  })
  expect(result.status).not.toBe(0)
  expect(result.stderr).toContain('invalid electron version undefined in package.json')
})
