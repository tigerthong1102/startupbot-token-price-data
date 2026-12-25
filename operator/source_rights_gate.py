#!/usr/bin/env python3
"""Fail-closed source-specific read-only gate for three exact, reviewed numeric sources.
No signing keys, publication authority or automatic rights approval."""
import argparse, os, datetime as dt, hashlib, json, pathlib, re, ssl, sys, urllib.error, urllib.request, urllib.parse
HERE=pathlib.Path(__file__).resolve().parent
SOURCES={
 'modelsdev':{'repo':'anomalyco/models.dev','branch':'dev','spdx':'MIT','url':'https://models.dev/api.json?type=all','cap':28_000_000,'scope':'models/, providers/ and documented generated JSON API; numbers and identifiers only','pinned':['LICENSE','README.md','package.json','sst.config.ts','.github/workflows/deploy.yml','packages/core/src/generate.ts','packages/core/src/generate-v2.ts','packages/core/script/sync-models.ts']},
 'litellm':{'repo':'BerriAI/litellm','branch':'main','spdx':'NOASSERTION','url':'https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json','cap':16_000_000,'scope':'single root JSON; explicitly outside licensed enterprise subtree','path':'model_prices_and_context_window.json','pinned':['LICENSE','README.md','litellm/enterprise/LICENSE.md']},
 'cloudflare':{'repo':'cloudflare/cloudflare-docs','branch':'production','spdx':'CC-BY-4.0','url':'https://raw.githubusercontent.com/cloudflare/cloudflare-docs/production/src/content/docs/workers-ai/platform/pricing.mdx','cap':400_000,'scope':'single Workers AI pricing MDX; standard text input/output LLM price cells only','path':'src/content/docs/workers-ai/platform/pricing.mdx','pinned':['LICENSE','LICENSE-CODE','README.md']}
}
# Read first-party files at the exact tree-derived commit. No external URL arguments.
assert all(x['url'].startswith('https://') for x in SOURCES.values())
class Hold(Exception):pass
def need(value, message):
 if not value:raise Hold(message)
def read_bounded(path,cap):
 need(path.is_file() and not path.is_symlink(),'required local receipt/state is not a regular file')
 with path.open('rb') as f:body=f.read(cap+1)
 need(0<len(body)<=cap,'local receipt/state size limit exceeded')
 return body
def sha(data):return hashlib.sha256(data).hexdigest()
def blobsha(data):return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest() # Git object identity, not authorization.
def utc():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z')
def validsha(x):return isinstance(x,str) and re.fullmatch(r'[0-9a-f]{40}',x) is not None
def obj_pairs(rows):
 out={}
 for k,v in rows:
  need(k not in out,'duplicate JSON member')
  out[k]=v
 return out
def parse(body):
 try:return json.loads(body.decode('utf-8','strict'),object_pairs_hook=obj_pairs,parse_constant=lambda _:(_ for _ in ()).throw(Hold('invalid JSON number')))
 except (UnicodeError,ValueError,RecursionError):raise Hold('invalid UTF-8/JSON')
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self, req, fp, code, msg, headers, newurl):raise Hold('HTTP redirect not allowed')
def allowed_metadata(url):
 # An origin by itself is insufficient: exactly three repository identity operations per source.
 for d in SOURCES.values():
  base='https://api.github.com/repos/'+d['repo']
  if url in (base,base+'/commits/'+d['branch']):return True
  if re.fullmatch(re.escape(base)+r'/git/trees/[a-f0-9]{40}\?recursive=1',url):return True
 return False
def public_request(url,token=None):
 parsed=urllib.parse.urlsplit(url)
 need(parsed.scheme=='https' and parsed.hostname in {'api.github.com','raw.githubusercontent.com','models.dev'} and not parsed.username and not parsed.password and parsed.port is None and not parsed.fragment,'unexpected origin')
 github=parsed.hostname=='api.github.com'
 if github:need(allowed_metadata(url),'unapproved GitHub metadata path')
 h={'User-Agent':'StartupBot public-data source-scope-review/1.0','Accept-Encoding':'identity','Accept':'application/vnd.github+json' if github else 'application/json, text/plain;q=0.9'}
 if github:h['X-GitHub-Api-Version']='2022-11-28'
 request=urllib.request.Request(url,headers=h,method='GET')
 if github and token is not None:request.add_unredirected_header('Authorization','Bearer '+token)
 return request
def source_fetcher(env):
 # Credentials come solely from a step-local, short-lived GitHub Actions read token. No CLI, PAT or retries/fallback.
 token=env.pop('STARTUPBOT_CI_METADATA_TOKEN','')
 if not token:return http_fetch
 need(env.get('GITHUB_ACTIONS')=='true' and env.get('GITHUB_REPOSITORY')=='tigerthong1102/startupbot-token-price-data' and env.get('GITHUB_EVENT_NAME')in ('pull_request','workflow_dispatch','schedule')and env.get('GITHUB_JOB')in ('verify-source','prices')and re.fullmatch(r'[A-Za-z0-9_.~-]{16,4096}',token),'invalid CI metadata origin')
 return lambda url,cap,types:http_fetch(url,cap,types,metadata_token=token)
def http_fetch(url,cap,types,*,metadata_token=None):
 request=public_request(url,metadata_token)
 github=request.host=='api.github.com'
 opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
 try:
  with opener.open(request,timeout=15) as r:return checked_response(r,url,cap,types)
 except (urllib.error.URLError,TimeoutError,OSError) as e:
  code=getattr(e,'code',None)
  if github and code in (403,429) and getattr(e,'headers',None) is not None and e.headers.get('X-RateLimit-Remaining')=='0':raise Hold(f'public GitHub REST quota exhausted (HTTP {code}); wait for reset')
  origin='GitHub repository metadata' if github else 'licensed public input'
  raise Hold('upstream '+origin+' unavailable'+(f' (HTTP {code})' if type(code) is int and 400<=code<=599 else ''))
def checked_response(r,url,cap,types):
 need(r.status==200 and r.geturl()==url,'unexpected response/redirect')
 need(r.headers.get_content_type() in types,'unexpected media type')
 need(r.headers.get('Content-Encoding','identity').lower()=='identity','non-identity content encoding')
 for name in ('X-License','X-Data-License','X-Copyright','Terms-Of-Service','License','Content-Rights','X-Usage-Restrictions'):
  need(r.headers.get(name) is None,'new source rights header requires review')
 need(not re.search(r'(?i)rel\s*=\s*["\']?(?:license|terms-of-service|copyright)\b',r.headers.get('Link','')),'new source rights link requires review')
 sz=r.headers.get('Content-Length')
 need(sz is None or sz.isascii() and sz.isdigit() and 0<int(sz)<=cap,'invalid/oversize content length')
 data=bytearray();start=__import__('time').monotonic()
 while True:
  need(__import__('time').monotonic()-start<=45,'response duration exceeded')
  b=r.read(min(131072,cap-len(data)+1))
  if not b:break
  data.extend(b);need(len(data)<=cap,'oversize response')
 need(data and (sz is None or len(data)==int(sz)),'empty/incomplete response')
 return bytes(data)
JSON_TYPES={'application/json','application/vnd.github+json'}
TEXT_TYPES={'text/plain','text/markdown','application/json'}
# New legal/metadata files in an applicable path trigger review regardless of their content.
LEGAL_RE=re.compile(r'(?i)(?:^|[._-])(?:licen[cs]e?s?|copyright|copying|notices?|terms|conditions|disclaimers?|reuse|spdx|legal|attributions?|permissions?)(?:$|[._-])')
LEGAL_KEYS=re.compile(r'(?i)^(?:(?:data|dataset|source|catalog|api)[_-]?)?(?:licen[cs]e(?:[_-](?:id|url|text|terms))?|copyright|legal(?:[_-](?:notice|terms))?|disclaimer(?:s)?|terms(?:[_-]of[_-](?:use|service))?|usage[_-]restrictions?|redistribution(?:[_-]policy)?|attribution[_-]required|commercial[_-]use|noncommercial|non[_-]commercial|rights(?:[_-]holder)?)$')
def scoped(p,id):
 if '/' not in p:return True
 if id=='modelsdev':return p.startswith(('models/','providers/','packages/','.reuse/','LICENSES/','.github/')) or '/' in p and p.split('/')[0].lower() in ('legal','licenses','rights','terms')
 if id=='litellm':return p.startswith(('litellm/enterprise/','.reuse/','LICENSES/','legal/','licenses/','terms/','rights/'))
 return p.startswith(('src/content/docs/workers-ai/','.reuse/','LICENSES/','legal/','licenses/','terms/','rights/')) or p.rsplit('/',1)[0] in ('src','src/content','src/content/docs')
def legal_files(tree,id):
 out={}
 for p,x in tree.items():
  name=p.rsplit('/',1)[-1]
  if not scoped(p,id):continue
  # Known unrelated implementation file under an expressly excluded enterprise subtree.
  if id=='litellm' and p=='litellm/enterprise/litellm_enterprise/proxy/common_utils/managed_object_attribution.py':continue
  if LEGAL_RE.search(name) or name in ('.gitattributes','REUSE.toml','.reuse','dep5','LICENSES','LICENSE-CODE','.gitmodules','CITATION.cff','.license') or '/.reuse/' in p or '/LICENSES/' in p or p.startswith(('.reuse/','LICENSES/')):
   # Do not confuse data Model IDs such as glm-5.3-flashx-legal.toml with licensing files.
   if id=='modelsdev' and (p.startswith('models/') or p.startswith('providers/')) and name.endswith('.toml') and not re.search(r'(?i)^(?:license|notice|copyright|copying|terms|legal|reuse|spdx|disclaimer)[._-]',name):continue
   # Directories are identified by presence, not aggregate tree hash (private terms path changes are checked as file entries).
   out[p]=[x['type'],x['mode'],x['sha'] if x['type']!='tree' else 'directory']
 return out
def tree_index(raw):
 x=parse(raw);need(isinstance(x,dict) and x.get('truncated') is False and isinstance(x.get('tree'),list) and 1<=len(x['tree'])<=100000,'complete Git tree unavailable')
 out={}
 for i in x['tree']:
  need(isinstance(i,dict),'bad tree entry')
  p=i.get('path')
  need(isinstance(p,str) and len(p)<=4096 and not p.startswith('/') and '..' not in p.split('/') and p not in out and validsha(i.get('sha')) and i.get('type') in ('tree','blob','commit') and i.get('mode') in ('040000','100644','100755','120000','160000'),'invalid Git tree entry')
  out[p]=i
 return out
def regular(tree,p,cap,code=False):
 x=tree.get(p)
 need(x is not None and x['type']=='blob' and x['mode'] in (('100644','100755') if code else ('100644',)) and type(x.get('size')) is int and 0<x['size']<=cap,'missing or non-regular applicable file '+p)
 return x
def scope_modes(tree,id):
 # Refuse symlinks/submodules in source-relevant paths. Models/provider TOML data may evolve;
 # only the explicit document, legal policy and generator plumbing are frozen.
 links={}
 for p,x in tree.items():
  if id=='modelsdev' and (p.startswith(('models/','providers/')) or p in ('models','providers')):
   if x['mode']=='120000':
    m=re.fullmatch(r'providers/xiaomi-token-plan-(ams|sgp)/models/(mimo-v2\.5-(?:asr|tts(?:-voiceclone|-voicedesign)?)\.toml)',p)
    need(m is not None and blobsha(('../../xiaomi-token-plan-cn/models/'+m[2]).encode())==x['sha'],'new or changed catalog link')
    target='providers/xiaomi-token-plan-cn/models/'+m[2]
    need(tree.get(target,{}).get('mode')=='100644','catalog link target changed scope/type')
    links[p]=[x['sha'],target]
   else:need(x['mode'] in ('040000','100644') or x['mode']=='100755' and p.endswith('.svg'),'non-regular catalog subtree member')
  if id=='cloudflare' and (p in ('src','src/content','src/content/docs','src/content/docs/workers-ai','src/content/docs/workers-ai/platform')):
   need(x['mode']=='040000','pricing path changed type')
 return links
def rawurl(d,commit,p):
 need(validsha(commit) and all(re.fullmatch(r'[A-Za-z0-9._-]+',v) and v!='..' for v in p.split('/')),'invalid commit path')
 return 'https://raw.githubusercontent.com/'+d['repo']+'/'+commit+'/'+p
def getraw(fetch,d,commit,tree,p,cap):
 r=regular(tree,p,cap);body=fetch(rawurl(d,commit,p),cap,TEXT_TYPES)
 need(len(body)==r['size'] and blobsha(body)==r['sha'],'commit/blob mismatch '+p)
 return body
def json_legal_check(body,id):
 a=parse(body);need(isinstance(a,dict) and 2<=len(a)<=(1000 if id=='modelsdev' else 100000),'unexpected catalog root')
 def inspect(x,depth=0):
  need(depth<=25,'excessive metadata nesting')
  if isinstance(x,dict):
   for k,v in x.items():
    need(not LEGAL_KEYS.fullmatch(k),'new legal/rights metadata in catalog')
    inspect(v,depth+1)
  elif isinstance(x,list):
   for v in x:inspect(v,depth+1)
 for k,v in a.items():
  need(not LEGAL_KEYS.fullmatch(k) and isinstance(v,dict),'unexpected catalog metadata/terms')
  if id=='modelsdev':
   need(v.get('id')==k and isinstance(v.get('models'),dict),'provider structure drift')
   inspect({n:m for n,m in v.items() if n!='models'})
   for model,m in v['models'].items():
    need(not LEGAL_KEYS.fullmatch(model) and isinstance(m,dict),'unexpected model row structure/terms')
    inspect(m)
  else:inspect(v)
 return len(a)
# A Cloudflare row with new wording, a disclaimer, another rate unit, conditions or
# extra columns is not silently normalized. Only numeric table row content may change.
CF_HEAD='## LLM model pricing'
CF_ROW=re.compile(r'^\|\s*@cf/[A-Za-z0-9._/-]+\s*\|\s*\$[0-9]+(?:\.[0-9]+)? per M input tokens(?: <br/> \$[0-9]+(?:\.[0-9]+)? per M cached input tokens)? <br/> \$[0-9]+(?:\.[0-9]+)? per M output tokens\s*\|\s*[0-9,.]+ neurons per M input tokens(?: <br/> [0-9,.]+ neurons per M cached input tokens)? <br/> [0-9,.]+ neurons per M output tokens\s*\|\s*$')
def cloud_context(body):
 try:txt=body.decode('utf-8','strict')
 except UnicodeError:raise Hold('Cloudflare pricing documentation encoding drift')
 lines=txt.splitlines(keepends=True);need(sum(l.rstrip('\r\n')==CF_HEAD for l in lines)==1,'LLM table section moved')
 in_table=False;rows=0;context=[]
 for l in lines:
  if l.rstrip('\r\n')==CF_HEAD:in_table=True
  elif l.startswith('## '):in_table=False
  if in_table and l.lstrip().startswith('| @cf/'):
   need(CF_ROW.fullmatch(l.rstrip('\r\n')) is not None,'non-reviewed conditions in Cloudflare table row')
   rows+=1;continue
  context.append(l)
 need(2<=rows<=5000,'LLM numeric table coverage missing')
 return sha(''.join(context).encode()),rows
def classify_license(id,content):
 if id=='modelsdev':
  need(content['LICENSE'].startswith(b'MIT License') and b'Permission is hereby granted' in content['LICENSE'],'models.dev MIT grant missing')
  need(b'https://models.dev/api.json?type=all' in content['README.md'] and b'generated `api.json`' in content['README.md'],'public API/repository relationship not documented')
 if id=='litellm':
  l=content['LICENSE']
  need(b'"litellm/enterprise/" directory' in l and b'Content outside of the above mentioned directories or restrictions above is available under the MIT license' in l and b'MIT License' in l,'LiteLLM root/exclusion grant missing')
 if id=='cloudflare':
  need(b'Attribution 4.0 International' in content['LICENSE'] and b'MIT License' in content['LICENSE-CODE'] and b'Except as otherwise noted' in content['README.md'] and b'Creative Commons Attribution 4.0 International' in content['README.md'] and b'LICENSE-CODE' in content['README.md'],'Cloudflare documentation/code grant split missing')
def read_source(fetch,id,lock,bootstrap=False):
 d=SOURCES[id];base='https://api.github.com/repos/'+d['repo'];meta=parse(fetch(base,250_000,JSON_TYPES))
 need(meta.get('full_name')==d['repo'] and meta.get('default_branch')==d['branch'] and meta.get('private') is False and meta.get('fork') is False and meta.get('archived') is False and meta.get('disabled') is False and meta.get('license',{}).get('spdx_id')==d['spdx'],'owner/repository/branch/license metadata changed')
 ref=parse(fetch(base+'/commits/'+d['branch'],1_000_000,JSON_TYPES));commit=ref.get('sha');treehash=ref.get('commit',{}).get('tree',{}).get('sha');need(validsha(commit) and validsha(treehash),'unrecognized Git source head')
 treebody=fetch(base+'/git/trees/'+treehash+'?recursive=1',18_000_000,JSON_TYPES)
 need(parse(treebody).get('sha')==treehash,'tree root mismatch')
 tree=tree_index(treebody)
 if id=='modelsdev':need(all(tree.get(p,{}).get('mode')=='040000' for p in ('models','providers','packages/core/src','packages/core/script')),'documented source subtree missing')
 links=scope_modes(tree,id)
 if not bootstrap:need(links==lock['reviewedInternalLinks'],'reviewed internal catalog link set changed')
 legal=legal_files(tree,id)
 if not bootstrap:need(legal==lock['legalFiles'],'applicable legal/scope metadata tree changed')
 pinned={}
 for p in d['pinned']:
  x=regular(tree,p,512_000,code=p=='packages/core/src/generate.ts');pinned[p]=[x['sha'],x['mode']]
 if not bootstrap:need(pinned==lock['pinnedBlobs'],'reviewed licenses, notices, or source mapping changed')
 content={p:getraw(fetch,d,commit,tree,p,512_000) for p in d['pinned'] if p.endswith(('LICENSE','LICENSE-CODE','LICENSE.md','README.md'))}
 contenthash={p:sha(b) for p,b in content.items()}
 if not bootstrap:need(contenthash==lock['licenseAndNoticeSHA256'],'reviewed legal bytes differ')
 classify_license(id,content)
 # Read the exact public inputs used by sealed V6. A mutable GitHub branch response must
 # equal the reviewed live commit tree blob; no silent fallback to another branch/cache.
 actual=fetch(d['url'],d['cap'],JSON_TYPES|TEXT_TYPES);receipt={'id':id,'url':d['url'],'repo':d['repo'],'branch':d['branch'],'head':commit,'tree':treehash,'publiclyDeclaredScope':d['scope'],'repositorySpdxIndicator':d['spdx'],'bodySHA256':sha(actual),'bodyBytes':len(actual),'checkedAt':utc(),'licenseAndNoticeSHA256':contenthash,'pinnedBlobs':pinned,'legalFiles':legal,'reviewedInternalLinks':links}
 if 'path' in d:
  r=regular(tree,d['path'],d['cap']);need(len(actual)==r['size'] and blobsha(actual)==r['sha'],'collector mutable URL differs from reviewed Git commit blob')
  receipt.update({'sourcePath':d['path'],'sourceGitBlob':r['sha']})
 else:
  receipt['originRelationship']='Publisher README documents this exact HTTPS generated API and repository data; no byte-for-byte deployed build attestation or vendor-specific reuse rights implied.'
 if id=='cloudflare':
  context,count=cloud_context(actual);receipt.update({'nonNumericContextSHA256':context,'reviewedTextTableRows':count})
  if not bootstrap:need(context==lock['nonNumericContextSHA256'],'Cloudflare nonnumeric context/disclaimer changed')
 else:receipt['catalogRootEntries']=json_legal_check(actual,id)
 return receipt
def evaluate(policy,fetch=http_fetch):
 need(policy.get('schema')==1 and set(policy.get('sources',{}))==set(SOURCES),'invalid reviewed policy')
 result={}
 for id,d in SOURCES.items():
  lock=policy['sources'][id];need(lock.get('repo')==d['repo'] and lock.get('branch')==d['branch'] and lock.get('url')==d['url'],'reviewed source identity changed')
  try:result[id]=read_source(fetch,id,lock)
  except Hold as e:raise Hold(id+': '+str(e))
 return result
def verify_collector(state,receipt,manifest,statehash,policyhash,policy=None):
 need(isinstance(state,dict) and isinstance(state.get('receipts'),dict) and set(state['receipts'])==set(SOURCES),'unexpected collector source set')
 need(receipt.get('decision')=='PASS' and receipt.get('policySHA256')==policyhash and set(receipt.get('sources',{}))==set(SOURCES),'rights receipt not current/complete')
 need(isinstance(manifest,dict) and manifest.get('stateHash')==statehash and manifest.get('checkedAt')==state.get('checkedAt') and set(manifest.get('sourceMeta',{}))==set(SOURCES),'collector manifest/state binding missing or changed')
 try:
  stamp=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
  now=dt.datetime.now(dt.timezone.utc);checked=stamp(receipt['checkedAt']);collected=stamp(state['checkedAt'])
 except (KeyError,TypeError,ValueError,AttributeError):raise Hold('invalid collector/rights timestamps')
 need(dt.timedelta(0)<=now-checked<=dt.timedelta(minutes=15) and abs(checked-collected)<=dt.timedelta(minutes=15),'collector and live rights observations not contemporaneous')
 for id in SOURCES:
  src=receipt['sources'][id];meta=manifest['sourceMeta'][id]
  need(src['url']==SOURCES[id]['url'] and src['repo']==SOURCES[id]['repo'] and src['branch']==SOURCES[id]['branch'],'receipt source identity drift: '+id)
  need(dt.timedelta(0)<=now-stamp(src['checkedAt'])<=dt.timedelta(minutes=15) and abs(stamp(src['checkedAt'])-collected)<=dt.timedelta(minutes=15),'individual source observation is not contemporaneous: '+id)
  if policy is not None:
   lock=policy['sources'][id]
   keys=['licenseAndNoticeSHA256','pinnedBlobs','legalFiles','reviewedInternalLinks']+(['nonNumericContextSHA256'] if id=='cloudflare' else [])
   need(all(src.get(k)==lock.get(k) for k in keys),'rights receipt differs from reviewed pins: '+id)
  need(meta.get('url')==SOURCES[id]['url'] and meta.get('at')==state['checkedAt'] and meta.get('license')==('CC-BY-4.0' if id=='cloudflare' else 'MIT'),'manifest source scope/attribution drift: '+id)
  need(state['receipts'][id].get('sha')==src['bodySHA256']==meta.get('sha256'),'collector source bytes differ: '+id)
  need(re.fullmatch('[0-9a-f]{64}',src['bodySHA256']) is not None,'invalid body fingerprint')

def public_hold(reason):
 # Only fixed categories, known source IDs and HTTP status are safe for public CI output.
 # Never surface an upstream string, diagnostic URL, file path, token or response body.
 text=str(reason);src='unspecified'
 for id in SOURCES:
  if text.startswith(id+': '):src=id;text=text[len(id)+2:];break
 m=re.fullmatch(r'public GitHub REST quota exhausted \(HTTP (403|429)\); wait for reset',text)
 if m:kind='GitHub metadata quota exhausted; wait for reset (HTTP '+m[1]+')'
 else:
  m=re.fullmatch(r'(?:anonymous|upstream) (GitHub repository metadata|licensed public input) unavailable(?: \(HTTP ([45][0-9]{2})\))?',text)
  if m:kind=m[1]+' unavailable'+(' (HTTP '+m[2]+')' if m[2] else '')
  elif text in {'new source rights header requires review','new source rights link requires review','new legal/rights metadata in catalog','Cloudflare nonnumeric context/disclaimer changed','non-reviewed conditions in Cloudflare table','reviewed legal bytes differ','reviewed legal inventory changed','reviewed source identity changed','applicable legal/policy files changed','pinned licensing or generator plumbing changed'}:kind='licensing, source scope or published terms need review'
  elif text in {'HTTP redirect not allowed','unexpected media type','non-identity content encoding','unexpected response/redirect','invalid/oversize content length','oversize response','empty/incomplete response'}:kind='source HTTP response failed a validation rule'
  elif text in {'complete Git tree unavailable','invalid Git tree entry','unexpected catalog root','provider structure drift','collector mutable URL differs from reviewed Git commit blob'}:kind='source identity, schema or exact Git content did not match'
  else:kind='source receipt or reviewed policy did not validate'
 return 'SOURCE RIGHTS HOLD ['+src+']: '+kind+'; no prices published.'
def run():
 p=argparse.ArgumentParser(description=__doc__)
 cmd=p.add_subparsers(dest='command',required=True);cap=cmd.add_parser('capture');cap.add_argument('--output',default='-')
 check=cmd.add_parser('check');check.add_argument('--receipt',type=pathlib.Path,required=True);check.add_argument('--collector-state',type=pathlib.Path,required=True);check.add_argument('--manifest',type=pathlib.Path,required=True);check.add_argument('--output',default='-')
 a=p.parse_args()
 result={'checkedAt':utc(),'decision':'HOLD','mode':'three source read-only legal-drift and provenance guard; not legal opinion'}
 try:
  policyraw=read_bounded(HERE/'policy.lock.json',512_000);policy=parse(policyraw);result['policySHA256']=sha(policyraw)
  if a.command=='capture':
   result['sources']=evaluate(policy,fetch=source_fetcher(os.environ));result['checkedAt']=utc();result['decision']='PASS';result['boundToCollector']=False
  else:
   receiptbytes=read_bounded(a.receipt,512_000);receipt=parse(receiptbytes);statebytes=read_bounded(a.collector_state,20_000_000);manifestbytes=read_bounded(a.manifest,350_000)
   verify_collector(parse(statebytes),receipt,parse(manifestbytes),sha(statebytes),result['policySHA256'],policy)
   result['decision']='PASS';result['boundToCollector']=True;result['capturedAt']=receipt['checkedAt'];result['manifestSHA256']=sha(manifestbytes);result['collectorStateSHA256']=sha(statebytes);result['captureSHA256']=sha(receiptbytes)
 except (Hold,OSError,KeyError,TypeError,AttributeError,OverflowError,RecursionError) as e:result['decision']='HOLD';result['reason']=str(e)[:350]
 encoded=json.dumps(result,indent=2,sort_keys=True,ensure_ascii=False)+'\n'
 if a.output=='-':print(encoded,end='')
 else:
  dst=pathlib.Path(a.output);need(dst.resolve()!=HERE/'policy.lock.json','cannot overwrite reviewed source policy')
  need(not dst.is_symlink(),'refuse symlink output');tmp=dst.with_name(dst.name+'.writing');need(not tmp.exists(),'stale receipt write lock')
  with tmp.open('x',encoding='utf-8') as f:f.write(encoded)
  tmp.replace(dst)
 if result['decision']!='PASS':print(public_hold(result.get('reason','')),file=sys.stderr)
 sys.exit(0 if result['decision']=='PASS' else 3)
if __name__=='__main__':run()
