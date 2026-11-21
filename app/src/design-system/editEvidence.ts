export interface EditEvidence {
  duration_ms?: number
  retention_edit?: { audit?: { execution_status?: string; safety_status?: string } }
  edit_decisions?: { retained_ranges_ms?: Array<[number, number]>; removed_ranges?: Array<{ start_ms?: number; end_ms?: number }> }
  tracks?: {
    captions?: Array<{ style?: { name?: string } }>
    broll?: unknown[]
    sfx?: unknown[]
  }
  final_audio_loudness?: { after?: { input_i?: number; input_tp?: number }; target_lufs?: number }
}

export function sourceToOutputTime(time: number, rangeStart: number, timeline?: EditEvidence) {
  const retained = timeline?.edit_decisions?.retained_ranges_ms
  if (!retained?.length) return Math.max(0, time - rangeStart)
  let elapsed = 0
  for (const [start, end] of retained) {
    if (time * 1000 < end) return elapsed + Math.max(0, time - start / 1000)
    elapsed += (end - start) / 1000
  }
  return elapsed
}

export function outputToSourceTime(time: number, rangeStart: number, timeline?: EditEvidence) {
  const retained = timeline?.edit_decisions?.retained_ranges_ms
  if (!retained?.length) return rangeStart + time
  let remaining = time * 1000
  for (const [start, end] of retained) {
    if (remaining < end - start) return (start + remaining) / 1000
    remaining -= end - start
  }
  return retained[retained.length - 1][1] / 1000
}
