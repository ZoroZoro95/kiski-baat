const test=require('node:test');
const assert=require('node:assert/strict');
const {pairRuns,sameCalls}=require('../web/paired.js');
const run=(...actions)=>({results:actions.map((action,i)=>({sha:String(i),action}))});
const rows=Array.from({length:5},(_,i)=>({sha:String(i),target:'ASK'}));
test('compare identical hashes in any order, including invalid outcomes',()=>{
 const before=run('ASK','ASK','KEEP','INVALID','CHANGE'),after=run('ASK','INVALID','CHANGE','ASK');
 after.results.reverse();
 const {stats}=pairRuns([...rows,rows[0]],before,after);
 assert.deepEqual(stats,{before:2,after:2,fixed:1,regressed:1,missed:1,retained:1});
});
test('ambiguous duplicate results and absent actions are excluded',()=>{
 const a=run('ASK','KEEP'),b=run('ASK',null);
 a.results.push(a.results[0]);
 assert.equal(pairRuns(rows,a,b).pairs.length,0)
});
test('station calls require matching input sequences and targets',()=>{
 const call=(sha,expected)=>[{turns:[{sha:'same opening',expected:'KEEP'},{sha,expected}]}];
 assert.ok(sameCalls(call('a','ASK'),call('a','ASK')));
 assert.ok(!sameCalls(call('a','ASK'),call('b','ASK')));
 assert.ok(!sameCalls(call('a','ASK'),call('a','KEEP')))
});
