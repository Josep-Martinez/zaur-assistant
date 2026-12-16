/** The Electron shell's get-windows helper is outside ZAUR's renderer-only workspace. */
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { load } from 'js-yaml'
import { expect, test } from 'vitest'

const root = resolve(fileURLToPath(new URL('../', import.meta.url)))

test('ZAUR excludes the Electron get-windows helper and denies its install script', () => {
  const desktop = JSON.parse(readFileSync(resolve(root, 'apps/desktop/package.json'), 'utf8'))
  for (const section of ['dependencies', 'optionalDependencies', 'devDependencies']) {
    expect(desktop[section]?.['get-windows']).toBeUndefined()
  }
  const workspace = load(readFileSync(resolve(root, 'pnpm-workspace.yaml'), 'utf8'))
  expect(workspace.allowBuilds?.['get-windows']).toBe(false)
})
