import {inspectPaper, pdfPages} from './paper.mjs'

const el = id => document.getElementById(id)
const labels = {matrix: '矩阵', theorem: '定理与引理', assumption: '假设', parameter: '参数'}
const demo = '假设 1　系统为离散时间线性系统。\n定理 1　给定下列矩阵，原点渐近稳定。\nA = [0, 2; 0, 0]\nP = [1, 0; 0, 16]\nq = 0.25'
const hint = el('read-status').textContent

function locationOf(hit) {
  return '第 ' + hit.page + ' 页 · 第 ' + hit.line + ' 行'
}

export function setupReader({resetInputs, apply, download, getReport, copyTask}) {
  let source = null
  let pages = []
  let revision = 0
  const origins = new Map()

  function used() {
    return Object.fromEntries([...origins].filter(([name]) => !el(name).parentElement.hidden))
  }

  function updateOrigin() {
    const from = Object.entries(used()).map(([name, hit]) =>
      name + ' ← ' + hit.symbol + '（' + locationOf(hit) + '）')
    el('origin').hidden = !from.length
    el('origin').textContent = from.join('　')
  }

  function reset(clearInputs = true) {
    revision++
    if (clearInputs) resetInputs()
    el('fill').hidden = el('sample-text').hidden
    source = null
    pages = []
    origins.clear()
    updateOrigin()
    el('excerpts').hidden = el('remove-text').hidden = el('paste-form').hidden = true
    el('applied').textContent = ''
    el('passages').replaceChildren()
    el('body-text').value = ''
    el('read-status').textContent = hint
  }

  function showPassages() {
    const kind = el('category').value
    const list = el('passages')
    list.replaceChildren()
    for (const hit of source.findings.filter(item => item.kind === kind)) {
      const row = document.createElement('div')
      row.className = 'passage'
      const content = document.createElement('div')
      const label = document.createElement('small')
      label.textContent = locationOf(hit)
      content.append(label, hit.excerpt)
      row.append(content)
      if (kind === 'matrix') {
        const name = hit.symbol === 'F' ? 'A' : hit.symbol
        const button = document.createElement('button')
        button.className = 'outline'
        button.textContent = '填入 ' + name
        button.onclick = () => {
          origins.set(name, hit)
          apply(name, hit.values, origins)
          updateOrigin()
          el('applied').textContent = '已填入 ' + name + '，请核对矩阵和系统类型。'
        }
        row.append(button)
      }
      list.append(row)
    }
    list.scrollTop = 0
  }

  async function read(name, data, pdf = false) {
    const id = ++revision
    el('remove-text').hidden = false
    el('read-status').textContent = '正在本地读取 ' + name + '…'
    try {
      const bytes = typeof data === 'string' ? new TextEncoder().encode(data) : new Uint8Array(await data.arrayBuffer())
      const hash = await crypto.subtle.digest('SHA-256', bytes)
      const sha256 = Array.from(new Uint8Array(hash), x => x.toString(16).padStart(2, '0')).join('')
      if (id !== revision) return
      const text = pdf ? await pdfPages(bytes) :
        new TextDecoder('utf-8', {fatal: true}).decode(bytes).replace(/\r\n?/g, '\n').split('\f')
      if (id !== revision) return
      if (text.length > 200 || text.join('').length > 2000000) throw new Error('请截取相关章节后重试。')
      const parsed = inspectPaper(text)
      if (parsed.emptyPages.length === text.length) throw new Error('未读到可用文字，请先做文字识别或粘贴正文。')
      reset()
      el('fill').hidden = true
      pages = text
      source = {name, sha256, pageCount: pages.length, ...parsed}
      const options = []
      for (const [kind, label] of Object.entries(labels)) {
        const count = source.findings.filter(x => x.kind === kind).length
        if (count) options.push(new Option(label + ' · ' + count, kind))
      }
      el('category').replaceChildren(...options)
      el('category').hidden = !options.length
      showPassages()
      el('excerpts').hidden = el('remove-text').hidden = false
      el('read-status').textContent = name + ' · ' + pages.length + ' 页 · ' +
        (options.length ? '提取到 ' + source.findings.length + ' 条候选线索。' : '未识别到明确线索，可下载全文继续核对。') +
        (parsed.emptyPages.length ? '无文字页 ' + parsed.emptyPages.join('、') + '，请核对扫描内容。' : '') +
        (parsed.truncated ? '仅列出前 500 条。' : '')
    } catch (error) {
      if (id !== revision) return
      const reason = error.name === 'PasswordException' ? 'PDF 已加密，请改用可读取的副本。' :
        /^[\u4e00-\u9fff]/.test(error.message) ? error.message : '无法读取文件，请使用含文字的 PDF 或 UTF-8 文本。'
      el('read-status').textContent = reason + (source ? ' 当前仍为 ' + source.name + '。' : '')
    }
  }

  el('paper-file').onchange = event => {
    const [file] = event.target.files
    event.target.value = ''
    if (!file) return
    if (file.size > 20000000 || !/\.(pdf|txt|tex)$/i.test(file.name)) {
      revision++
      el('read-status').textContent = '请选择 20 MB 以内的 PDF、TXT 或 TEX 文件。' +
        (source ? ' 当前仍为 ' + source.name + '。' : '')
      return
    }
    read(file.name, file, /\.pdf$/i.test(file.name))
  }
  el('category').onchange = showPassages
  el('remove-text').onclick = () => reset(Boolean(source))
  el('paste').onclick = () => {
    el('paste-form').hidden = !el('paste-form').hidden
    if (!el('paste-form').hidden) el('body-text').focus()
  }
  el('paste-form').onsubmit = event => {
    event.preventDefault()
    read('粘贴正文', el('body-text').value)
  }
  el('sample-text').onclick = () => read('自拟示例 · 离散系统', demo)
  el('read-download').onclick = () => download('paper-extract.json', 'application/json',
    JSON.stringify({...getReport(), pages}, null, 2))
  el('read-prompt').onclick = () => copyTask(el('read-prompt'))

  return {
    reset, updateOrigin,
    get source() { return source },
    forget(name) {
      origins.delete(name)
      el('applied').textContent = ''
      updateOrigin()
    },
    references() {
      const entries = used()
      if (!Object.keys(entries).length) return {}
      const {name, sha256} = source
      return {matrixSource: {name, sha256, entries}}
    }
  }
}
