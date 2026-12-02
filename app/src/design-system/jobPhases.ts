export const jobPhases = [
  { name: 'Prepare', stages: ['source', 'ingest', 'worker_queued', 'downloading', 'uploading'], failure: 'Could not prepare the source. Check that the link or file is available.' },
  { name: 'Understand', stages: ['asr', 'diarize', 'events', 'clipping_evidence'], failure: 'Could not finish analyzing the source.' },
  { name: 'Choose moments', stages: ['candidates', 'semantic_compression', 'score'], failure: 'Could not finish choosing moments.' },
  { name: 'Edit', stages: ['retention_edit_planner', 'micro_speech_cleanup', 'safe_edit_execution', 'camera', 'visual_join_treatment', 'ai_edit_plan'], failure: 'Could not finish preparing the edits.' },
  { name: 'Render', stages: ['render'], failure: 'Could not render all clips.' },
  { name: 'Source analysis', stages: ['source_analysis'], failure: 'Could not finish indexing the source.' },
] as const
export const phaseForStage = (id?: string | null) => jobPhases.find(phase => (phase.stages as readonly string[]).includes(id ?? ''))

export function showProjectClips(status: string, hasRenderedClips: boolean, requested?: 'lifecycle' | 'clips') {
  if (status === 'done') return true
  return hasRenderedClips && (requested === 'clips' || (requested !== 'lifecycle' && status !== 'failed'))
}
