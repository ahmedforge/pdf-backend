// Some model answers use full-width brackets and non-breaking spaces.
export const chunkMarkerPattern = () => /\[Chunk\s+(\d+)\]|【Chunk\s+(\d+)】/g
export const markerChunkIndex = match => Number(match[1] ?? match[2])

export function normalizeSources(value) {
  if (!Array.isArray(value)) return []
  const seen = new Set()
  return value.filter(source => source && Number.isInteger(source.chunk_index) && source.chunk_index >= 0 && !seen.has(source.chunk_index) && seen.add(source.chunk_index))
    .map(source => ({ chunk_index: source.chunk_index,
      page: Number.isInteger(source.page) && source.page >= 1 ? source.page : null,
      text: typeof source.text === 'string' ? source.text : '',
      preview: typeof source.preview === 'string' ? source.preview : '',
      similarity: typeof source.similarity === 'number' ? source.similarity : null }))
}

export function citedSources(answer, sources) {
  const byIndex = new Map(normalizeSources(sources).map(source => [source.chunk_index, source]))
  const seen = new Set()
  return [...answer.matchAll(chunkMarkerPattern())].map(markerChunkIndex)
    .filter(index => byIndex.has(index) && !seen.has(index) && seen.add(index)).map(index => byIndex.get(index))
}

export function uniqueCitedPages(answer, sources) {
  const pages = new Map()
  for (const source of citedSources(answer, sources)) if (source.page && !pages.has(source.page)) pages.set(source.page, source)
  return [...pages.values()]
}

export function normalizePassage(text) {
  return text.normalize('NFKC').replace(/\u00ad/g, '').replace(/-\s*\n\s*/g, '').replace(/\s+/g, '').toLowerCase()
}

export function passageRange(pageText, passage) {
  const normalized = normalizePassage(passage)
  if (!normalized) return null
  const text = normalizePassage(pageText)
  const start = text.indexOf(normalized)
  if (start >= 0) return { start, end: start + normalized.length }

  // PDF extraction and the browser can disagree about punctuation and headers.
  // Only highlight a long, unique verbatim run from the cited chunk.
  const width = 48
  let best = null
  for (let i = 0; i + width <= normalized.length; i += 12) {
    const anchor = normalized.slice(i, i + width)
    const at = text.indexOf(anchor)
    if (at < 0 || text.indexOf(anchor, at + 1) >= 0) continue
    let left = at, right = at + width
    while (left > 0 && text[left - 1] === normalized[i + left - at - 1]) left--
    while (right < text.length && text[right] === normalized[i + right - at]) right++
    if (!best || right - left > best.end - best.start) best = { start: left, end: right }
    i += right - at - width
  }
  return best
}
