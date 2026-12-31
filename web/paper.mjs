// Keep citations in extracted-text coordinates. Never join fragments across pages.
const number = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/
const title = /^(?:\\begin\{)?(theorem|lemma|proposition|corollary|assumption|hypothesis|定理|引理|命题|推论|假设|假设条件)(?=\s*(?:[.:：(\d{}]|[一二三四五六七八九十]|$))/i
const parameter = /(?:^|[\s,，;；$（(])(?!(?:i|j|k)\s*=\s*1(?:\s*,\s*2|\s*$))(?:[a-zA-Z]|[α-ωΑ-Ω][a-z]?|\\[a-zA-Z]{2,12})(?:_\{?\d+\}?)?\s*=\s*(?:[+−-]\s*)?(?:\d|\.\d)/u
const assignment = /(?:^|[^\p{L}\p{N}_\\])([APBKF])\s*=\s*/gu

function literal(text) {
  // Only accept complete, rectangular decimal literals with visible row boundaries.
  const tex = text.match(/^\\begin\{([bp]matrix)\}([\s\S]{1,256}?)\\end\{\1\}/)
  const raw = tex?.[0] || text.match(/^\[\s*\[[^\[\]]{1,100}\]\s*,\s*\[[^\[\]]{1,100}\]\s*\]/)?.[0] ||
    text.match(/^(?:\[[^\[\]]{1,200}\]|\([^()]{1,200}\)|⎡[^⎡⎦]{1,200}⎦)/)?.[0]
  if (!raw || /^\s*(?:[ᵀ^'*/×+−-]|\\(?:top|times|cdot))/.test(text.slice(raw.length))) return
  let body = tex ? tex[2] : raw.slice(1, -1).trim().replace(/^\[|\]$/g, '').replace(/\]\s*,\s*\[/, ';')
  body = body.trim().replace(/−/g, '-').replace(/⎤\s*⎣/g, ';')
  // A TeX line break in the source does not mean a new matrix row.
  const rows = body.split(tex ? /\\\\/ : /;|\n/).map(row => {
    row = row.trim()
    return row.includes('&') || row.includes(',') ? row.split(/[&,]/).map(x => x.trim()) : row.split(/\s+/)
  })
  if (!rows.flat().every(x => x.length <= 22 && number.test(x))) return
  return {rows, raw}
}

export function inspectPaper(pages) {
  const findings = []
  const emptyPages = []
  let truncated = false
  for (const [index, page] of pages.entries()) {
    if (!page.trim()) emptyPages.push(index + 1)
    const lines = page.split('\n')
    for (const [i, line] of lines.entries()) {
      if (findings.length >= 500) {
        truncated = true
        break
      }
      if (line.trimStart().startsWith('%')) continue
      const where = {page: index + 1, line: i + 1}
      const heading = line.trim().match(title)
      if (heading) {
        const kind = /^(assumption|hypothesis|假设)/i.test(heading[1]) ? 'assumption' : 'theorem'
        let end = i + 1
        while (end < lines.length && end < i + 6 && lines[end].trim() &&
               !title.test(lines[end].trim()) && !/^(?:proof\b|证明|\\end\{)/i.test(lines[end].trim())) end++
        findings.push({...where, kind, excerpt: lines.slice(i, end).join('\n').slice(0, 600)})
      }
      if (parameter.test(line) && findings.length < 500) {
        findings.push({...where, kind: 'parameter', excerpt: line.slice(0, 350)})
      }
      for (const hit of line.matchAll(assignment)) {
        if (findings.length >= 500) {
          truncated = true
          break
        }
        const symbol = hit[1]
        const offset = hit.index + hit[0].length
        let start = line.slice(offset, offset + 350)
        for (let j = i + 1; j < lines.length && j <= i + 6 && start.length < 350; j++) {
          start += '\n' + lines[j].slice(0, 350 - start.length)
        }
        const parsed = literal(start.trimStart())
        if (!parsed) continue
        const {rows, raw} = parsed
        if (rows.length !== (symbol === 'K' ? 1 : 2) ||
            rows.some(row => row.length !== (symbol === 'B' ? 1 : 2))) continue
        const prefix = hit[0].slice(hit[0].lastIndexOf(symbol))
        const excerpt = prefix + start.slice(0, start.indexOf(raw) + raw.length)
        findings.push({...where, kind: 'matrix', symbol, values: rows.flat(), excerpt})
      }
    }
  }
  return {findings, emptyPages, truncated}
}

export async function pdfPages(data) {
  const pdfjs = await import('./pdf.min.mjs')
  pdfjs.GlobalWorkerOptions.workerSrc = new URL('./pdf.worker.min.mjs', import.meta.url).href
  const task = pdfjs.getDocument({
    data, useWasm: false, isEvalSupported: false, disableFontFace: true,
    standardFontDataUrl: new URL('./standard_fonts/', import.meta.url).href,
    cMapUrl: new URL('./cmaps/', import.meta.url).href, cMapPacked: true
  })
  try {
    const doc = await task.promise
    if (doc.numPages > 200) throw new Error('PDF 超过 200 页，请截取相关章节后重试。')
    const pages = []
    let size = 0
    for (let n = 1; n <= doc.numPages; n++) {
      const page = await doc.getPage(n)
      const content = await page.getTextContent()
      const text = content.items.map(item => item.str + (item.hasEOL ? '\n' : '')).join('')
      size += text.length
      if (size > 2000000) throw new Error('正文过长，请截取相关章节后重试。')
      pages.push(text)
      page.cleanup()
    }
    return pages
  } finally {
    await task.destroy()
  }
}
