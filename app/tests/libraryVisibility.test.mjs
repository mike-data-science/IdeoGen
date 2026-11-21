import test from 'node:test'
import assert from 'node:assert/strict'
import { visibleInLibrary, libraryActions } from '../src/components/libraryVisibility.ts'

test('visibility filters show active, archived, or all without changing sources', () => {
  const items = [{ visibility_state: 'active' }, { visibility_state: 'archived' }, {}]
  assert.equal(items.filter(item => visibleInLibrary(item, 'active')).length, 2)
  assert.equal(items.filter(item => visibleInLibrary(item, 'archived')).length, 1)
  assert.equal(items.filter(item => visibleInLibrary(item, 'all')).length, 3)
  assert.deepEqual(items[1], { visibility_state: 'archived' })
})

test('menus prefer archive and expose removal only when safe', () => {
  assert.deepEqual(libraryActions('active', false), ['Open', 'Analyze', 'Archive'])
  assert.deepEqual(libraryActions('active', true), ['Open', 'Analyze', 'Archive', 'Remove from Library'])
  assert.deepEqual(libraryActions('archived', true), ['Open', 'Restore to Library'])
})
