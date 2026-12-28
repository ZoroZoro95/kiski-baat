// Only caller WAVs with identical hashes and recorded outcomes enter the score.
function pairRuns(fixtures,before,after){
 const index=run=>{
   const lookup=new Map();
   for(const item of run.results)lookup.set(item.sha,lookup.has(item.sha)?null:item);
   return lookup
 };
 const left=index(before),right=index(after),pairs=[],seen=new Set();
 const stats={before:0,after:0,fixed:0,regressed:0,missed:0,retained:0};
 for(const row of fixtures){
   const a=left.get(row.sha),b=right.get(row.sha);
   if(!a?.action||!b?.action||seen.has(row.sha))continue;
   seen.add(row.sha);
   const was=a.action===row.target,now=b.action===row.target;
   const status=was?(now?'retained':'regressed'):(now?'fixed':'missed');
   stats.before+=Number(was);stats.after+=Number(now);stats[status]++;
   pairs.push({row,a,b,status})
 }
 return {pairs,stats}
}
function sameCalls(base,next){
 return base.length>0&&base.length===next.length&&base.every((call,i)=>
   call.turns.length===next[i].turns.length&&call.turns.every((t,j)=>
     t.sha&&t.sha===next[i].turns[j].sha&&t.expected===next[i].turns[j].expected))
}
if(typeof module!=='undefined')module.exports={pairRuns,sameCalls};
