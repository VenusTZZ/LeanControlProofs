import {spawnSync} from 'node:child_process'
import {isDeepStrictEqual} from 'node:util'
import {reviewMatrix, leanCertificate} from '../web/matrix.mjs'

export function checkRecord(claim) {
  if (!claim) throw new Error('Missing matrixCheck')
  const result = reviewMatrix(claim)
  for (const field of new Set([...Object.keys(result), ...Object.keys(claim)])) {
    if (!isDeepStrictEqual(result[field], claim[field])) {
      return {status: 'mismatch', field, expected: result[field]}
    }
  }

  return {status: 'consistent', matrixCheck: result}
}

export function replay(claim) {
  const record = checkRecord(claim)
  if (record.status === 'mismatch') return record
  const result = record.matrixCheck
  // Run in this trusted checkout, even when the user supplies a path elsewhere.
  const lean = spawnSync('lake', ['env', 'lean', '-DwarningAsError=true', '--stdin'], {
    cwd: new URL('../', import.meta.url), input: leanCertificate(result), encoding: 'utf8', timeout: 180000
  })
  if (lean.error) throw lean.error
  if (lean.status !== 0) throw new Error(lean.stdout + lean.stderr || 'Lean did not complete')
  const match = lean.stdout.match(/'matrix_review' depends on axioms:\s*\[([^\]]+)\]/)
  const axioms = match?.[1].split(',').map(a => a.trim())
  if (!axioms || axioms.some(a => !['propext', 'Classical.choice', 'Quot.sound'].includes(a))) {
    throw new Error('Missing or unexpected axiom report: ' + lean.stdout)
  }
  return {status: 'verified', matrixCheck: result, axioms}
}
