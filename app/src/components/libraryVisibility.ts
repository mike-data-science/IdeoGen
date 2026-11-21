import type { LibraryItem } from '../types'
export type VisibilityFilter = 'active' | 'archived' | 'all'
export const visibleInLibrary = (item: Pick<LibraryItem, 'visibility_state'>, filter: VisibilityFilter) => filter === 'all' || (item.visibility_state || 'active') === filter
export const libraryActions = (state: LibraryItem['visibility_state'], removable: boolean) => state === 'archived'
  ? ['Open', 'Restore to Library'] : ['Open', 'Analyze', 'Archive', ...(removable ? ['Remove from Library'] : [])]
