import unittest,json,email.message,io,copy,datetime as dt
import source_rights_gate as g
def J(x):return json.dumps(x).encode()
class Reply(io.BytesIO):
 def __init__(self,b,url='https://models.dev/api.json?type=all',status=200,**headers):
  super().__init__(b);self.status=status;self._url=url;self.headers=email.message.Message();self.headers['Content-Type']='application/json'
  for k,v in headers.items():self.headers[k.replace('_','-')]=v
 def geturl(self):return self._url
class Fixture:
 def __init__(self):
  self.data={}
  for id,d in g.SOURCES.items():
   root='https://api.github.com/repos/'+d['repo'];commit='a'*40;treehash='b'*40
   self.data[root]=J({'full_name':d['repo'],'default_branch':d['branch'],'private':False,'fork':False,'archived':False,'disabled':False,'license':{'spdx_id':d['spdx']}})
   self.data[root+'/commits/'+d['branch']]=J({'sha':commit,'commit':{'tree':{'sha':treehash}}})
   trees=[]
   def add(p,body,mode='100644',type='blob'):
    r={'path':p,'mode':mode,'type':type,'sha':g.blobsha(body),'size':len(body)};trees.append(r)
    self.data[g.rawurl(d,commit,p)]=body
   if id=='modelsdev':
    files={'LICENSE':b'MIT License\nPermission is hereby granted', 'README.md':b'curl https://models.dev/api.json?type=all\n generated `api.json` comes from v2 data.'}
    for p in ['models','providers','packages/core/src','packages/core/script']:add(p,b'tree','040000','tree')
    src=J({'one':{'id':'one','models':{'alpha':{'name':'Alpha','cost':{'input':1,'output':2}}}},'two':{'id':'two','models':{}}})
   elif id=='litellm':
    files={'LICENSE':b'Portions under the "litellm/enterprise/" directory excluded. Content outside of the above mentioned directories or restrictions above is available under the MIT license. MIT License','README.md':b'licensed root catalog','litellm/enterprise/LICENSE.md':b'excluded commercial enterprise terms'}
    src=J({'alpha':{'input_cost_per_token':1},'beta':{'output_cost_per_token':2}})
   else:
    files={'LICENSE':b'Attribution 4.0 International','LICENSE-CODE':b'MIT License','README.md':b'Except as otherwise noted, Creative Commons Attribution 4.0 International for docs. Code: LICENSE-CODE'}
    src=b'''---\ntitle: Pricing\n---\n## LLM model pricing\n| Model | Price in Tokens | Price in Neurons |\n| @cf/acme/one | $0.1 per M input tokens <br/> $0.2 per M output tokens | 1 neurons per M input tokens <br/> 2 neurons per M output tokens |\n| @cf/acme/two | $0.1 per M input tokens <br/> $0.2 per M output tokens | 1 neurons per M input tokens <br/> 2 neurons per M output tokens |\n## Other\nUnrelated context.\n'''
    for p in ['src','src/content','src/content/docs','src/content/docs/workers-ai','src/content/docs/workers-ai/platform']:add(p,b'tree','040000','tree')
   for p in d['pinned']:add(p,files.get(p,b'reviewed assembly metadata'))
   if 'path' in d:add(d['path'],src)
   self.data[d['url']]=src;self.data[root+'/git/trees/'+treehash+'?recursive=1']=J({'sha':treehash,'truncated':False,'tree':trees})
 def fetch(self,url,cap,types):
  b=self.data.get(url)
  if b is None:raise g.Hold('mock missing source')
  if isinstance(b,Exception):raise b
  assert len(b)<=cap,'fixture exceeded chosen cap'
  return b
 def tree(self,id):
  d=g.SOURCES[id];url='https://api.github.com/repos/'+d['repo']+'/git/trees/'+'b'*40+'?recursive=1';return url,json.loads(self.data[url])
 def replace_source(self,id,b):
  d=g.SOURCES[id];self.data[d['url']]=b
  if 'path' in d:
   u,t=self.tree(id)
   for row in t['tree']:
    if row['path']==d['path']:row['sha']=g.blobsha(b);row['size']=len(b)
   self.data[u]=J(t)
class TestGuard(unittest.TestCase):
 def setUp(self):
  self.f=Fixture();self.policy={'schema':1,'sources':{k:g.read_source(self.f.fetch,k,{},bootstrap=True) for k in g.SOURCES}}
 def check(self):return g.evaluate(self.policy,self.f.fetch)
 def test_allowlist_and_safe_numeric_updates(self):
  self.assertEqual(set(self.check()),set(g.SOURCES))
  for k in ['modelsdev','litellm','cloudflare']:
   d=g.SOURCES[k];a=self.f.data[d['url']];b=a.replace(b'1',b'3',1);self.f.replace_source(k,b)
  self.assertEqual(set(self.check()),set(g.SOURCES))
 def test_deleted_and_modified_license(self):
  for k in g.SOURCES:
   self.f=Fixture();u,t=self.f.tree(k);rows=t['tree'];row=next(x for x in rows if x['path']=='LICENSE');row['sha']='c'*40;self.f.data[u]=J(t)
   with self.assertRaisesRegex(g.Hold,'scope metadata tree changed'):self.check()
   self.f=Fixture();u,t=self.f.tree(k);t['tree']=[x for x in t['tree'] if x['path']!='LICENSE'];self.f.data[u]=J(t)
   with self.assertRaises(g.Hold):self.check()
 def test_added_scoped_legal_file(self):
  u,t=self.f.tree('modelsdev');t['tree'].append({'path':'providers/one/DATA-LICENSE.md','type':'blob','mode':'100644','sha':'f'*40,'size':200});self.f.data[u]=J(t)
  with self.assertRaises(g.Hold):self.check()
 def test_new_worker_price_context_license_file(self):
  u,t=self.f.tree('cloudflare');t['tree'].append({'path':'src/content/docs/workers-ai/NOTICE.md','type':'blob','mode':'100644','sha':'f'*40,'size':200});self.f.data[u]=J(t)
  with self.assertRaises(g.Hold):self.check()
 def test_truncated_tree(self):
  u,t=self.f.tree('modelsdev');t['truncated']=True;self.f.data[u]=J(t)
  with self.assertRaises(g.Hold):self.check()
 def test_changed_mapping(self):
  u,t=self.f.tree('modelsdev');next(x for x in t['tree'] if x['path'].endswith('generate-v2.ts'))['sha']='f'*40;self.f.data[u]=J(t)
  with self.assertRaisesRegex(g.Hold,'source mapping changed'):self.check()
 def test_changed_json_rights_disclaimer(self):
  for k in ['modelsdev','litellm']:
   self.f=Fixture();d=json.loads(self.f.data[g.SOURCES[k]['url']]);next(iter(d.values()))['source_license']='personal only';self.f.replace_source(k,J(d))
   with self.assertRaisesRegex(g.Hold,'rights metadata'):self.check()
 def test_changed_cloudflare_scope_and_inline_disclaimer(self):
  k='cloudflare';d=g.SOURCES[k];a=self.f.data[d['url']];self.f.replace_source(k,a.replace(b'Unrelated context.',b'New non-commercial use only condition.'))
  with self.assertRaisesRegex(g.Hold,'nonnumeric context'):self.check()
  self.f=Fixture();self.f.replace_source(k,a.replace(b'per M input tokens',b'per M input tokens (non-commercial use only)',1))
  with self.assertRaisesRegex(g.Hold,'non-reviewed conditions'):self.check()
 def test_branch_body_race(self):
  self.f.data[g.SOURCES['litellm']['url']]=J({'alpha':{},'new':{}})
  with self.assertRaisesRegex(g.Hold,'mutable URL differs'):self.check()
 def test_missing_origin(self):
  del self.f.data[g.SOURCES['modelsdev']['url']]
  with self.assertRaisesRegex(g.Hold,'missing source'):self.check()
 def test_http_status_redirect_limits_restrictive_headers(self):
  u=g.SOURCES['modelsdev']['url'];body=b'{}'
  for r,n in [(Reply(body,status=302),2),(Reply(body,url='https://different.invalid'),2),(Reply(body,status=404),2),(Reply(body,status=503),2),(Reply(body,Content_Length='99999999'),2),(Reply(body+b'x'),2),(Reply(body,Content_Length='1'),2),(Reply(body,X_Data_License='restricted'),2),(Reply(body,Link='<https://legal.invalid>; rel="license"'),2)]:
   with self.assertRaises(g.Hold):g.checked_response(r,u,n,g.JSON_TYPES)
  self.assertEqual(g.checked_response(Reply(body,Content_Length='2'),u,2,g.JSON_TYPES),body)
  with self.assertRaises(g.Hold):g.NoRedirect().redirect_request(None,None,302,'',{},'https://wrong.invalid')
 def test_binding_and_mismatch(self):
  policyhash='a'*64;now=g.utc();sources=self.check();r={'decision':'PASS','policySHA256':policyhash,'sources':sources,'checkedAt':now};s={'checkedAt':now,'receipts':{i:{'sha':x['bodySHA256']} for i,x in sources.items()}}
  statehash=g.sha(J(s));m={'checkedAt':now,'stateHash':statehash,'sourceMeta':{i:{'url':g.SOURCES[i]['url'],'at':now,'license':'CC-BY-4.0' if i=='cloudflare' else 'MIT','sha256':x['bodySHA256']} for i,x in sources.items()}}
  g.verify_collector(s,r,m,statehash,policyhash)
  bad=copy.deepcopy(m);bad['sourceMeta']['modelsdev']['sha256']='f'*64
  with self.assertRaises(g.Hold):g.verify_collector(s,r,bad,statehash,policyhash)
  stale=copy.deepcopy(r);stale['checkedAt']='2020-01-01T00:00:00Z'
  with self.assertRaises(g.Hold):g.verify_collector(s,stale,m,statehash,policyhash)
  with self.assertRaises(g.Hold):g.verify_collector(s,r,m,statehash,'e'*64)
if __name__=='__main__':unittest.main(verbosity=2)

class PublicLogTest(unittest.TestCase):
 def test_public_hold_has_no_raw_or_untrusted_content(self):
  for bad in ['http://example.invalid/secret', 'external\nlog', '/private/unknown', 'user:other datum']:
   safe=g.public_hold('modelsdev: '+bad)
   self.assertIn('[modelsdev]',safe); self.assertNotIn(bad,safe)
  self.assertIn('HTTP 403',g.public_hold('litellm: anonymous GitHub repository metadata unavailable (HTTP 403)'))
  self.assertIn('wait for reset',g.public_hold('cloudflare: public GitHub REST quota exhausted (HTTP 429); wait for reset'))
  self.assertIn('licensing',g.public_hold('cloudflare: new source rights header requires review'))

class MetadataScopeTest(unittest.TestCase):
 def test_only_nine_named_metadata_routes_may_attach_an_ephemeral_fixture(self):
  value='synthetic-marker-for-unit-verification';n=0
  for d in g.SOURCES.values():
   b='https://api.github.com/repos/'+d['repo']
   for url in (b,b+'/commits/'+d['branch'],b+'/git/trees/'+'b'*40+'?recursive=1'):
    req=g.public_request(url,value);self.assertEqual(req.get_method(),'GET');self.assertEqual(req.get_header('Authorization'),'Bearer '+value);self.assertNotIn('Authorization',req.headers);n+=1
   for url in (d['url'],g.rawurl(d,'b'*40,'README.md')):
    self.assertIsNone(g.public_request(url,value).get_header('Authorization'))
   for tail in ('/contents/README.md','/commits/other','/issues?state=all','/git/trees/'+('b'*40)+'?recursive=2'):
    with self.assertRaises(g.Hold):g.public_request(b+tail,value)
  for url in ('https://api.github.com/user','https://example.invalid','https://api.github.com:443/repos/anomalyco/models.dev','https://name@api.github.com/repos/anomalyco/models.dev'):
   with self.assertRaises((g.Hold,ValueError)):g.public_request(url,value)
  self.assertEqual(n,9)
 def test_redirect_is_blocked_and_reader_never_exposes_or_chases_auth(self):
  req=g.public_request('https://api.github.com/repos/anomalyco/models.dev','unit-test-read-only-value')
  for status in (301,302,303,307,308):
   with self.assertRaises(g.Hold):g.NoRedirect().redirect_request(req,None,status,'moved',{},'https://example.invalid')
  self.assertFalse(g.allowed_metadata('https://raw.githubusercontent.com/foo'))
  self.assertIs(g.source_fetcher({'GH_TOKEN':'ignored-test-marker'}),g.http_fetch)
  for fields in ({},{'GITHUB_ACTIONS':'true','GITHUB_REPOSITORY':'other'}):
   e=dict(fields,STARTUPBOT_CI_METADATA_TOKEN='only-a-test-marker')
   with self.assertRaises(g.Hold)as caught:g.source_fetcher(e)
   self.assertNotIn('only-a-test-marker',str(caught.exception));self.assertNotIn('STARTUPBOT_CI_METADATA_TOKEN',e)
  e={'STARTUPBOT_CI_METADATA_TOKEN':'short-lived-test-value','GITHUB_ACTIONS':'true','GITHUB_REPOSITORY':'tigerthong1102/startupbot-token-price-data','GITHUB_JOB':'verify-source','GITHUB_EVENT_NAME':'schedule'}
  self.assertTrue(callable(g.source_fetcher(e)));self.assertNotIn('STARTUPBOT_CI_METADATA_TOKEN',e)
