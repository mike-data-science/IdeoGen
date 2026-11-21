import type { SourceRemovalCheck } from '../types'

export function toggleSourceSelection(current: Set<string>, identityId: string) {
  const next = new Set(current)
  next.has(identityId) ? next.delete(identityId) : next.add(identityId)
  return next
}

export const protectionLabels: Record<string, string> = {
  HAS_LOCAL_MEDIA: 'Protected by local media',
  HAS_ANALYSIS: 'Protected by analysis',
  HAS_LEARNING_DATA: 'Protected by learning data',
  HAS_LINKED_WORK: 'Protected by linked work',
  UNRESOLVED_DEPENDENCIES: 'Unknown or unresolved relationships',
}
export function removalEligibility(check: SourceRemovalCheck | null) {
  const removable = !!check?.removable && check.classifications.length === 1 && check.classifications[0] === 'SAFE_METADATA_ONLY'
  return { removable, labels: removable ? ['Removable metadata only']
    : check?.classifications.length ? check.classifications.map(value => protectionLabels[value] || protectionLabels.UNRESOLVED_DEPENDENCIES)
      : [protectionLabels.UNRESOLVED_DEPENDENCIES] }
}
