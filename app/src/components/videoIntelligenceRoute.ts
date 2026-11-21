export type LegacyRoute = { destination?: string; kind?: 'job' | 'creator' | 'source' | 'batch' | 'short' | 'compare'; recordId?: string; contextId?: string; a?: string; b?: string }
// Historical screens used local App state, not bookmarks. These aliases also accept imported native-ID links.
export function readLegacyIntelligenceRoute(hash: string): LegacyRoute | null {
  if (!/^#(?:analyzer|dataset)(?:[-/?]|$)/.test(hash)) return null
  try {
    const [path, query = ''] = hash.slice(1).split('?'), parts = path.split('/').map(decodeURIComponent), p = new URLSearchParams(query)
    const [area, section, record, tab, short] = parts
    if (area === 'analyzer-detail') return { kind: 'job', recordId: section || p.get('job_id') || '' }
    if (area === 'analyzer-source-detail') return { kind: 'creator', recordId: section || p.get('creator_id') || '' }
    if (area === 'analyzer-sources') return { destination: '#video-intelligence/discover' }
    if (area === 'analyzer-research-queue') return { destination: '#video-intelligence/discover/activity' }
    if (area === 'analyzer') {
      if (!section || ['home', 'list', 'videos'].includes(section)) return { destination: '#video-intelligence/library' }
      if (['sources', 'creators', 'catalog'].includes(section) && !record) return { destination: '#video-intelligence/discover' }
      if (['creator', 'sources', 'catalog'].includes(section) && record) return { kind: 'creator', recordId: record }
      if (['source', 'detail', 'video'].includes(section)) return { kind: 'job', recordId: record || '' }
      if (['queue', 'research-queue'].includes(section)) return { destination: '#video-intelligence/discover/activity' }
    }
    if (area === 'dataset') {
      if (!section || ['overview', 'collections', 'learning'].includes(section) && !record) return { destination: '#video-intelligence/learning' }
      if (section === 'review') return { destination: '#video-intelligence/review' }
      if (['compare', 'comparisons'].includes(section)) return p.get('a') && p.get('b') ? { kind: 'compare', recordId: '', a: p.get('a')!, b: p.get('b')! } : { destination: '#video-intelligence/compare' }
      if (['collection', 'collections', 'batch', 'intake'].includes(section) && record) return tab === 'short' && short ? { kind: 'short', recordId: short, contextId: record } : { kind: 'batch', recordId: record }
      if (section === 'source') return { kind: 'source', recordId: record || '' }
      if (section === 'short') return { kind: 'short', recordId: record || '', contextId: p.get('source') || undefined }
      if (section === 'backups') return { destination: '#video-intelligence/learning?panel=backups' }
    }
  } catch { /* Keep malformed legacy bookmarks on a controlled compatibility surface. */ }
  return { kind: 'source', recordId: '' }
}

export type IntelligenceSection = 'collections' | 'discover' | 'creator' | 'library' | 'source' | 'analyze' | 'shorts' | 'short' | 'review' | 'compare' | 'learning' | 'intake' | 'activity' | 'legacy' | 'invalid'
export type IntelligenceRoute = { reviewMode?: 'observations'; backupPanel?: boolean; section: IntelligenceSection; identityId: string | null; collectionId?: string; collectionView?: string; collectionItem?: string; creatorId?: string; shortId?: string; shortA?: string; shortB?: string; intakeId?: string; legacy?: LegacyRoute }
export function readIntelligenceRoute(hash: string): IntelligenceRoute | null {
  const legacy = readLegacyIntelligenceRoute(hash)
  if (legacy) return { section: 'legacy', identityId: null, legacy }
  if (!hash.startsWith('#video-intelligence/')) return null
  try {
    const [path, query = ''] = hash.slice('#video-intelligence/'.length).split('?')
    const params = new URLSearchParams(query)
    const parts = path.split('/').map(decodeURIComponent)
    const [area, identityId, tab, shortId] = parts
    if (parts.some(part => !part)) return { section: 'invalid', identityId: null }
    if (parts.length === 1 && area === 'analyze') return { section: 'collections', identityId: null }
    if (area === 'collections' && parts.length === 2) return { section: 'collections', identityId: null, collectionId: identityId, ...(params.get('view') && ['overview','sources','references','matches','insights'].includes(params.get('view')!) ? { collectionView: params.get('view')! } : {}), ...(params.get('item') ? { collectionItem: params.get('item')! } : {}) }
    if (parts.length === 1 && ['library', 'discover', 'review', 'compare', 'learning'].includes(area)) return { section: area as IntelligenceSection, identityId: null, ...(area === 'review' && params.get('mode') === 'observations' ? { reviewMode: 'observations' as const } : {}), ...(area === 'learning' && params.get('panel') === 'backups' ? { backupPanel: true } : {}) }
    if (area === 'discover' && parts.length === 2 && identityId === 'activity') return { section: 'activity', identityId: null }
    if (area === 'intake' && parts.length === 2) return { section: 'intake', identityId: null, intakeId: identityId }
    if (area === 'creator' && parts.length === 2 && /^\d+$/.test(identityId)) return { section: 'creator', identityId: null, creatorId: identityId }
    if (area === 'analyze' && parts.length === 2) return { section: 'analyze', identityId }
    if (area === 'source' && parts.length === 2) return { section: 'source', identityId }
    if (area === 'source' && parts.length === 3 && tab === 'compare') return { section: 'compare', identityId, shortA: params.get('a') || undefined, shortB: params.get('b') || undefined }
    if (area === 'source' && parts.length === 3 && tab === 'learning' && params.get('intake')) return { section: 'learning', identityId, intakeId: params.get('intake')! }
    if (area === 'source' && parts.length === 3 && ['analyze', 'shorts', 'learning'].includes(tab)) return { section: tab as IntelligenceSection, identityId }
    if (area === 'source' && parts.length === 4 && tab === 'short') return { section: 'short', identityId, shortId }
  } catch { /* Invalid encoded routes remain in the workspace error surface. */ }
  return { section: 'invalid', identityId: null }
}
export function intelligenceHash(section: IntelligenceSection, identityId: string | null = null, shortId?: string, pair?: { mode?: 'observations'; panel?: 'backups'; a?: string; b?: string; intake?: string; view?: string; item?: string }) {
  if (section === 'collections') {
    const query = new URLSearchParams({ ...(pair?.view && pair.view !== 'overview' ? { view: pair.view } : {}), ...(pair?.item ? { item: pair.item } : {}) }).toString()
    return identityId ? `#video-intelligence/collections/${encodeURIComponent(identityId)}${query ? '?' + query : ''}` : '#video-intelligence/analyze'
  }
  if (section === 'activity') return '#video-intelligence/discover/activity'
  if (section === 'review' && pair?.mode === 'observations') return '#video-intelligence/review?mode=observations'
  if (section === 'intake' && (pair?.intake || identityId)) return `#video-intelligence/intake/${encodeURIComponent(pair?.intake || identityId!)}`
  if (section === 'creator' && identityId) return `#video-intelligence/creator/${encodeURIComponent(identityId)}`
  if (identityId && ['source', 'analyze', 'shorts', 'short', 'compare', 'learning'].includes(section)) {
    const source = `#video-intelligence/source/${encodeURIComponent(identityId)}`
    if (section === 'learning' && pair?.intake) return `${source}/learning?${new URLSearchParams({ intake: pair.intake })}`
    if (section === 'compare') {
      const query = new URLSearchParams({ ...(pair?.a ? { a: pair.a } : {}), ...(pair?.b ? { b: pair.b } : {}) }).toString()
      return `${source}/compare${query ? '?' + query : ''}`
    }
    return section === 'source' ? source : `${source}/${section}${section === 'short' && shortId ? '/' + encodeURIComponent(shortId) : ''}`
  }
  return `#video-intelligence/${section}${section === 'learning' && pair?.panel === 'backups' ? '?panel=backups' : ''}`
}
