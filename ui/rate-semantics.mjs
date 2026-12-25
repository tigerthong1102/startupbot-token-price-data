// Conservative display semantics for public, licensed price facts. This is not billing code.
export const directBoundary=(r,id,n)=>r==='openai'&&id==='gpt-6.3-astra'&&n===272000?'above':'unverified';
const autoDoc='https://openrouter.ai/docs/guides/routing/routers/auto-router';
const routerFacts=new Map([['openrouter/auto',autoDoc],['openrouter/auto-beta',autoDoc],['openrouter/auto-code',autoDoc],['openrouter/fusion','https://openrouter.ai/openrouter/fusion'],['typesafe/jev-router','https://openrouter.ai/typesafe/jev-router']]);
export const routingEvidence=(route,id)=>route==='openrouter'?routerFacts.get(id):undefined;
export const routingReviewedAt='2026-12-25T08:34:00.000Z',routingReviewBy='2027-01-01T08:34:00.000Z';
export function condition(route,id,metadata,asOf=Date.now()){const url=routingEvidence(route,id);if(url&&asOf>=Date.parse(routingReviewedAt)&&asOf<Date.parse(routingReviewBy))return {type:'dynamic-route',source:url,reviewedAt:routingReviewedAt,reviewBy:routingReviewBy};
 if(!metadata||typeof metadata!=='object')return null;const v=metadata.input_cost_per_request;
 if(typeof v!=='number'||!Number.isFinite(v)||v<=0||v>1000000)return null;const raw=String(v);if(!/^(?:0|[1-9]\d{0,6})(?:\.\d{1,16})?$/.test(raw))return null;
 return {type:'per-request',usdPerRequest:raw,source:'litellm'};}
export function formatEstimate(n,locale){if(!Number.isFinite(n)||n<0)return null;if(n>0&&n<.01)return new Intl.NumberFormat(locale,{style:'currency',currency:'USD',minimumSignificantDigits:2,maximumSignificantDigits:4}).format(n);return new Intl.NumberFormat(locale,{style:'currency',currency:'USD',minimumFractionDigits:2,maximumFractionDigits:8}).format(n);}

// Only for an authorized, exact-route vendor response. Not used to fetch or redistribute any
// proprietary aggregate feed; a negative sentinel or a unit fee is not free token usage.
export function classifyAuthorizedUnit(p){if(!p||typeof p!=='object')return 'unknown';if(p.prompt==='-1'||p.completion==='-1')return 'dynamic-route';
 const v=[p.prompt,p.completion,p.request??'0'];if(!v.every(x=>typeof x==='string'&&/^(?:0|[1-9]\d{0,6})(?:\.\d{1,18})?$/.test(x)))return 'unknown';if(Number(v[2])>0)return Number(v[0])===0&&Number(v[1])===0?'per-request':'tokens-plus-request';return Number(v[0])>0||Number(v[1])>0?'tokens':'unknown';}

// Authority reads prove integrity only; they never renew source observations.
export const freshnessMs=48*3600000,retentionMs=7*86400000;
export function freshCutoff(checkedAt){const t=Date.parse(checkedAt);if(!Number.isFinite(t))return NaN;
 const reviewed=Date.parse(routingReviewedAt),policy=Date.parse(routingReviewBy);
 return Math.min(t+freshnessMs,t>=reviewed&&t<policy?policy:Infinity);}
export function ageReason(book,now){const price=Date.parse(book.freshUntil);if(!Number.isFinite(price))return 'unverified';
 if(now>=Date.parse(book.validUntil))return 'past-retention';if(now<price)return null;
 return price<Date.parse(book.checkedAt)+freshnessMs?'policy-review-due':'missed-refresh';}
