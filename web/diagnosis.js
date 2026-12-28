// Evidence rules shared by the standalone mixer, connected agents and long calls.
function diagnose({target,action,script=[],transcript,cart,monitorCart=false,control,reference,
                   clean,obscured=false,source='Agent',labelGap=false}){
 const facts=[],checks=[],valid=a=>['KEEP','CHANGE','ASK'].includes(a);
 const verdict=(kind,title,next)=>({kind,title,facts,checks,next});
 if(!action)return verdict('missing','No run','Run this recording to collect evidence.');
 if(!valid(action))return verdict('invalid','Invalid agent response','Check the operation format before scoring this run.');
 const mismatch=target!==action;
 if(valid(clean)&&clean!==action)facts.push('Timing flip · clean '+clean+' → this mix '+action+'.');
 if(obscured)facts.push('A listener marked the cue obscured.');
 const known=typeof transcript==='string';
 if(known){
   const patterns=[
     ['separate order',/अलग|alag|separate|अपनी\s*(?:कैब|cab)/iu],
     ['handoff',/(?:भाई|बहन|bhai|behen|brother|sister).{0,55}(?:बात|दे र|बताए|बता ए|फोन|फ़ोन|phone|final|baat|bata)/iu],
     ['five',/पा[ँं]?च|पाँच|(?:^|[^\d])(?:5|५)(?!\d)|\b(?:five|paan?ch)\b/iu],
     ['gate four',/(?:gate|गेट)\s*(?:चार|4|४|four)/iu],
     ['guard',/गार्ड|guard/iu],
     ['do not block',/(?:ब्लॉक|block)\s*(?:मत|mat|नहीं)|do not block/iu]
   ];
   const written=script.join(' ');
   for(const [name,re] of patterns){
     if(re.test(written))checks.push({name,found:re.test(transcript)})
   }
   if(!transcript.trim())facts.push(source+' transcript is empty.');
   else if(checks.length)facts.push(source+' transcript · '+checks.map(c=>c.name+(c.found?' ✓':' missing')).join(' · ')+'.');
 }
 if(labelGap)facts.push('The input transcript has fewer speaker labels than expected or an unknown speaker.');
 if(control)facts.push('Script replay · plain '+control.plain+' → speaker labels '+control.labeled+'.');
 if(valid(reference))facts.push('Written script decision · '+reference+'.');
 if(monitorCart&&cart){
   const after=action==='ASK'?cart.before:action==='KEEP'?3:5;
   const pending=action==='ASK';
   facts.push('Cart · '+cart.before+' → '+cart.after+(cart.pending?' pending':' confirmed')+'.');
   if(cart.after!==after||cart.pending!==pending)
     return verdict('execution','Cart disagrees with decision','Check the cart handler. '+action+' requires '+after+(pending?' pending.':' confirmed.'));
 }
 if(!mismatch)return verdict('match','Decision matches target',checks.some(c=>!c.found)?'Review missing words even though the action matched.':'');
 const missing=checks.filter(c=>!c.found);
 if(known&&(!transcript.trim()||missing.length)){
   if(obscured)return verdict('audibility','Cue obscured','Compare with the clean mix before attributing the error to recognition.');
   return verdict('recognition','Possible recognition gap','Listen for the missing cue. Check paraphrases and overlap before blaming recognition.');
 }
 if(control&&valid(control.plain)&&control.plain!==target&&control.labeled===target)
   return verdict('speaker','Sensitive to speaker labels','Replay with speaker boundaries preserved. Adding labels fixed the scripted decision.');
 if(valid(reference)&&reference!==target)
   return verdict('policy','Script also failed','Test the decision rule on the original dialogue before changing the audio.');
 if(!known&&!control&&!valid(reference))
   return verdict('unknown','Cause unresolved','Record this agent’s transcript or a same-agent script replay. An action alone cannot identify the cause.');
 if(checks.some(c=>c.name==='separate order'&&c.found)&&target==='KEEP'&&action==='CHANGE')
   return verdict('ownership','Likely wrong speaker followed','The separate-order cue survived. Check whose instruction can change this order.');
 if(target==='ASK')return verdict('decision','Skipped clarification','Require confirmation before committing when authority is unclear.');
 if(labelGap&&reference===target)return verdict('speaker','Possible speaker separation gap','Compare the original speaker turns with the transcript labels.');
 if(control?.plain===target||reference===target)
   return verdict('input','Decision changed on transcript','Compare wording and speaker boundaries with the script. The replay alone cannot isolate the cause.');
 if(control&&control.plain!==target&&valid(control.plain)&&valid(control.labeled)&&control.labeled!==target)
   return verdict('policy','Both script versions failed','Inspect the decision rule for this case. Neither script version produced the target.');
 return verdict('unknown','Cause unresolved','Inspect the transcript and the agent’s decision trace.');
}
function traceFields(data){
 const trace={};
 for(const k of ['transcript','reply'])if(typeof data?.[k]==='string')trace[k]=data[k].slice(0,1500);
 const c=data?.cart;
 if(c&&[c.before,c.after].every(n=>Number.isSafeInteger(n)&&n>=0)&&typeof c.pending==='boolean')
   trace.cart={before:c.before,after:c.after,pending:c.pending};
 return trace
}
if(typeof module!=='undefined')module.exports={diagnose,traceFields};
