from pathlib import Path
import json,os
book=json.loads(Path('site-manifest.json').read_bytes());rows=book['preview']['coverage']
assert len(book['sourceMeta'])==3
text='### Public pricing-source check\n\nSources checked: '+book['checkedAt']+' UTC. This is a read-only verification, not a published price update.\n\n'+str(rows['offers'])+' route/model offers; '+str(rows['priced'])+' checked against the provider; '+str(rows['reference'])+' licensed catalog reference quotes.\n\n'+''.join('- '+k+': SHA-256 `'+v['sha256']+'`\n' for k,v in book['sourceMeta'].items())
if 'GITHUB_STEP_SUMMARY' in os.environ:
 with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:f.write(text)
else:print(text)
