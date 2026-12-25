import {condition,routingEvidence,freshCutoff,retentionMs} from '../ui/rate-semantics.mjs';import {offerKey} from '../ui/identity.mjs';
import {support} from './support.mjs';
import {createHash} from 'node:crypto';
export const DAY=86400000;
export const SOURCES={modelsdev:'https://models.dev/api.json?type=all',litellm:'https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json',cloudflare:'https://raw.githubusercontent.com/cloudflare/cloudflare-docs/production/src/content/docs/workers-ai/platform/pricing.mdx'};
export const LICENSES={modelsdev:'MIT',litellm:'MIT',cloudflare:'CC-BY-4.0'};
export const primaryLinks={openai:'https://developers.openai.com/api/docs/pricing',anthropic:'https://platform.claude.com/docs/en/about-claude/pricing',google:'https://aistudio.google.com/docs/pricing',xai:'https://docs.grok.com/developers/pricing',deepseek:'https://api-docs.deepseek.com/quick_start/pricing/','cloudflare-workers-ai':'https://developers.cloudflare.com/workers-ai/platform/pricing/'};
export const digest=(x)=>createHash('sha256').update(typeof x==='string'?x:JSON.stringify(x)).digest('hex');
const routes={openai:'openai',anthropic:'anthropic',google:'gemini',xai:'xai',mistral:'mistral',groq:'groq',cerebras:'cerebras',deepinfra:'deepinfra',togetherai:'together_ai','fireworks-ai':'fireworks_ai',moonshotai:'moonshot',minimax:'minimax',zai:'zai','alibaba':'dashscope',openrouter:'openrouter',deepseek:'deepseek'};
const ratedRoutes=new Set([...Object.keys(routes),'vercel','amazon-bedrock','azure','azure-cognitive-services','alibaba-cn','google-vertex','digitalocean','fireworks-ai','novita-ai','siliconflow','siliconflow-cn','nvidia','cloudflare-workers-ai','huggingface','nebius','perplexity','openai-compatible','qiniu-ai','databricks','cerebras','venice','prime','sambanova','baseten','lambda','fastly','watsonx','tencent-tokenhub','volcengine','snowflake-cortex','cohere']);
const directLabs=new Set(['openai','anthropic','google','xai','mistral','deepseek','moonshotai','moonshotai-cn','minimax','minimax-cn','zai','zhipuai','cohere']);const brokers=new Set(['openrouter','amazon-bedrock','azure','azure-cognitive-services','google-vertex','fireworks-ai','groq','togetherai','deepinfra','cloudflare-workers-ai','cloudflare-ai-gateway','huggingface','novita-ai','siliconflow','siliconflow-cn','vercel','cerebras','digitalocean','nebius','snowflake-cortex']);
const record=x=>x!==null && !Array.isArray(x) && typeof x==='object';
const okay=(s,max)=>typeof s==='string'&&s.length>0&&s.length<=max&&!/[\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/u.test(s);
const idok=s=>okay(s,230)&&!/\s|[<>"'`\\]/u.test(s)&&!['__proto__','constructor','prototype'].includes(s);
const kindOK=x=>x===undefined||x==='chat';
const mod=(x,which)=>Array.isArray(x?.[which])&&x[which].includes('text');
export function decimal(x,shift=0){
 if (!(typeof x==='number'||typeof x==='string'))return null;
 const s=String(x),m=/^(0|[1-9]\d{0,7})(?:\.(\d{1,16}))?(?:e-(\d{1,2}))?$/i.exec(s); if(!m)return null;
 const scale=(m[2]?.length||0)+Number(m[3]||0)-shift;
 if(Math.abs(scale)>22)return null;
 let n=BigInt(m[1]+(m[2]||''));if(n===0n)return '0';
 if(scale<=0) n*=10n**BigInt(-scale);
 let val=n.toString(); if(scale>0){val=val.padStart(scale+1,'0');val=val.slice(0,-scale)+'.'+val.slice(-scale).replace(/0+$/,'');val=val.replace(/\.$/,'');}
 return Number(val)<=1000000?val:null;
}
const pair=(a,b,shift=0)=>{const input=decimal(a,shift),output=decimal(b,shift);return input!==null&&output!==null?{input,output}:null;};
const comp=(a,b)=>a<b?-1:a>b?1:0;
const key=(r,id)=>r+'\u001f'+id;
const terms={unit:'USD per 1000000 uncached input / generated output text tokens',rateType:'public-list-price',excludes:['tax','cached input','batch unless explicit route','tools','search','image','audio','private discounts','regional differences'],purpose:'display-only; not billing or account entitlement'};
export function officialCF(doc){
 if(!doc.includes('Workers AI')||!doc.includes('neurons'))throw Error('Unrecognized Workers AI document');
 const sections=[...doc.matchAll(/^## (.+)$/gm)];const i=sections.findIndex(m=>/^(?:Text generation|Text generation model|LLM model) pricing$/i.test(m[1]));
 if(i<0)throw Error('Workers AI text section changed');
 const lines=doc.slice(sections[i].index,sections[i+1]?.index||doc.length).split(/\r?\n/), rates=new Map();let candidateCount=0;
 for(const l of lines){
  const c=l.trim().split('|').map(x=>x.trim());if(c.length!==5||!c[1].startsWith('@cf/'))continue;
  candidateCount++;const id=c[1],p=c[2],price=(word)=>[...p.matchAll(new RegExp('\\$([0-9]+(?:\\.[0-9]+)?) per M '+word+' tokens','gi'))];
  const a=price('input'),b=price('output');if(a.length!==1||b.length!==1||!idok(id))continue;
  const values=pair(a[0][1],b[0][1]);if(!values||rates.has(id))throw Error('Ambiguous Workers AI row');
  rates.set(id,{source:'cloudflare',basis:'provider-verified',tiers:[values]});
 }if(rates.size<2||rates.size<candidateCount*.70)throw Error('Missing official Workers AI rows');return rates;
}
export function reference(cost){
 if(!record(cost)||!Object.hasOwn(cost,'input')||!Object.hasOwn(cost,'output'))return null;
 const base=pair(cost.input,cost.output);if(!base||base.input==='0'||base.output==='0')return null;
 const tiers=[base];
 if(cost.tiers!=null){
  if(!Array.isArray(cost.tiers)||cost.tiers.length>12)return null;
  const seen=new Set();for(const item of cost.tiers){
    if(item?.tier?.type!=='context'||!Number.isSafeInteger(item.tier.size)||item.tier.size<1||item.tier.size>100000000||seen.has(item.tier.size))return null;
    const values=pair(item.input,item.output);if(!values)return null;
    tiers.push({...values,contextBoundary:item.tier.size});seen.add(item.tier.size);
  }
 }else if(cost.context_over_200k)return null;
 return {source:'modelsdev',basis:'catalog-reference',tiers:[base,...tiers.slice(1).sort((a,b)=>a.contextBoundary-b.contextBoundary)]};
}
function matchesSecond(route,id,ref,lite){
 const rp=routes[route];if(!rp)return false;
 const k=(route==='openai'||route==='anthropic')?id:rp+'/'+id;
 const x=Object.hasOwn(lite,k)?lite[k]:null;if(!record(x)||x.litellm_provider!==rp||x.mode!=='chat')return false;
 if(ref.tiers[0].input!==decimal(x.input_cost_per_token,6)||ref.tiers[0].output!==decimal(x.output_cost_per_token,6))return false;
 const sec=Object.keys(x).filter(k=>/^input_cost_per_token_above_\d+k_tokens$/.test(k));if(sec.length!==ref.tiers.length-1)return false;
 return ref.tiers.slice(1).every(t=>{const suffix='_above_'+(t.contextBoundary/1000)+'k_tokens';return t.input===decimal(x['input_cost_per_token'+suffix],6)&&t.output===decimal(x['output_cost_per_token'+suffix],6);});
}
export function collect(docs,asOf=Date.now()){
 const inventory=JSON.parse(docs.modelsdev),lite=JSON.parse(docs.litellm),listed=new Map(),companies=new Map(),observed=new Map();
 if(!record(inventory)||Object.keys(inventory).length<2||Object.keys(inventory).length>1000||!record(lite)||Object.keys(lite).length<2||Object.keys(lite).length>100000)throw Error('Invalid catalog schema or size');
 function offer(route,id,name){const k=key(route,id);if(!listed.has(k))listed.set(k,{route,id,name:okay(name,180)?name:id});return k;}
 for(const [route,v] of Object.entries(inventory)){
  if(!record(v)||v.id!==route||!idok(route)||!record(v.models))continue;
  companies.set(route,okay(v.name,100)?v.name:route);
  for(const [id,m] of Object.entries(v.models)){
   if(!idok(id)||!record(m)||id!==m.id||!kindOK(m.type)||m.status==='deprecated'||!mod(m.modalities,'input')||!mod(m.modalities,'output'))continue;
   const k=offer(route,id,m.name);const service=routes[route]||(route==='perplexity'?'perplexity':null),lk=service?((route==='openai'||route==='anthropic')?id:service+'/'+id):null;
   const lm=lk&&Object.hasOwn(lite,lk)&&lite[lk]?.mode==='chat'&&lite[lk]?.litellm_provider===service?lite[lk]:null;const cond=condition(route,id,lm,asOf);if(cond)listed.get(k).pricingCondition=cond;if(idok(m.canonical_model_id))listed.get(k).canonicalModel=m.canonical_model_id;
   // A token catalog is not evidence of the effective fee on a subscription, regional or unqualified dynamic route.
   if(!ratedRoutes.has(route)||route==='deepseek'||id.endsWith(':free')||id.endsWith(':batch')||id.includes(':nitro')||id.startsWith('~')||routingEvidence(route,id))continue;
   const q=reference(m.cost);if(!q)continue;
   if(matchesSecond(route,id,q,lite))q.basis='catalog-match';
   listed.get(k).reference=q;
  }
 }
 // Individually checked editorial identity: absent from both licensed inventories. No proprietary API scraping.
 // After the manual evidence expires, do not suggest a fixed price or assert an active route.
 const standalone='typesafe/jev-router',extra=condition('openrouter',standalone,null,asOf);if(companies.has('openrouter')&&extra){const k=offer('openrouter',standalone,'TypeSafe Jev Router');listed.get(k).pricingCondition=extra;}
 for(const [id,v] of officialCF(docs.cloudflare)){
  const k=offer('cloudflare-workers-ai',id,id);observed.set(k,v);delete listed.get(k).reference;
 }companies.set('cloudflare-workers-ai','Cloudflare Workers AI');return {listed,companies,observed};
}
export function snapshot(data,pre,at){
 if(!Number.isFinite(Date.parse(at))||pre&&pre.schema!==1)throw Error('Invalid snapshot state');
 const time=Date.parse(at);if(pre&&time<Date.parse(pre.checkedAt))throw Error('Clock moved backwards');
 const {listed,companies,observed}=data; if(pre&&listed.size<pre.coverage*.8)throw Error('Possible truncated catalog');
 if(pre&&observed.size<Object.keys(pre.accepted).length*.75)throw Error('Possible partial upstream response');
 const accepted=Object.create(null),pending=Object.create(null),changes=[],prev=pre?.accepted||{},oldPending=pre?.pending||{},dormant=Object.assign(Object.create(null),pre?.dormant||{});
 // Remember only the non-public last accepted observation. A missing source row is not zero,
 // not a removal event, not a new listing, and does not extend a pending confirmation streak.
 for(const [k,q] of Object.entries(prev))if(!observed.has(k))dormant[k]=q;
 if(Object.keys(dormant).length>25000)throw Error('Historical source coverage needs a reviewed archive, not automatic deletion.');
 const offers=[...listed.entries()].sort(([ka],[kb])=>comp(ka,kb)).map(([k,item])=>{
   const row={...item,key:offerKey(item.route,item.id),channel:directLabs.has(item.route)?'lab-direct':brokers.has(item.route)?'intermediary':'unspecified'}; const v=observed.get(k);if(!v){if(dormant[k])delete row.reference;return row;}
   const old=prev[k]||dormant[k];delete dormant[k];if(!old||digest(old)===digest(v)){row.quote=v;accepted[k]=v;delete row.reference;return row;}
   const fingerprint=digest(v); const prior=oldPending[k];
   const age=prior?.hash===fingerprint?time-Date.parse(prior.first):0;const large=['input','output'].some(f=>{const next=Number(v.tiers[0][f]),before=Number(old.tiers[0][f]);return before===0?next!==0:next<before/4||next>before*4;});
   if(!large&&age>=6*3600e3&&age<=7*DAY){
    const event={route:row.route,id:row.id,at,previous:old,next:v};changes.push({...event,eventId:digest(event)});accepted[k]=v;row.quote=v;
   }else{pending[k]=prior?.hash===fingerprint&&age<=7*DAY?prior:{hash:fingerprint,first:at};accepted[k]=old;row.pending=true;}
   delete row.reference;return row;
 });
 const selected=new Set(['openai:gpt-6.3-astra','anthropic:claude-opus-5-6','google:gemini-4-carbon','xai:grok-4.7','cloudflare-workers-ai:@cf/openai/gpt-oss-120b','openrouter:openai/gpt-6.3-astra']);const offerOrder=(r)=>selected.has(r.route+':'+r.id)&&(r.quote||r.reference)?0:r.quote?1:r.reference?.basis==='catalog-match'?2:r.reference?3:4;
 offers.sort((a,b)=>offerOrder(a)-offerOrder(b)||comp(a.route,b.route)||comp(a.id,b.id));
 const events=[...changes.reverse(),...(pre?.events||[])].slice(0,250);const sourceInfo=Object.fromEntries(Object.entries(SOURCES).map(([id,url])=>[id,{url,at,license:LICENSES[id],kind:id==='cloudflare'?'provider':'community'}]));
 const startupbot=support();const routeNames=Object.fromEntries([...companies].filter(([r])=>offers.some(o=>o.route===r)).sort(([a],[b])=>comp(a,b)));for(const [k,v] of Object.entries(startupbot.items))routeNames[k]=v.label;
 const desktopCoverage=Object.fromEntries([...(startupbot.desktopSelector?.rows||[]),...(startupbot.desktopSelector?.optionalRoutes||[])].map(r=>{const found=offers.filter(x=>x.route===r.route);return [r.route,{offers:found.length,official:found.filter(x=>x.quote).length,reference:found.filter(x=>x.reference).length,unpriced:found.filter(x=>!x.quote&&!x.reference).length}]}));
 const meta={desktopCoverage,schema:'startupbot.token-prices/v1',endpointTemplates:{offer:'/api/v1/token-prices/{key}.json',changes:'/api/v1/token-prices/{key}.rss',web:'/{locale}/token-prices/#{key}',key:'base64url-utf8(route) + dot + base64url-utf8(exact-model-id)'},checkedAt:at,freshUntil:new Date(freshCutoff(at)).toISOString(),validUntil:new Date(time+retentionMs).toISOString(),terms,sources:sourceInfo,providers:routeNames,startupbot,primaryLinks,coverage:{offers:offers.length,canonicalModels:Object.keys(Object.fromEntries(offers.filter(x=>x.canonicalModel).map(x=>[x.canonicalModel,1]))).length,priced:offers.filter(x=>x.quote).length,reference:offers.filter(x=>x.reference).length,matched:offers.filter(x=>x.reference?.basis==='catalog-match').length,underReview:offers.filter(x=>x.pending).length},offers};
 const history={...(pre?.history||{})};for(const e of changes){const k=key(e.route,e.id);history[k]=[e,...(history[k]||[])].slice(0,50);}
 const state={schema:1,checkedAt:at,coverage:listed.size,accepted,dormant,pending,events,history};return {meta,state,events};
}
