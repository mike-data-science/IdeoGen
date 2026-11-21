import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import type { LibraryAnalysisStatus } from '../types'

export type EvidenceResource<T> = { data: T | null; loading: boolean; error: string; retry: () => void }

function useEvidenceResource<T>(identityId: string | null, loader: (identityId: string) => Promise<T>, availability: string | undefined): EvidenceResource<T> {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const retry = useCallback(() => setAttempt(value => value + 1), [])
  useEffect(() => {
    if (!identityId) return
    let active = true
    setLoading(true); setError('')
    loader(identityId).then(result => { if (active) setData(result) })
      .catch(() => { if (active) setError('Cached evidence could not load. Please retry.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [identityId, loader, availability, attempt])
  return { data, loading: loading || !data && !error, error, retry }
}

// Source owns these resources; playhead and inspector tabs never participate in request dependencies.
export function useSourceEvidence(identityId: string | null, analysis: LibraryAnalysisStatus | null) {
  const transcript = useEvidenceResource(identityId, api.libraryTranscript, analysis?.evidence_states?.transcript)
  const story = useEvidenceResource(identityId, api.libraryStory, analysis?.evidence_states?.story)
  const visual = useEvidenceResource(identityId, api.libraryVisual, analysis?.evidence_states?.visual)
  const audio = useEvidenceResource(identityId, api.libraryAudio, analysis?.evidence_states?.audio)
  return { transcript, story, visual, audio }
}
export type SourceEvidenceResources = ReturnType<typeof useSourceEvidence>
