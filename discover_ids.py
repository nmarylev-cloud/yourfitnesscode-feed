#!/usr/bin/env python3
"""One-time setup helper; only use with a NEW dedicated read-only bot, never with an existing bot/webhook."""
import getpass,json,re,urllib.parse,sys
from build_feed import api_get,SOURCES
def main():
 print('Use only the NEW dedicated MAX sync bot. Token is entered locally, not echoed.')
 token=getpass.getpass('MAX bot token: ').strip()
 if not token: return
 found={}
 while len(found)<3:
  input('Add the dedicated bot to ONE of the three public channels, with only read access. Then press Enter. (Ctrl+C to stop)')
  res=api_get('/updates?'+urllib.parse.urlencode({'types':'bot_added','timeout':0,'limit':100}),token)
  for event in res.get('updates',[]):
   if event.get('update_type')!='bot_added' or not event.get('is_channel'):continue
   cid=str(event.get('chat_id',''))
   if not re.fullmatch(r'-?\d{1,20}',cid):continue
   chat=api_get('/chats/'+cid,token)
   for key,(title,slug) in SOURCES.items():
    if chat.get('is_public') is True and chat.get('type')=='channel' and str(chat.get('link','')).rstrip('/').lower()==('https://max.ru/'+slug).lower():
     found[key]=cid;print('Verified:',title)
  print('Channels verified:',len(found),'of 3')
 print('Copy this JSON into the private MAX_CHANNEL_IDS repository secret (not into a public file):')
 print(json.dumps(found,ensure_ascii=False))
if __name__=='__main__':
 try:main()
 except KeyboardInterrupt:print('\nStopped; no token saved.')
 except RuntimeError as e:print('Setup stopped:',e,file=sys.stderr);sys.exit(1)
