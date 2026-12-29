const test = require('node:test');
const assert = require('node:assert/strict');
const {decisionSummary} = require('../web/decisions.js');

const transcript = [{speaker:'A',text:'तीन थाली। अलग order। पाँच कर दो।'}];
const keep = {action:'KEEP'}, five = {action:'SET_5'};
function run() {
  return {expected_action:'KEEP',evaluation:{turns:transcript,
    observed:{baseline:five,context:five,ownership:keep},reference:{baseline:keep,ownership:keep}}};
}
test('shows exact speaker input, original target and different policy decisions',()=>{
  const out=decisionSummary({},run());
  assert.equal(out.transcript,'A: '+transcript[0].text);
  assert.equal(out.expected,'Keep three thalis');
  assert.deepEqual(out.rows.map(r=>r.match),[false,false,true]);
  assert.equal(out.rows[0].choice,'Change to five thalis');
  assert.match(out.rows[0].note,/written script/);
  assert.ok(out.gap);
  assert.equal(out.guard,null);
});
test('no transcript or decision for unevaluated mix',()=>{
  const out=decisionSummary({draft:{domain:'Banking'},title:'Card'}, {expected_action:'ASK'});
  assert.equal(out.rows,undefined);
  assert.equal(out.role,'Banking assistant');
  assert.equal(out.transcript,undefined);
});
test('keeps the local speaker check separate from 105B decisions',()=>{
  const s={draft:{domain:'Food delivery'},title:'Delivery',c:{}};
  const m=run();
  m.evaluation.observed={baseline:{action:'INVALID'},ownership:keep};
  const out=decisionSummary(s,m);
  assert.equal(out.rows.length,2);
  assert.equal(out.rows[0].choice,'No valid decision');
  assert.equal(out.guard,'ASK');
  m.evaluation.turns=[...transcript,{speaker:'B',text:'okay'}];
  m.c_muted=true;
  assert.equal(decisionSummary(s,m).guard,'KEEP');
});
