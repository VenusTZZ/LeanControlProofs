// Replay only the matrix claim in a local JSON record, never embedded code.
import {spawnSync} from 'node:child_process'
import {readFileSync} from 'node:fs'
import {isDeepStrictEqual} from 'node:util'
import {checkMatrix, leanCertificate} from '../web/matrix.mjs'

function replay(path) {
  const {matrixCheck: claim} = JSON.parse(readFileSync(path, 'utf8'))
  if (!claim) throw new Error('Missing matrixCheck')
  const result = checkMatrix(claim.matrix, claim.domain)
  for (const field of ['stable', 'tests', 'trace', 'determinant']) {
    if (!isDeepStrictEqual(result[field], claim[field])) {
      return {status: 'mismatch', field, expected: result[field]}
    }
  }

  // Run in this trusted checkout, even when the user supplies a path elsewhere.
  const lean = spawnSync('lake', ['env', 'lean', '-DwarningAsError=true', '--stdin'], {
    cwd: new URL('../', import.meta.url), input: leanCertificate(result), encoding: 'utf8'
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

try {
  if (process.argv.length !== 3) throw new Error('Usage: node scripts/replay_matrix.mjs <record.json>')
  const receipt = replay(process.argv[2])
  console.log(JSON.stringify(receipt))
  process.exitCode = receipt.status === 'verified' ? 0 : 1
} catch (error) {
  console.log(JSON.stringify({status: 'error', diagnostic: error.message}))
  process.exitCode = 2
}
