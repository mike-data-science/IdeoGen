import type { LibraryAnalysisStatus } from '../types'

export const sourceStatusLabel = (analysis: LibraryAnalysisStatus) => {
  const state = analysis.analysis_state
  if (state === 'failed' && analysis.has_usable_previous_analysis) return 'Latest run failed — previous analysis available'
  return ({ never_analyzed: 'Not analyzed', queued: 'Analysis queued', running: 'Analyzing source',
    complete: 'Analysis complete', partial: 'Partial analysis', failed: 'Analysis needs attention',
    interrupted: 'Analysis interrupted', unknown: 'Analysis status unknown' } as Record<string, string>)[state || '']
    || ({ completed: 'Analysis complete', failed: 'Analysis needs attention', running: 'Analyzing source',
      queued: 'Analysis queued', not_analyzed: 'Not analyzed' } as Record<string, string>)[analysis.status] || 'Analysis status unknown'
}
