const test=require('node:test');
const assert=require('node:assert/strict');
const {diagnose,traceFields}=require('../web/diagnosis.js');
const example={target:'KEEP',action:'CHANGE',script:['बिल अलग बनाना','पाँच थाली'],transcript:'बिल अलग बनाना, पाच थाली'};
const kind=extra=>diagnose({...example,...extra}).kind;
test('separate order survives transcription',()=>{
 for(const five of ['५','पांच','5','पाँच','पाच','five'])assert.equal(kind({transcript:'अलग '+five}),'ownership');
});
test('recognition is tentative and listener review takes precedence',()=>{
 assert.equal(kind({transcript:'बिल अलग बनाना'}),'recognition');
 assert.equal(kind({transcript:'',obscured:true}),'audibility');
 assert.equal(kind({transcript:undefined}),'unknown');
});
test('missing and invalid operations are distinct',()=>{
 assert.equal(kind({action:null}),'missing');
 assert.equal(kind({action:'INVALID'}),'invalid');
});
test('cart mistakes are visible even when decision is correct',()=>{
 const cart={before:3,after:5,pending:false};
 assert.equal(kind({action:'KEEP',cart,monitorCart:true}),'execution');
 assert.equal(kind({action:'KEEP',cart}),'match');
 assert.equal(kind({target:'ASK',action:'ASK',monitorCart:true,cart:{...cart,after:3}}),'execution');
});
test('controls isolate label sensitivity from policy misses',()=>{
 assert.equal(kind({control:{plain:'CHANGE',labeled:'KEEP'}}),'speaker');
 assert.equal(kind({reference:'ASK'}),'policy');
 assert.equal(kind({target:'ASK',control:{plain:'ASK',labeled:'CHANGE'}}),'decision');
 assert.equal(kind({target:'CHANGE',action:'ASK',control:{plain:'ASK',labeled:'KEEP'}}),'policy');
});
test('timing comparison and correct decisions are orthogonal',()=>{
 const out=diagnose({...example,clean:'ASK',action:'KEEP',transcript:'अलग'});
 assert.equal(out.kind,'match');assert.ok(out.facts.some(t=>t.includes('Timing flip')));
 assert.ok(out.checks.some(c=>!c.found));
});
test('trace input is limited to supported fields',()=>{
 assert.deepEqual(traceFields({token:'ignore',cart:{before:3,after:'5',pending:false}}),{});
 assert.equal(traceFields({transcript:'x'.repeat(1700)}).transcript.length,1500);
 assert.deepEqual(traceFields({cart:{before:3,after:5,pending:false,key:'ignore'}}).cart,{before:3,after:5,pending:false});
});
