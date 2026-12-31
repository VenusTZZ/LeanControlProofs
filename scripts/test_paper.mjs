import assert from 'node:assert/strict'
import {test} from 'node:test'
import {inspectPaper} from '../web/paper.mjs'
import {reviewMatrix} from '../web/matrix.mjs'

test('headings keep page and line references without crossing proof or page boundaries', () => {
  const {findings, emptyPages} = inspectPaper([
    'assumption limits the model\nAssumption 1. Bounded noise.\ni = 1, 2, ..., n',
    '', '定理 2\n原点渐近稳定。\n证明略。\nμ = 0.25\nLemma 3. A bound.\nProof. ...'
  ])
  assert.deepEqual(emptyPages, [2])
  assert.deepEqual(findings.map(x => [x.kind, x.page, x.line]), [
    ['assumption',1,2], ['theorem',3,1], ['parameter',3,4], ['theorem',3,5]
  ])
  assert.equal(findings[1].excerpt, '定理 2\n原点渐近稳定。')
  assert.equal(findings[3].excerpt, 'Lemma 3. A bound.')
})

test('matrix literals preserve order, precision, sign and original notation', () => {
  const {findings} = inspectPaper([
    'A = [0 2\n0 0], P = [[1,0],[0,16]]',
    'B = [1;0]  K = [−2, 2]\nF = ⎡0 2⎤\n⎣0 0⎦',
    '\\begin{theorem}\nP = \\begin{bmatrix}1 & .50 \\\\ .5 & 1\\end{bmatrix}\n\\end{theorem}'
  ])
  const matrices = findings.filter(x => x.kind === 'matrix')
  assert.deepEqual(matrices.map(x => x.symbol), ['A','P','B','K','F','P'])
  assert.deepEqual(matrices[2].values, ['1','0'])
  assert.deepEqual(matrices[3].values, ['-2','2'])
  assert.equal(matrices[3].excerpt, 'K = [−2, 2]')
  assert.deepEqual(matrices[4].values, matrices[0].values)
  assert.deepEqual(matrices[5].values, ['1','.50','.5','1'])
  const check = reviewMatrix({kind: 'lyapunov', domain: 'discrete',
    matrix: matrices[0].values, p: matrices[1].values})
  assert.equal(check.valid, true)
  assert.deepEqual(check.q, ['1','0','0','12'])
})

test('do not guess matrix shapes, merge pages, or evaluate expressions', () => {
  const {findings} = inspectPaper(['A=[1 2 3 4]', 'P=[1 2;', '3 4]', 'B=[1,2]', 'K=[1;2]',
    'A=[1/2 0;0 1]', 'P=[1 0;0 1]^T', 'A=[1 0;0 1] + BK', 'A=[x 0;0 y]',
    'A=[1 2;3 4;5 6]', 'XA=[1 2;3 4]', '% K=[0 1]', 'A=[0 2;0 <script>]'])
  assert.equal(findings.length, 0)
})

test('repeated variables are separate candidates and large lists are flagged', () => {
  const {findings, truncated} = inspectPaper(['A=[0 1;0 0]\n'.repeat(501)])
  assert.equal(findings.length, 500)
  assert.equal(truncated, true)
  assert.equal(findings[499].line, 500)
})
