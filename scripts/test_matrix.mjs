// Run after building the two ControlLib modules listed in docs/Pages.md.
import assert from 'node:assert/strict'
import {spawnSync} from 'node:child_process'
import {mkdtempSync, rmSync, writeFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {test} from 'node:test'
import {checkMatrix, leanCertificate} from '../web/matrix.mjs'

function replay(t, matrixCheck) {
  const dir = mkdtempSync(join(tmpdir(), 'lcp-matrix-'))
  t.after(() => rmSync(dir, {recursive: true, force: true}))
  const file = join(dir, 'record.json')
  writeFileSync(file, JSON.stringify({matrixCheck}))
  const result = spawnSync(process.execPath, ['scripts/replay_matrix.mjs', file], {encoding: 'utf8'})
  assert.ok(result.stdout, result.stderr)
  return [result.status, JSON.parse(result.stdout)]
}

test('decimal trace and determinant stay exact near the unit circle', () => {
  const tr = '0.99999999999999999999'
  const result = checkMatrix([tr, '0', '-.25', '0'], 'discrete')
  assert.equal(result.trace, tr)
  assert.equal(result.determinant, '0')
  assert.equal(result.stable, true)
  for (const edge of ['1', '-1']) {
    assert.equal(checkMatrix([edge, '0', '0', '0'], 'discrete').stable, false)
  }
})

test('a malformed entry cannot become Lean source', () => {
  for (const value of ['0; sorry', '1/2', '1e-5', 'NaN', '', null]) {
    assert.throws(() => leanCertificate({matrix: [value, '1', '0', '0'], domain: 'continuous'}))
  }
  assert.throws(() => leanCertificate({matrix: ['0','1','0','0'], domain: 'other'}))
})

test('a modified result is rejected before replay', t => {
  const original = checkMatrix(['-1', '0', '0', '-1'], 'continuous')
  for (const change of [{stable: false}, {trace: '2'}, {tests: []}, {determinant: '0'}]) {
    const [code, receipt] = replay(t, {...original, ...change})
    assert.equal(code, 1)
    assert.equal(receipt.status, 'mismatch')
    assert.equal(receipt.field, Object.keys(change)[0])
  }
})

for (const [name, domain, matrix, stable] of [
  ['nilpotent', 'discrete', ['0','2','0','0'], true],
  ['quarter turn', 'discrete', ['0','-1','1','0'], false],
  ['damped oscillator', 'continuous', ['0','1','-1','-.25'], true],
  ['undamped oscillator', 'continuous', ['0','1','-1','0'], false],
]) {
  test('Lean replay: ' + name, t => {
    const record = checkMatrix(matrix, domain)
    assert.equal(record.stable, stable)
    const [code, receipt] = replay(t, record)
    assert.equal(code, 0, receipt.diagnostic)
    assert.equal(receipt.status, 'verified')
    assert.deepEqual(receipt.matrixCheck, record)
  })
}
