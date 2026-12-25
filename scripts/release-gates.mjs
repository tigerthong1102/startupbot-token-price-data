import fs from 'node:fs';import {createHash} from 'node:crypto';import assert from 'node:assert/strict';
import {checkManifest,checkFull,checkShard} from '../snapshot-schema.mjs';
import {offerKey,shardOf} from '../ui/identity.mjs';import {support} from './support.mjs';
import {SOURCES,primaryLinks} from './catalog.mjs';
const book=JSON.parse(fs.readFileSync('site-manifest.json','utf8'));
const hash=b=>createHash('sha256').update(b).digest('hex');
assert.deepEqual(Object.keys(book.routes).sort(),['/api/v1/token-prices.json','/api/v1/token-prices.rss']);assert.equal(Object.keys(book.shards).length,128);
assert.deepEqual(book.startupbot,support());assert.deepEqual(book.primaryLinks,primaryLinks);for(const [id,url] of Object.entries(SOURCES))assert.equal(book.sourceMeta[id].url,url);
checkManifest(book,book,Math.max(Date.now(),Date.parse(book.checkedAt)));
const read=obj=>{assert.match(obj.file,/^b\/[0-9a-f]{64}\.(json|rss)$/);const p='out/'+obj.file;assert(fs.lstatSync(p).isFile());const b=fs.readFileSync(p);assert.equal(hash(b),obj.file.slice(2,66));return b;};
const catalog=JSON.parse(read(book.routes['/api/v1/token-prices.json']));checkFull(catalog,book);
const bins=new Map();for(const [key,s] of Object.entries(book.shards)){const bin=JSON.parse(read(s));checkShard(bin,key,book);bins.set(key,bin);}
assert.equal([...bins.values()].reduce((n,x)=>n+Object.keys(x).length,0),catalog.offers.length);
for(const x of catalog.offers){const k=offerKey(x.route,x.id);assert.deepEqual(bins.get(String(shardOf(k)))[k].offer,x);}
const rss=read(book.routes['/api/v1/token-prices.rss']).toString('utf8');assert(rss.startsWith('<?xml version="1.0" encoding="UTF-8"?>'));assert.equal((rss.match(/<item>/g)||[]).length,book.events.length);
assert(hash(fs.readFileSync('private/state.json'))===book.stateHash);
console.log(JSON.stringify({status:'PASS',offers:catalog.offers.length,publisherVerified:catalog.coverage.priced,licensedReference:catalog.coverage.reference,routeCount:Object.keys(catalog.providers).length,publicSourceDigests:3,shards:bins.size,releaseSchema:'data-only',priceChanges:book.events.length,manifest:hash(fs.readFileSync('site-manifest.json'))}));
