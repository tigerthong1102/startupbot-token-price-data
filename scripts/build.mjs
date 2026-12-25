import {offerKey,shardOf} from '../ui/identity.mjs';
import fs from 'node:fs/promises';import path from 'node:path';import {fileURLToPath} from 'node:url';
import {SOURCES,digest,collect,snapshot,DAY} from './catalog.mjs';import {rss} from './feed.mjs';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..'),stateDir=path.join(root,'private'),output=path.join(root,'out'),stateFile=path.join(stateDir,'state.json'),metaFile=path.join(root,'site-manifest.json');
const args=process.argv.slice(2);if(args.length!==1||!['--bootstrap','--refresh','--render','--dry-run'].includes(args[0]))throw Error('Specify --bootstrap for first verified snapshot or --refresh for a scheduled run.');
await fs.mkdir(stateDir,{recursive:true,mode:0o700});await fs.mkdir(output,{recursive:true,mode:0o755});let lease;try{lease=await fs.open(path.join(stateDir,'build.lock'),'wx',0o600);}catch{throw Error('Concurrent build or unverified stale lock; stop to avoid a double update.');}
const read=async p=>{try{return await fs.readFile(p,'utf8')}catch(e){if(e.code==='ENOENT')return null;throw e;}};
const atomic=async(p,b)=>{await fs.mkdir(path.dirname(p),{recursive:true});const tmp=p+'.tmp-'+process.pid;await fs.writeFile(tmp,b,{flag:'wx'});await fs.rename(tmp,p)};
async function resource(k,previous){const url=SOURCES[k],max={modelsdev:28e6,litellm:16e6,cloudflare:400000}[k];let cache=null;
 if(previous){cache=await read(path.join(stateDir,k+'.body'));if(!cache||digest(cache)!==previous.sha){cache=null;previous=null;}}
 const headers={accept:k==='cloudflare'?'text/plain':'application/json, text/plain;q=0.8','user-agent':'StartupBot/1.0 licensed catalog refresh (+https://startupbot.ai/)'};
 if(cache&&previous?.etag&&/^(?:W\/)?"[\x21\x23-\x7e]{0,180}"$/.test(previous.etag))headers['if-none-match']=previous.etag;
 const res=await fetch(url,{headers,redirect:'error',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(25000)});
 if(res.url!==url)throw Error(k+' source origin changed');if(res.status===304&&cache&&headers['if-none-match'])return {value:cache,receipt:previous,http:304};
 const mime=res.headers.get('content-type')||'';if(res.status!==200||!/^(?:application\/json|text\/(?:plain|markdown))(?:;|$)/i.test(mime)||!res.body||Number(res.headers.get('content-length'))>max){await res.body?.cancel();throw Error(k+' unexpected response');}
 const reader=res.body.getReader(),parts=[];let n=0;try{for(;;){const {value,done}=await reader.read();if(done)break;if((n+=value.length)>max)throw Error(k+' exceeds the safe cap');parts.push(value);}}finally{await reader.cancel().catch(()=>{});}
 const value=new TextDecoder('utf-8',{fatal:true}).decode(Buffer.concat(parts));if(!value.length)throw Error('Empty source');return {value,http:200,receipt:{sha:digest(value),etag:res.headers.get('etag')||null}};
}
try{const prior=await read(stateFile),pre=prior?JSON.parse(prior):null,render=args[0]==='--render',at=render?pre?.checkedAt:new Date().toISOString();
 if((args[0]==='--bootstrap')===Boolean(pre))throw Error('Bootstrap requires no prior state; regular refresh requires prior accepted state.');
 if(args[0]==='--dry-run'){const latest=Object.fromEntries(await Promise.all(Object.keys(SOURCES).map(async k=>[k,await resource(k,pre?.receipts?.[k])])));const result=snapshot(collect(Object.fromEntries(Object.entries(latest).map(([k,x])=>[k,x.value])),Date.parse(at)),pre,at);console.log(JSON.stringify({dryRun:true,sourceStatus:Object.fromEntries(Object.entries(latest).map(([k,x])=>[k,x.http])),coverage:result.meta.coverage,events:result.events.length,changedPublishedState:false}));}
 else if(!render&&pre&&Date.parse(at)-Date.parse(pre.checkedAt)<20*3600e3){await atomic(path.join(stateDir,'build-result.json'),JSON.stringify({candidate:false,reason:'within-interval'}));console.log('Already refreshed within 20 hours; no requests made.');}else{
 const data=Object.fromEntries(await Promise.all(Object.keys(SOURCES).map(async k=>{if(!render)return [k,await resource(k,pre?.receipts?.[k])];const body=await read(path.join(stateDir,k+'.body'));if(!body||digest(body)!==pre.receipts[k].sha)throw Error('Cannot render unverified source cache');return [k,{value:body,receipt:pre.receipts[k]}];})));
 const {meta,state,events}=snapshot(collect(Object.fromEntries(Object.entries(data).map(([k,v])=>[k,v.value])),Date.parse(at)),pre,at);
 if(meta.coverage.offers<50||meta.coverage.priced<10||meta.coverage.matched<10)throw Error('Coverage gate; no publication.');
 state.receipts=Object.fromEntries(Object.entries(data).map(([k,v])=>[k,v.receipt]));
 for(const [k,s] of Object.entries(meta.sources)){const rec=state.receipts[k];if(!/^[0-9a-f]{64}$/.test(rec.sha))throw Error('Missing source digest');s.sha256=rec.sha;s.httpETag=typeof rec.etag==='string'&&/^(?:W\/)?"[\x21\x23-\x7e]{0,180}"$/.test(rec.etag)?rec.etag:null;}
 meta.attribution='https://startupbot.ai/en/token-prices/assets/attribution.txt';
 const shards={};for(const offer of meta.offers){const k=offerKey(offer.route,offer.id),bucket=shardOf(k);(shards[bucket]||={})[k]={offer,events:state.history?.[offer.route+'\u001f'+offer.id]||[]};}
 const files={'/api/v1/token-prices.json':['json',JSON.stringify(meta)],'/api/v1/token-prices.rss':['rss',rss(events,meta)]};
 const manifest={version:1,stateHash:digest(state),checkedAt:at,freshUntil:meta.freshUntil,validUntil:meta.validUntil,routes:{},shards:{},preview:{coverage:meta.coverage,desktopCoverage:meta.desktopCoverage,providers:Object.fromEntries(meta.offers.slice(0,12).map(r=>[r.route,meta.providers[r.route]])),providerCount:Object.keys(meta.providers).length,offers:meta.offers.slice(0,12)},sourceMeta:meta.sources,primaryLinks:meta.primaryLinks,startupbot:meta.startupbot,events};
 for(const [number,rows] of Object.entries(shards)){const body=JSON.stringify(rows),hash=digest(body),file='b/'+hash+'.json';await atomic(path.join(output,file),body);manifest.shards[number]={file,hash};}for(const [url,[type,body]] of Object.entries(files)){
  const hash=digest(body),file='b/'+hash+'.'+type;await atomic(path.join(output,file),body);manifest.routes[url]={file,type,etag:'"'+hash+'"',size:Buffer.byteLength(body)};
 }
 const sha=digest(manifest);await atomic(metaFile,JSON.stringify(manifest));if(!render){for(const [key,v] of Object.entries(data))await atomic(path.join(stateDir,key+'.body'),v.value);await atomic(stateFile,JSON.stringify(state));}await atomic(path.join(stateDir,'build-result.json'),JSON.stringify({candidate:!render,at,revision:sha}));console.log(JSON.stringify({at,revision:sha,coverage:meta.coverage,routes:Object.keys(meta.providers).length,events:events.length,publicBytes:files['/api/v1/token-prices.json'][1].length}));
 }}finally{await lease.close();await fs.unlink(path.join(stateDir,'build.lock'));}
