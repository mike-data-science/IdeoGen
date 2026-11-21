import test from 'node:test'
import assert from 'node:assert/strict'
import {centeredCrop,adjustCrop} from '../src/sourceCrop.ts'
for(const [preset,x,w] of [['free',0,1920],['1:1',420,1080],['3:4',555,810],['4:3',240,1440],['9:16',656.25,607.5]])test(`1920×1080 ${preset} source-space geometry`,()=>{
 const c=centeredCrop(1920,1080,preset);assert.equal(c.x,x/1920);assert.equal(c.width,w/1920);assert.equal(c.y,0);assert.equal(c.height,1)
})
test('movement stays in source; ratio-preserving handles never exceed bounds',()=>{
 const c=centeredCrop(1920,1080,'1:1');const moved=adjustCrop(c,'move',10,-10,16/9)
 assert.equal(moved.x,1-c.width);assert.equal(moved.y,0)
 for(const handle of ['n','s','e','w','nw','ne','sw','se'])for(const delta of [-.2,.2]){
  const r=adjustCrop(c,handle,delta,delta,16/9)
  assert(r.x>=0&&r.y>=0&&r.width>0&&r.height>0&&r.x+r.width<=1.000001&&r.y+r.height<=1.000001)
  assert(Math.abs(r.width*1920/(r.height*1080)-1)<.00001)
 }
 const free=adjustCrop(centeredCrop(1920,1080),'se',-.2,-.1,16/9);assert.equal(free.width,.8);assert.equal(free.height,.9)
})
