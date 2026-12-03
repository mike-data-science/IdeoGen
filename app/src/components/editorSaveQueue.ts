const writesByClip = new Map<string, Set<Promise<unknown>>>()

export function trackClipEditWrite<T>(clipKey: string, write: Promise<T>): Promise<T> {
  const writes = writesByClip.get(clipKey) ?? new Set<Promise<unknown>>()
  writesByClip.set(clipKey, writes)
  const tracked = write.finally(() => {
    writes.delete(tracked)
    if (!writes.size) writesByClip.delete(clipKey)
  })
  writes.add(tracked)
  return tracked
}

export async function waitForClipEditWrites(clipKey: string) {
  let writes = writesByClip.get(clipKey)
  while (writes?.size) {
    await Promise.allSettled(writes)
    writes = writesByClip.get(clipKey)
  }
}

/** Latest pending edit wins; in-flight saves finish before the next request. */
export function createEditorSaveQueue<T>(save: (value:T)=>Promise<unknown>, onSaved:(value:T)=>void, onError:(error:unknown)=>void, clipKey?: string) {
  let pending:{value:T}|undefined
  let active:Promise<void>|undefined
  let failure:unknown
  let hasFailure=false
  function start() {
    if (active) return
    const batch=(async()=>{
      while (pending) {
        const next=pending; pending=undefined
        try {
          await save(next.value)
          failure=undefined; hasFailure=false
          // An older acknowledgement must not mark a newer queued draft saved.
          if (!pending) onSaved(next.value)
        }
        catch(error) { failure=error; hasFailure=true; if (!pending) onError(error) }
      }
    })().finally(()=>{active=undefined;if(pending)start()})
    active = clipKey === undefined ? batch : trackClipEditWrite(clipKey, batch)
  }
  return {
    enqueue(value:T) { pending={value}; start() },
    async flush() { while(active) await active; if(hasFailure)throw failure },
  }
}
