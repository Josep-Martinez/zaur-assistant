/**
 * ZAUR uses the local web renderer; its workspace does not ship the Hermes Electron shell.
 * Keep a negative packaging contract so upstream shell dependencies cannot return unnoticed.
 */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { test } from 'vitest'

const ROOT = path.resolve(__dirname, '..')

test('the desktop workspace remains a renderer without an Electron shell', () => {
  const desktop = JSON.parse(readFileSync(path.join(ROOT, 'apps/desktop/package.json'), 'utf8'))
  for (const section of ['dependencies', 'optionalDependencies', 'devDependencies']) {
    assert.equal(desktop[section]?.electron, undefined, `Electron returned to ${section}`)
    assert.equal(desktop[section]?.['electron-builder'], undefined, `electron-builder returned to ${section}`)
  }
  assert.match(desktop.scripts.dev, /dev:renderer/)
})
