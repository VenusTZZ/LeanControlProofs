// Replay only the matrix claim in a local JSON record, never embedded code.
import {readFileSync} from 'node:fs'
import {replay} from './matrix_proof.mjs'

try {
  if (process.argv.length !== 3) throw new Error('Usage: node scripts/replay_matrix.mjs <record.json>')
  const {matrixCheck} = JSON.parse(readFileSync(process.argv[2], 'utf8'))
  const receipt = replay(matrixCheck)
  console.log(JSON.stringify(receipt))
  process.exitCode = receipt.status === 'verified' ? 0 : 1
} catch (error) {
  console.log(JSON.stringify({status: 'error', diagnostic: error.message}))
  process.exitCode = 2
}
