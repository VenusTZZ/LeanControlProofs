// Run after building the ControlLib dependencies listed in docs/Pages.md.
import assert from 'node:assert/strict'
import {spawnSync} from 'node:child_process'
import {mkdtempSync, rmSync, writeFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {test} from 'node:test'
import {checkMatrix, reviewMatrix, leanCertificate} from '../web/matrix.mjs'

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

const identity = ['1','0','0','1']
const demo = {kind: 'lyapunov', domain: 'discrete', matrix: ['0','2','0','0'], p: ['1','0','0','16']}
const feedback = {kind: 'feedback', domain: 'discrete', matrix: ['2','0','0','0'],
  b: ['1','0'], k: ['-2','2'], feedback: '+'}

test('strict positivity requires symmetry and both leading minors', () => {
  for (const p of [['1','1','1','1'], ['-1','0','0','-1'], ['1','0','1','1']]) {
    assert.equal(reviewMatrix({kind: 'positive', p}).positive, false)
  }
  const p = ['1','1','1','1.00000000000000000001']
  assert.equal(reviewMatrix({kind: 'positive', p}).positive, true)
})

test('invalid input cannot enter derived Lean expressions', () => {
  for (const claim of [{...demo, p: ['1','0','0','1; sorry']}, {...feedback, feedback: '*'},
      {...feedback, k: ['0']}, {...feedback, b: ['0','0','0']}, {...demo, kind: 'other'}]) {
    assert.throws(() => leanCertificate(claim))
  }
})

test('replay rejects altered intermediate matrices and conclusions', t => {
  for (const [record, change] of [[demo, {q: identity}], [demo, {valid: false}],
      [feedback, {closedLoop: identity}], [feedback, {feedback: '-'}],
      [{kind: 'positive', p: identity}, {positive: false}]]) {
    const [code, receipt] = replay(t, {...reviewMatrix(record), ...change})
    assert.equal(code, 1)
    assert.equal(receipt.status, 'mismatch')
  }
})

for (const [name, input, expected] of [
  ['positive definite', {kind: 'positive', p: ['1','.5','0.50','1']}, {positive: true}],
  ['asymmetric', {kind: 'positive', p: ['1','0','1','1']}, {positive: false}],
  ['weighted energy', demo, {valid: true, stable: true, q: ['1','0','0','12']}],
  ['failed candidate on a stable system', {...demo, p: identity},
    {valid: false, stable: true, q: ['1','0','0','-3']}],
  ['continuous decay', {...demo, domain: 'continuous', matrix: ['-1','.25','0','-2'], p: ['2','.5','.5','1']},
    {valid: true, stable: true, q: ['4','1','1','3.75']}],
  ['unit circle', {...demo, matrix: identity}, {valid: false, stable: false, q: ['0','0','0','0']}],
  ['positive feedback', feedback, {closedLoop: demo.matrix, stable: true}],
  ['negative feedback', {...feedback, feedback: '-', domain: 'continuous', b: ['0.5','1.25']},
    {closedLoop: ['3','-1','2.5','-2.5'], stable: false}]
]) {
  test('Lean replay: ' + name, t => {
    const record = reviewMatrix(input)
    for (const [key, value] of Object.entries(expected)) assert.deepEqual(record[key], value)
    const [code, receipt] = replay(t, record)
    assert.equal(code, 0, receipt.diagnostic)
    assert.deepEqual(receipt.matrixCheck, record)
  })
}
