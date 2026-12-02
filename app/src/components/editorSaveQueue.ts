/** Latest pending edit wins; in-flight saves finish before the next request. */
export function createEditorSaveQueue<T>(save: (value:T)=>Promise<unknown>, onSaved:(value:T)=>void, onError:(error:unknown)=>void) {
  let pending:{value:T}|undefined
  let active:Promise<void>|undefined
  let failure:unknown
  let hasFailure=false
  function start() {
    if (active) return
    active=(async()=>{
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
  }
  return {
    enqueue(value:T) { pending={value}; start() },
    async flush() { while(active) await active; if(hasFailure)throw failure },
  }
}
