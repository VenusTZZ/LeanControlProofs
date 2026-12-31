import assert from 'node:assert/strict'
import {spawnSync} from 'node:child_process'
import {createHash} from 'node:crypto'
import {existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {test} from 'node:test'
import {inspectPaper} from '../web/paper.mjs'
import {reviewMatrix} from '../web/matrix.mjs'

const hash = text => createHash('sha256').update(text).digest('hex')
const text = '假设 1　离散时间。\n定理 1　系统渐近稳定。\nA = [0, -1; 1, 0]'
function fixture(t, body = text) {
  const dir = mkdtempSync(join(tmpdir(), 'lcp-review-'))
  t.after(() => rmSync(dir, {recursive: true, force: true}))
  const pages = [body]
  const record = {pages, extraction: {sha256: hash(body), pageCount: 1, ...inspectPaper(pages)}}
  function run({plan, source, env} = {}) {
    const args = [join(dir, 'paper.json'), '--out', join(dir, 'out')]
    writeFileSync(args[0], JSON.stringify(record))
    if (plan) {
      writeFileSync(join(dir, 'plan.json'), JSON.stringify(plan))
      args.push('--plan', join(dir, 'plan.json'))
    }
    if (source) {
      writeFileSync(join(dir, 'source.txt'), source)
      args.push('--source', join(dir, 'source.txt'))
    }
    const proc = spawnSync(process.execPath, ['scripts/review_paper.mjs', ...args], {env, encoding: 'utf8'})
    return {code: proc.status, ...JSON.parse(proc.stdout)}
  }
  return {record, run, path: name => join(dir, 'out', name)}
}

test('conflicting domains, repeated matrices and absent feedback signs remain unresolved', t => {
  for (const body of [text + '\n连续时间', text + '\nA = [1 0;0 1]',
    text + '\nB = [1;0]\nK = [1 0]', text + '\nB = [1;0]\nK = [1 0]\nu = Kx + d']) {
    const {run, path} = fixture(t, body)
    const result = run()
    assert.equal(result.code, 1)
    assert.equal(result.status, 'needs_review')
    assert.ok(result.pending)
    assert.ok(existsSync(path('agent-task.json')))
    assert.ok(!existsSync(path('check-1.lean')))
  }
})

test('mismatched source, edited evidence, stale plans and wrong slots stop before Lean', t => {
  const {run, record, path} = fixture(t)
  const check = {kind: 'spectral', domain: 'discrete', inputs: {A: 3}}
  const exportSha256 = hash(JSON.stringify(record))
  assert.equal(run({source: 'other'}).code, 2)
  for (const invalid of [{...check, inputs: {A: 2}}, {...check, expected: true},
    {...check, domain: 'unknown'}, {...check, lean: 'sorry'}]) {
    assert.equal(run({plan: {exportSha256, checks: [invalid]}}).code, 2)
  }
  assert.equal(run({plan: {exportSha256: hash('stale'), checks: [check]}}).code, 2)
  record.extraction.findings[2].values[0] = '1'
  assert.equal(run().code, 2)
  assert.ok(!existsSync(path('agent-task.json')))
})

test('an edited matrix cannot silently retain its original citation', t => {
  const {run, record} = fixture(t)
  record.matrixCheck = reviewMatrix({matrix: ['0','2','0','0'], domain: 'discrete'})
  record.matrixSource = {sha256: hash(text), entries: {A: record.extraction.findings[2]}}
  assert.equal(run().code, 2)
  delete record.matrixSource
  assert.equal(run().status, 'needs_review')
})

test('missing Lean reports an error without a mathematical verdict', t => {
  const {run, path} = fixture(t)
  const result = run({env: {...process.env, PATH: ''}})
  assert.equal(result.code, 2)
  assert.equal(result.checks[0].status, 'error')
  assert.equal(result.checks[0].actual, undefined)
  assert.ok(existsSync(path('REPORT.md')))
})

test('Lean verifies a false stability claim as a discrepancy, not a tool failure', t => {
  const {record, run, path} = fixture(t)
  const plan = {exportSha256: hash(JSON.stringify(record)), checks: [
    {kind: 'spectral', inputs: {A: 3}, domain: 'discrete', theorem: 2,
      assumptions: [1], expected: true, interpretation: '定理断言离散系统渐近稳定。'}
  ]}
  const result = run({plan, source: text})
  assert.equal(result.code, 0, JSON.stringify(result))
  const report = JSON.parse(readFileSync(path('report.json')))
  assert.equal(report.sourceChecked, true)
  const [check] = report.checks
  assert.equal(check.comparison, 'differs')
  assert.equal(check.actual, false)
  assert.equal(check.refs.A.line, 3)
  assert.equal(check.leanSha256, hash(readFileSync(path('check-1.lean'))))
  assert.equal(run({plan}).code, 2)
})
