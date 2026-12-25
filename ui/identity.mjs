function code(s){const bytes=new TextEncoder().encode(s);let tmp='';for(const b of bytes)tmp+=String.fromCharCode(b);return btoa(tmp).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');}
export const offerKey=(route,id)=>code(route)+'.'+code(id);
export const endpoints=(route,id)=>{const base='/api/v1/token-prices/'+offerKey(route,id);return {json:base+'.json',rss:base+'.rss'};};
export function shardOf(k){let n=2166136261;for(let i=0;i<k.length;i++)n=Math.imul(n^k.charCodeAt(i),16777619);return (n>>>0)%128;}

// Keep the accepted token count integral, finite and small, regardless of keyboard script.
// The block starts are Unicode Nd; unlisted code points, separators, negatives and fractions fail closed.
const digitsAt=[0x30,0x660,0x6f0,0x7c0,0x966,0x9e6,0xa66,0xae6,0xb66,0xbe6,0xc66,0xce6,0xd66,0xde6,0xe50,0xed0,0xf20,0x1040,0x1090,0x17e0,0x1810,0xff10];
export function tokenCount(value){if(typeof value!=='string'||!value.length||value.length>10)return null;let out=0;for(const c of value){const u=c.codePointAt(0),z=digitsAt.find(n=>u>=n&&u<n+10);if(z===undefined)return null;out=out*10+(u-z);}return Number.isSafeInteger(out)?out:null;}
