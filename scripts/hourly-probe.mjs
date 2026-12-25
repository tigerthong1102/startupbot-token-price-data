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
export function fullReadDue(rep,event,schedule,hour){if(event==='workflow_dispatch'||schedule==='37 4 * * *')return true;if(!rep.changed)return false;
 // A dated pilot has no writable trusted head to remember a newly seen upstream version; bound rescans.
 return [1,7,13,19].includes(hour);}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){const r=await probe(),event=process.env.GITHUB_EVENT_NAME||'workflow_dispatch',schedule=process.env.SCHEDULE||'',hour=new Date().getUTCHours(),full=fullReadDue(r,event,schedule,hour);
 if(process.env.GITHUB_OUTPUT)fs.appendFileSync(process.env.GITHUB_OUTPUT,'full='+String(full)+'\n');
 const publicMsg='### Hourly source metadata signal\n\nThree public HTTP validators as of '+r.observedAt+'. '+(r.changed?'At least one differs from the saved public baseline.':'All matched the saved public baseline.')+' This is **not** a verified change to a price. '+(full?'A full source-rights and price check follows.':'No full catalog downloads in this probe.')+'\n';if(process.env.GITHUB_STEP_SUMMARY)fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY,publicMsg);console.log(JSON.stringify({...r,fullRead:full,publication:false}));}
