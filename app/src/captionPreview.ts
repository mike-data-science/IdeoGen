import captionStyles from '../../pipeline/ideogen_pipeline/captions/styles_v2.json'

const stopWords = new Set('a an the and but or so if to of in on at for with as is was were be been being i we you he she it they this that my our their like know just really very um uh then get can do did have has had will would could should there here up down out'.split(' '))
export function emphasisRank(word: string) {
  const token = word.toLowerCase().replace(/[.,!?;:]+$/g, '')
  if (/[0-9]/.test(word)) return 4
  if (['not', 'never', 'no', 'but', 'instead', 'without'].includes(token)) return 3
  if (!stopWords.has(token) && (captionStyles.emphasis_words.includes(token) || /^[A-Z]/.test(word) && token.length > 2)) return 2
  return !stopWords.has(token) && token.length > 4 ? 1 : 0
}

export function previewCaption(words: string[], font: string, size: number, width: number, maxLines: number, emphasisCount: number, uppercase = false) {
  const measure = document.createElement('canvas').getContext('2d')!
  measure.font = `700 ${size}px "${font}"`
  const shown = words.map(word => uppercase ? word.toUpperCase() : word)
  const length = (tokens: string[]) => measure.measureText(tokens.join(' ')).width
  let lines = [shown]
  if (maxLines > 1 && words.length > 1 && length(shown) > width) {
    const splits = shown.slice(1).map((_, i) => i + 1)
    const split = splits.sort((a, b) => Math.max(length(shown.slice(0, a)), length(shown.slice(a))) - Math.max(length(shown.slice(0, b)), length(shown.slice(b))))[0]
    lines = [shown.slice(0, split), shown.slice(split)]
  }
  const fitted = Math.min(size, Math.max(16, Math.floor(size * width / Math.max(1, ...lines.map(length)))))
  const emphasized = words.map((word, i) => ({ rank: emphasisRank(word), i })).sort((a, b) => b.rank - a.rank || a.i - b.i).slice(0, emphasisCount).filter(item => item.rank > 0).map(item => item.i)
  return { lines, size: fitted, emphasized }
}
