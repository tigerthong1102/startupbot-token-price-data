// Low-bandwidth change detection only. A weak validator is *not* a price, signature, or reuse authorization.
import fs from 'node:fs';import {pathToFileURL} from 'node:url';import {SOURCES} from './catalog.mjs';import baseline from '../data/probe-baseline.json' with {type:'json'};
const etag=v=>typeof v==='string'&&/^(?:W\/)?"[\x21\x23-\x7e]{1,160}"$/.test(v);
export async function probe(fetcher=fetch,hints=baseline){
 const ids=Object.keys(SOURCES).sort();if(hints.schema!=='startupbot.conditional-probe-baseline/v1'||Object.keys(hints.sources).sort().join()!==ids.join())throw Error('Invalid baseline source set');
 const rows=[];for(const id of ids){const ref=hints.sources[id],url=SOURCES[id];if(!etag(ref.etag)||!/^([a-f0-9]{64})$/.test(ref.sha))throw Error('Invalid conditional source validator');
  const res=await fetcher(url,{method:'HEAD',headers:{accept:id==='cloudflare'?'text/plain':'application/json, text/plain;q=0.8','user-agent':'StartupBot/1.0 licensed catalog refresh (+https://startupbot.ai/)','if-none-match':ref.etag},redirect:'error',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(12000)});
  try{if(res.url!==url||![200,304].includes(res.status))throw Error('Conditional source unavailable; do not retry automatically: '+id);const v=res.headers.get('etag');if(v!==null&&!etag(v))throw Error('Invalid response validator');const same=v!==null&&v.replace(/^W\//,'')===ref.etag.replace(/^W\//,'');
   if(res.status===304&&v!==null&&!same)throw Error('Contradictory conditional source reply');
   rows.push({source:id,unchanged:res.status===304||same,http:res.status});
  }finally{await res.body?.cancel();}
 }return{schema:'startupbot.source-probe/v1',observedAt:new Date().toISOString(),checked:rows.length,changed:rows.some(r=>!r.unchanged),rows};
}
export const schedules=Object.freeze({daily:'37 4 * * *',windows:'37 1,7,13,19 * * *',probe:'37 0,2-3,5-6,8-12,14-18,20-23 * * *'});
// Read the trigger's scheduled identity, not its delayed wall-clock execution time.
export function mode(event,schedule){
 if(event==='workflow_dispatch'&&!schedule)return 'full';
 if(event!=='schedule')return 'skip';
 if(schedule===schedules.daily)return 'full';
 if(schedule===schedules.windows)return 'conditional';
 if(schedule===schedules.probe)return 'probe';
 return 'skip';
}
export function fullReadDue(rep,event,schedule){const m=mode(event,schedule);return m==='full'||(m==='conditional'&&rep?.changed===true);}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const event=process.env.GITHUB_EVENT_NAME||'workflow_dispatch',schedule=process.env.SCHEDULE||'',m=mode(event,schedule);
 if(m==='skip')throw Error('Unrecognized schedule; no upstream requests');
 const r=m==='full'?null:await probe(),full=fullReadDue(r,event,schedule);
 if(process.env.GITHUB_OUTPUT)fs.appendFileSync(process.env.GITHUB_OUTPUT,'full='+String(full)+'\n');
 const message=r?'Three public HTTP validators as of '+r.observedAt+'. '+(r.changed?'At least one differs from the reviewed baseline.':'All matched the reviewed baseline.')+' This is not a verified price change.':'Daily or manually requested full source-rights and data verification (does not depend on HEAD availability).';
 const summary='### Public source check\n\n'+message+' '+(full?'A full rights/data check follows.':'No catalog downloads.')+'\n';if(process.env.GITHUB_STEP_SUMMARY)fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY,summary);
 console.log(JSON.stringify({probe:r,fullRead:full,publication:false}));}
