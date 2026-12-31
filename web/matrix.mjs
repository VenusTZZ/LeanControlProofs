// Exact decimal input is shared by the browser and the local replay tool.
function scaledMatrix(matrix) {
  if (!Array.isArray(matrix) || matrix.length !== 4 ||
      !matrix.every(v => typeof v === 'string' && v.length <= 22 && /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(v))) {
    throw new TypeError('矩阵需要四个十进制数，每项最多 22 个字符，例如 -0.5。')
  }
  const digits = v => v.split('.')[1]?.length || 0
  const precision = Math.max(...matrix.map(digits))
  const scale = 10n ** BigInt(precision)
  const values = matrix.map(v => BigInt(v.replace('.', '')) * 10n ** BigInt(precision - digits(v)))
  return {values, precision, scale}
}

function decimal(value, places) {
  if (!places) return String(value)
  const sign = value < 0n ? '-' : ''
  const s = String(value < 0n ? -value : value).padStart(places + 1, '0')
  return sign + s.slice(0, -places) + ('.' + s.slice(-places)).replace(/\.?0+$/, '')
}

export function checkMatrix(matrix, domain) {
  if (domain !== 'continuous' && domain !== 'discrete') throw new TypeError('未知系统类型')
  const {values: [a, b, c, d], precision, scale} = scaledMatrix(matrix)
  const tr = a + d
  const det = a * d - b * c
  const tests = domain === 'continuous'
    ? [['tr A < 0', tr < 0], ['det A > 0', det > 0]]
    : [['1 − tr A + det A > 0', scale * scale - tr * scale + det > 0],
       ['1 + tr A + det A > 0', scale * scale + tr * scale + det > 0],
       ['1 − det A > 0', scale * scale > det]]
  return {
    matrix, domain, stable: tests.every(test => test[1]), tests,
    trace: decimal(tr, precision), determinant: decimal(det, 2 * precision)
  }
}

// No user-provided text enters Lean. Rebuild the statement from canonical integers.
export function leanCertificate({matrix, domain}) {
  const {stable} = checkMatrix(matrix, domain)
  const {values, scale} = scaledMatrix(matrix)
  const [a, b, c, d] = values.map(n => scale === 1n ? String(n) : '(' + n + ' / ' + scale + ')')
  const [folder, name] = domain === 'continuous' ? ['Continuous', 'Hurwitz'] : ['Discrete', 'Schur']
  return `import ControlLib.LinearSystems.Stability.${folder}.${name}
import Mathlib.Tactic.NormNum

-- Check the spectral condition for the entered matrix with ControlLib v1.0.
theorem matrix_review :
    ${stable ? '' : '¬ '}LinearSystems.Is${name} (!![${a}, ${b}; ${c}, ${d}] : Matrix (Fin 2) (Fin 2) ℝ) := by
  rw [LinearSystems.is${name}_fin_two_iff, Matrix.trace_fin_two_of, Matrix.det_fin_two_of]
  norm_num

#print axioms matrix_review
`
}
