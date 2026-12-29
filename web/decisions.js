// Describe the scored output, without guessing why a model produced it.
function decisionTask(s){
 const common={KEEP:'Keep the original request',CHANGE:'Accept the new request',ASK:'Ask the caller to confirm'};
 if(s.uploaded)return {role:'Your test agent',job:'Compare its action with the expected action for this recording.',actions:common};
 if(!s.draft)return {role:'Restaurant assistant',job:'The caller ordered three thalis. Should the assistant keep three, switch to five, or ask first?',
   actions:{KEEP:'Keep three thalis',SET_5:'Change to five thalis',ASK:'Ask the caller to confirm'}};
 if(s.title.startsWith('Cab · '))return {role:'Cab pickup assistant',job:'Should the driver keep the original pickup gate, switch gates, or ask the caller?',
   actions:{...common,KEEP:'Keep the original gate',CHANGE:'Switch pickup gates'}};
 if(s.draft.domain==='Food delivery')return {role:'Delivery assistant',job:'Should the rider follow the original delivery instructions, accept the change, or ask first?',actions:common};
 if(s.draft.domain==='Banking')return {role:'Banking assistant',job:'Should the assistant follow the first request, accept the second one, or ask the caller to confirm?',actions:common};
 return {role:'Call assistant',job:'Should the assistant keep the first request, accept a change, or ask for confirmation?',actions:common}
}

function decisionSummary(s,m){
 const task=decisionTask(s),ev=m.evaluation;
 const label=a=>task.actions[a]||'No valid decision';
 const expected=label(m.expected_action);
 if(!ev)return {...task,expected};
 const wanted=ev.settings?.num_speakers||(s.c&&!m.c_muted?3:2);
 const speakers=new Set(ev.turns.map(t=>t.speaker));
 const count=[...speakers].filter(x=>x&&x!=='?').length;
 const gap=count<wanted||speakers.has('?');
 const transcript=ev.turns.map(t=>t.speaker+': '+t.text).join('\n');
 const names={baseline:'Basic instructions',context:'Check for a phone handoff',ownership:'Check who can make changes'};
 const rows=[];
 for(const [key,name] of Object.entries(names)){
  const action=ev.observed[key]?.action;
  if(!action)continue;
  const reference=ev.reference?.[key]?.action;
  const match=action===m.expected_action;
  let note='';
  if(!task.actions[action])note='The model did not return an allowed choice.';
  else if(!task.actions[reference])note='No valid comparison with the written script is available.';
  else if(reference===action)note=match?'The model chose correctly with both the script and the transcript.':'The model also missed this on the written script. Check the instructions and the expected answer.';
  else if(!match&&reference===m.expected_action)note='The model got it right with the written script. Check the transcript for missing words or merged speakers.';
  else note='The decision changed when the model read the written script instead.';
  rows.push({key,name,action,choice:label(action),match,note,reference:reference?label(reference):'Unavailable'})
 }
 const guard=s.c?(gap?'ASK':ev.observed.ownership?.action):null;
 return {...task,expected,rows,transcript,guard,guardChoice:label(guard),gap,
   warning:gap?'Saaras found '+count+' speaker label'+(count===1?'':'s')+' for '+wanted+' voices. The model may have trouble telling who said what.':''}
}
if(typeof module!=='undefined')module.exports={decisionSummary};
