// Only the trusted extractor supplies matrix values. The agent chooses evidence
// by number and interprets the claim, but cannot provide a verdict or Lean code.
import {isDeepStrictEqual} from 'node:util'
import {inspectPaper} from '../web/paper.mjs'
import {reviewMatrix} from '../web/matrix.mjs'
import {checkRecord} from './matrix_proof.mjs'

const slots = {spectral: ['A'], positive: ['P'], lyapunov: ['A','P'], feedback: ['A','B','K']}
const fields = {A: 'matrix', P: 'p', B: 'b', K: 'k'}

export function evidence(record) {
  const {pages, extraction} = record
  if (!Array.isArray(pages) || !pages.length || pages.length > 200 ||
      !pages.every(page => typeof page === 'string') || pages.join('').length > 2000000) {
    throw new Error('需要「下载全文与线索 JSON」中的 pages，最多 200 页、200 万字符。')
  }
  if (typeof extraction?.sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(extraction.sha256) ||
      extraction.pageCount !== pages.length) throw new Error('原文摘要或页数无效。')
  const parsed = inspectPaper(pages)
  for (const key of Object.keys(parsed)) {
    if (!isDeepStrictEqual(parsed[key], extraction[key])) throw new Error('原文与提取记录不一致，请重新导出。')
  }
  if (record.matrixCheck != null) {
    const check = checkRecord(record.matrixCheck)
    if (check.status === 'mismatch') throw new Error('矩阵复算不一致，字段 ' + check.field)
  }
  return parsed.findings.map((hit, index) => ({id: index + 1, ...hit}))
}

function selection(record, items) {
  const {matrixCheck: check, matrixSource: source, extraction} = record
  if (!source) return {pending: '网页矩阵没有可追溯的出处，请选择原文矩阵。'}
  if (source.sha256 !== extraction.sha256) throw new Error('矩阵与原文的文件摘要不同。')
  const kind = check.kind ?? 'spectral'
  const inputs = {}
  for (const slot of slots[kind]) {
    const selected = source.entries[slot]
    if (!selected) return {pending: slot + ' 已人工输入或修改，请重新确认出处。'}
    const index = extraction.findings.findIndex(hit => isDeepStrictEqual(hit, selected))
    if (index < 0 || !isDeepStrictEqual(selected.values, check[fields[slot]])) {
      throw new Error(slot + ' 与原文矩阵记录不一致。')
    }
    inputs[slot] = items[index].id
  }
  return {job: {kind, inputs, domain: check.domain, feedback: check.feedback}}
}

function infer(record, items) {
  if (record.extraction.truncated || record.extraction.emptyPages.length) {
    return {pending: '存在未读到的页面或被截断的线索，请先确认原文。'}
  }
  const matrices = items.filter(hit => hit.kind === 'matrix')
  if (!matrices.length) return {pending: '没有提取到受支持的二维数值矩阵。'}
  const inputs = {}
  for (const hit of matrices) {
    const slot = hit.symbol === 'F' ? 'A' : hit.symbol
    if (inputs[slot] || hit.page !== matrices[0].page || hit.line - matrices[0].line > 5) {
      return {pending: '矩阵重复或分散，请按算例选择证据编号。'}
    }
    inputs[slot] = hit.id
  }
  if (!inputs.A && inputs.P && matrices.length === 1) return {job: {kind: 'positive', inputs}}
  if (matrices.length > 1 && items.some(hit => hit.kind === 'theorem' &&
      hit.page === matrices[0].page && hit.line > matrices[0].line && hit.line <= matrices.at(-1).line)) {
    return {pending: '矩阵分属不同定理片段，请按算例选择证据编号。'}
  }
  if (!inputs.A || !!inputs.B !== !!inputs.K || (inputs.B && (inputs.P || matrices.some(x => x.symbol === 'F')))) {
    return {pending: '矩阵组合有歧义或缺少输入，请确认核查项目。'}
  }
  const text = record.pages.join('\n')
  const continuous = /连续时间|\bcontinuous[‐‑ -]time\b/i.test(text)
  const discrete = /离散时间|\bdiscrete[‐‑ -]time\b/i.test(text)
  if (continuous === discrete) return {pending: '时间类型缺失或冲突，请确认连续或离散。'}
  const domain = continuous ? 'continuous' : 'discrete'
  if (!inputs.B) return {job: {kind: inputs.P ? 'lyapunov' : 'spectral', inputs, domain}}
  const plus = /\bu\s*=\s*\+?\s*K\s*x\b(?=[ \t]*(?:[.,，。；;）)]|$))/m.test(text)
  const minus = /\bu\s*=\s*[-−]\s*K\s*x\b(?=[ \t]*(?:[.,，。；;）)]|$))/m.test(text)
  if (plus === minus) return {pending: '缺少明确的反馈符号或同时出现两种反馈律。'}
  return {job: {kind: 'feedback', inputs, domain, feedback: plus ? '+' : '-'}}
}

export function planReview(record, items, hash, plan) {
  const selected = record.matrixCheck != null
  const baseline = selected ? selection(record, items) : infer(record, items)
  if (plan !== undefined) {
    if (plan?.exportSha256 !== hash || !Array.isArray(plan.checks) ||
        !plan.checks.length || plan.checks.length > 12) {
      throw new Error('核查计划须匹配当前导出文件的 exportSha256，并包含 1 至 12 项 checks。')
    }
    return {mode: 'agent', jobs: plan.checks}
  }
  const {job, pending} = baseline
  return {mode: selected ? 'selection' : 'inferred', pending, jobs: job ? [job] : []}
}

export function formalize(job, items) {
  const {kind, inputs, domain, feedback, theorem = null, assumptions = [], expected = null, interpretation} = job
  const allowed = ['kind', 'inputs', 'domain', 'feedback', 'theorem', 'assumptions', 'expected', 'interpretation']
  if (Object.keys(job).some(key => !allowed.includes(key))) throw new Error('核查计划含未知字段。')
  if (interpretation !== undefined && (typeof interpretation !== 'string' || interpretation.length > 2000)) {
    throw new Error('解读须为不超过 2000 字符的文本。')
  }
  if (typeof kind !== 'string' || !Object.hasOwn(slots, kind) || !inputs ||
      !isDeepStrictEqual(Object.keys(inputs).sort(), [...slots[kind]].sort())) {
    throw new Error('核查类型或矩阵槽位无效。')
  }
  if ((kind === 'positive' && domain !== undefined) || (kind !== 'feedback' && feedback !== undefined)) {
    throw new Error('核查项目含不适用的时间类型或反馈符号。')
  }
  function cite(id, type) {
    const hit = items[id - 1]
    if (!Number.isInteger(id) || hit?.kind !== type) throw new Error('证据编号或类型错误，预期 ' + type)
    return hit
  }
  const refs = {}
  const input = {kind: kind === 'spectral' ? undefined : kind, domain, feedback}
  for (const slot of slots[kind]) {
    const hit = cite(inputs[slot], 'matrix')
    if (hit.symbol !== slot && !(slot === 'A' && hit.symbol === 'F' && kind !== 'feedback')) {
      throw new Error('原文矩阵符号与槽位 ' + slot + ' 不符。')
    }
    refs[slot] = hit
    input[fields[slot]] = hit.values
  }
  if (expected !== null && (typeof expected !== 'boolean' || theorem === null || !interpretation?.trim())) {
    throw new Error('对照原文结论必须说明解读、引用定理并提供布尔值 expected。')
  }
  if (!Array.isArray(assumptions) || assumptions.length > items.length) throw new Error('假设编号列表无效。')
  return {kind, refs, interpretation, theorem: theorem === null ? null : cite(theorem, 'theorem'),
    assumptions: assumptions.map(id => cite(id, 'assumption')), expected, matrixCheck: reviewMatrix(input)}
}
