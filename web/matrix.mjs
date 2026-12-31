// Represent each input matrix over a shared power of ten. Products carry
// one extra power per factor, so even a strict boundary test stays exact.
function scaled(entries, length, name) {
  if (!Array.isArray(entries) || entries.length !== length ||
      !entries.every(v => typeof v === 'string' && v.length <= 22 && /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(v))) {
    throw new TypeError(name + ' 需要 ' + length + ' 个十进制数，每项最多 22 个字符，例如 -0.5。')
  }
  const digits = v => v.split('.')[1]?.length || 0
  const precision = Math.max(...entries.map(digits))
  const values = entries.map(v => BigInt(v.replace('.', '')) * 10n ** BigInt(precision - digits(v)))
  return {values, precision}
}

function decimal(value, places) {
  if (!places) return String(value)
  const sign = value < 0n ? '-' : ''
  const s = String(value < 0n ? -value : value).padStart(places + 1, '0')
  return sign + s.slice(0, -places) + ('.' + s.slice(-places)).replace(/\.?0+$/, '')
}

function entries({values, precision}) {
  return values.map(v => decimal(v, precision))
}

function multiply(left, right) {
  const [a,b,c,d] = left.values
  const [e,f,g,h] = right.values
  return {values: [a*e + b*g, a*f + b*h, c*e + d*g, c*f + d*h],
    precision: left.precision + right.precision}
}

function combine(left, right, sign) {
  const precision = Math.max(left.precision, right.precision)
  const l = 10n ** BigInt(precision - left.precision)
  const r = sign * 10n ** BigInt(precision - right.precision)
  return {precision, values: left.values.map((x, i) => l*x + r*right.values[i])}
}

function spectrum({values: [a,b,c,d], precision}, domain, name) {
  if (domain !== 'continuous' && domain !== 'discrete') throw new TypeError('未知系统类型')
  const scale = 10n ** BigInt(precision)
  const tr = a + d
  const det = a*d - b*c
  const tests = domain === 'continuous'
    ? [[`tr ${name} < 0`, tr < 0], [`det ${name} > 0`, det > 0]]
    : [[`1 − tr ${name} + det ${name} > 0`, scale*scale - tr*scale + det > 0],
       [`1 + tr ${name} + det ${name} > 0`, scale*scale + tr*scale + det > 0],
       [`1 − det ${name} > 0`, scale*scale > det]]
  return {stable: tests.every(test => test[1]), tests,
    trace: decimal(tr, precision), determinant: decimal(det, 2 * precision)}
}

function positivity({values: [a,b,c,d], precision}, name) {
  const det = a*d - b*c
  const tests = [[name + ' 对称', b === c], [name + '₁₁ > 0', a > 0], ['det ' + name + ' > 0', det > 0]]
  return {positive: tests.every(test => test[1]), tests, determinant: decimal(det, 2 * precision)}
}

export function checkMatrix(matrix, domain) {
  return {matrix, domain, ...spectrum(scaled(matrix, 4, 'A'), domain, 'A')}
}

// Spectral records from the original calculator have no kind field.
export function reviewMatrix({kind, matrix, domain, p, b, k, feedback}) {
  if (kind === undefined) return checkMatrix(matrix, domain)
  if (kind === 'positive') return {kind, p, ...positivity(scaled(p, 4, 'P'), 'P')}
  const A = scaled(matrix, 4, 'A')
  if (kind === 'feedback') {
    if (feedback !== '+' && feedback !== '-') throw new TypeError('请选择反馈符号')
    const B = scaled(b, 2, 'B')
    const K = scaled(k, 2, 'K')
    const BK = {precision: B.precision + K.precision,
      values: B.values.flatMap(x => K.values.map(y => x*y))}
    const F = combine(A, BK, feedback === '+' ? 1n : -1n)
    return {kind, matrix, domain, b, k, feedback, closedLoop: entries(F), ...spectrum(F, domain, 'F')}
  }
  if (kind !== 'lyapunov') throw new TypeError('未知核查类型')
  const spectral = spectrum(A, domain, 'A')
  const P = scaled(p, 4, 'P')
  const [a11,a12,a21,a22] = A.values
  const AtP = multiply({values: [a11,a21,a12,a22], precision: A.precision}, P)
  const Q = domain === 'discrete' ? combine(P, multiply(AtP, A), -1n)
    : combine({values: AtP.values.map(x => -x), precision: AtP.precision}, multiply(P, A), -1n)
  const candidate = positivity(P, 'P')
  const residual = positivity(Q, 'Q')
  return {kind, matrix, domain, p, q: entries(Q), candidate, residual,
    valid: candidate.positive && residual.positive, ...spectral}
}

const positivityLemma = `private theorem review_posDef_iff (a b c d : ℝ) :
    (!![a, b; c, d] : Matrix (Fin 2) (Fin 2) ℝ).PosDef ↔
    b = c ∧ 0 < a ∧ 0 < a * d - b * c := by
  constructor
  · intro h
    refine ⟨?_, h.diag_pos (i := 0), ?_⟩
    · simpa using h.isHermitian.apply 1 0
    · simpa only [Matrix.det_fin_two_of] using h.det_pos
  · rintro ⟨rfl, ha, hd⟩
    exact LinearSystems.posDef_fin_two_of _ _ _ ha hd
`

// Only validated decimal entries and recomputed products enter these literals.
function definition(name, values, rows = 2, cols = 2) {
  const numbers = values.map(value => {
    const places = value.split('.')[1]?.length || 0
    const n = BigInt(value.replace('.', ''))
    return places ? `(${n} / ${10n ** BigInt(places)})` : String(n)
  })
  const body = Array.from({length: rows}, (_, i) => numbers.slice(i*cols, (i+1)*cols).join(', '))
  return `private noncomputable def ${name} : Matrix (Fin ${rows}) (Fin ${cols}) ℝ := !![${body.join('; ')}]`
}

export function leanCertificate(input) {
  const r = reviewMatrix(input)
  const {kind, domain, matrix, p} = r
  const [folder, name] = domain === 'continuous' ? ['Continuous', 'Hurwitz'] : ['Discrete', 'Schur']
  const needsPosDef = kind === 'positive' || kind === 'lyapunov'
  const module = needsPosDef ? 'Observers' : `Stability.${folder}.${name}`
  const parts = [`import ControlLib.LinearSystems.${module}
import Mathlib.Tactic.NormNum

open Matrix`]
  if (needsPosDef) parts.push(positivityLemma.trim())
  const defs = []
  if (matrix) defs.push(definition('A', matrix))
  if (p) defs.push(definition('P', p))
  const signed = (pass, claim) => pass ? claim : '¬ ' + claim
  const spectral = expr => signed(r.stable, `LinearSystems.Is${name} (${expr})`)
  const checkSpectrum = variable => `rw [${variable}, LinearSystems.is${name}_fin_two_iff, Matrix.trace_fin_two_of, Matrix.det_fin_two_of]
  norm_num`
  let statement, proof
  if (kind === 'positive') {
    statement = signed(r.positive, 'P.PosDef')
    proof = 'rw [P, review_posDef_iff]\n  norm_num'
  } else if (kind === 'lyapunov') {
    defs.push(definition('Q', r.q))
    const expr = domain === 'discrete' ? 'P - Aᵀ * P * A' : '-(Aᵀ * P + P * A)'
    statement = `${expr} = Q ∧
    (${signed(r.candidate.positive, 'P.PosDef')}) ∧ (${signed(r.residual.positive, 'Q.PosDef')}) ∧
    (${spectral('A')})`
    proof = `refine ⟨?_, ?_, ?_, ?_⟩
  · ext i j
    fin_cases i <;> fin_cases j <;> norm_num [A, P, Q, Matrix.mul_apply, Fin.sum_univ_two]
  · rw [P, review_posDef_iff]
    norm_num
  · rw [Q, review_posDef_iff]
    norm_num
  ${checkSpectrum('A')}`
  } else if (kind === 'feedback') {
    defs.push(definition('B', r.b, 2, 1), definition('K', r.k, 1, 2), definition('F', r.closedLoop))
    const expr = `A ${r.feedback} B * K`
    statement = `${expr} = F ∧ (${spectral(expr)})`
    proof = `have h : ${expr} = F := by
    ext i j
    fin_cases i <;> fin_cases j <;> norm_num [A, B, K, F, Matrix.mul_apply]
  refine ⟨h, ?_⟩
  rw [h]
  ${checkSpectrum('F')}`
  } else {
    statement = spectral('A')
    proof = checkSpectrum('A')
  }
  parts.push(defs.join('\n'), `theorem matrix_review :
    ${statement} := by
  ${proof}`, '#print axioms matrix_review\n')
  return parts.join('\n\n')
}
