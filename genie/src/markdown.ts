export function removeRestaurantTables(markdown: string): string {
  const lines = markdown.split('\n')
  const kept: string[] = []
  let inTable = false
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index]
    const isHeader = line.includes('|') && /^\s*\|?.+\|.+\|?\s*$/.test(line)
    const isSeparator = /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(lines[index + 1] ?? '')
    if (!inTable && isHeader && isSeparator) { inTable = true; index += 1; continue }
    if (inTable && /^\s*\|.*\|\s*$/.test(line)) continue
    if (inTable && !/^\s*$/.test(line)) inTable = false
    if (!inTable) kept.push(line)
  }
  return kept.join('\n').trim()
}
