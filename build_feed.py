#!/usr/bin/env python3
"""Read only owner-authorized MAX channels using the documented Bot API.
Publish sanitized public post summaries and canonical public links, never tokens or raw API responses.
"""
import json, os, re, ssl, sys, tempfile, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
API='https://platform-api2.max.ru'
SOURCES={
 'yourfitnesscode':('ВашФитнесКод','yourfitnesscode'),
 'channel_your_fit_path':('ТвойФитПуть','channel_your_fit_path'),
 'channel_muskflash':('MuskFlash','channel_MuskFlash')
}
AD=re.compile(r'(?iu)(?:#\s*реклама\b|\bреклама\b|\bрекламодатель\b|\berid\b|\bпромокод\w*|\bскидк\w*|\bзакаж(?:и|ите|ать)\b|\bкуп(?:и|ить|ите)\b|\bраспродаж\w*|\bакци[яию]\b|\bпартн[её]рск\w*\s+(?:ссылк|материал)|\bстоимост\w*|\d[\d\s]*\s*(?:₽|рубл(?:ей|я|ь)|руб\.)|\bпо\s+ссылке\s+ниже\b|\bозон\b|\bwildberries\b|\bмаркетплейс\w*|\bрся\b)')
# Unmarked promo/lead-generation and social-platform-only captions.
PROMO=re.compile(r'(?iu)(?:ссылк\w*\s+(?:в\s+(?:профил\w*|шапк\w*|био|описани\w*)|под\s+видео)|бесплатн\w*\s+приложени\w*|(?:рекламн\w*|партн[её]рск\w*)\s+предложени\w*|пиши(?:те)?\s+(?:нам\s+)?в\s+(?:личку|личные\s+сообщения|директ)|(?:скачай\w*|установи\w*)\s+приложени\w*)')
META=re.compile(r'(?iu)^\s*(?:вот\s+(?:перевод|адаптированн\w*\s+(?:текст|верси\w*))|перевод\s+вашего\s+текста)[^\n]{0,300}\n+')
HASH=re.compile(r'(?u)(?<!\w)#[\w]+')
SOCIAL_CTA=re.compile(r'(?iu)^[^\w\n]{0,8}подписывай(?:ся|тесь)\b[^\n]*$')
HAS_URL=re.compile(r'(?i)https?://|www\.|(?:ya\.cc|clck\.ru|ozon\.ru|wildberries\.ru|t\.me|vk\.cc|bit\.ly|goo\.gl)/')
FIT=re.compile(r'(?iu)тренир|трениров|упражнен|мышц|подход|повторен|гантел|штанг|тяга|присед|разгиб|жим|растяж|фитнес|питани|рецепт|ингредиент|овсян|творог|см[уо]зи|белок|белков|перекус|завтрак|восстановлен|сон|отдых|спорт')
BOX=re.compile(r'(?iu)бокс|бокс[её]р|джеб|удар|спарринг|защит|ног\b|стойк|уклон|трениров|комбинаци|ринг|перчатк|футворк')
RECIPE=re.compile(r'(?iu)ингредиент|приготовлен|рецепт|коктейль|смузи|завтрак|перекус')
RECOVERY=re.compile(r'(?iu)восстановлен|сон\b|перерыв|отдых')
CONTROL=re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
LINK=re.compile(r'^https://max\.ru/([A-Za-z0-9_]+)/([A-Za-z0-9_-]+)$')
def fail(message): raise RuntimeError(message)
def clean(value,limit):
    if not isinstance(value,str): return ''
    return CONTROL.sub('',value).strip()[:limit]
def api_get(path,token):
    # No redirect following with authorization header. Never disable TLS verification.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*_args,**_kwargs): return None
    ctx=ssl.create_default_context()
    ca=os.environ.get('MAX_CA_FILE','').strip()
    if ca: ctx.load_verify_locations(cafile=ca)
    req=urllib.request.Request(API+path,headers={'Authorization':token,'Accept':'application/json','User-Agent':'YourFitnessCode-Feed/1.0'})
    opener=urllib.request.build_opener(NoRedirect(),urllib.request.HTTPSHandler(context=ctx))
    try:
        with opener.open(req,timeout=25) as res:
            data=res.read(4_000_001)
            if len(data)>4_000_000: fail('MAX API response too large')
            return json.loads(data)
    except urllib.error.HTTPError as exc:
        fail(f'MAX API HTTP {exc.code}')
    except (OSError,ValueError) as exc:
        fail('MAX API connection/TLS/JSON failure: '+type(exc).__name__)
def safe_link(link,source):
    match=LINK.fullmatch(link) if isinstance(link,str) else None
    # Canonical link must correspond to this exact public channel.
    if not match or match[1].lower()!=source.lower(): return None
    return link
def normalize(msg,source,chat_id,blocked):
    if not isinstance(msg,dict): return None
    recipient=msg.get('recipient') or {}
    if recipient.get('chat_type')!='channel' or str(recipient.get('chat_id'))!=str(chat_id): return None
    body=msg.get('body') or {};mid=clean(body.get('mid'),250);link=safe_link(msg.get('url'),source)
    if not mid or not link or mid in blocked or link in blocked: return None
    # A user-created public text or video caption only; no forwarded or shared post.
    if msg.get('link') or msg.get('linked_message') or msg.get('link_type') or msg.get('forwarded_message'): return None
    text=clean(body.get('text'),4000)
    if len(text)<15 or AD.search(text) or HAS_URL.search(text) or PROMO.search(text): return None
    text=META.sub('',text).strip()
    text='\n'.join(line for line in text.splitlines() if not SOCIAL_CTA.fullmatch(line)).strip()
    if len(re.sub(r'[^\w]','',HASH.sub('',text)))<5: return None
    attachments=body.get('attachments') or []
    if not isinstance(attachments,list):return None
    # Allow photos/videos only; buttons, share cards, contacts, files, unknown types fail closed.
    if any(not isinstance(a,dict) or a.get('type') not in ('image','video') for a in attachments):return None
    markup=body.get('markup') or []
    if not isinstance(markup,list): return None
    if any(not isinstance(m,dict) or m.get('type') in ('link','text_link','user_mention','mention') or m.get('url') or m.get('user_id') for m in markup): return None
    if body.get('keyboard') or body.get('buttons'): return None
    search=BOX if source=='channel_MuskFlash' else FIT
    if not search.search(text):return None
    import hashlib
    ts=msg.get('timestamp')
    if not isinstance(ts,int) or ts<=0:return None
    try: day=datetime.fromtimestamp(ts/1000,timezone.utc).strftime('%d.%m.%Y')
    except (ValueError,OverflowError,OSError):return None
    first=text.splitlines()[0].strip()
    # Russian name, actual excerpt and official source link, not invented titles.
    title=first[:105].rstrip()
    if len(first)>105:title=title.rstrip(' ,.;:')+'…'
    is_video=any(a.get('type')=='video' for a in attachments)
    if source=='channel_MuskFlash':cat,typ='Бокс','boxing'
    elif is_video:cat,typ='Видео','training'
    elif RECIPE.search(text):cat,typ='Рецепты','nutrition'
    elif RECOVERY.search(text):cat,typ='Восстановление','recovery'
    else:cat,typ='Тренировки','training'
    title=title or 'Материал канала'
    return {'id':'max_'+hashlib.sha256((source+':'+mid).encode()).hexdigest()[:20],
      'cat':cat,'type':typ,'source':next(v[0] for v in SOURCES.values() if v[1]==source),
      'title':title,'desc':('Видео в MAX — открыть оригинал' if is_video else text.replace('\n',' ')[:180]),
      'duration':day,'link':link,'body':text[:2700],'published_at':ts,'external_video':is_video}
def collect(channel_ids,token,excluded,get=api_get):
    # Abort if any channel is unavailable: previous published JSON stays unchanged.
    if set(channel_ids)!=set(SOURCES): fail('Configure all three channel IDs first')
    posts=[];raw_total=0
    for key,(_,slug) in SOURCES.items():
        chat_id=str(channel_ids[key])
        if not re.fullmatch(r'-?\d{1,20}',chat_id):fail('Invalid configured channel ID: '+key)
        if chat_id=='0':fail('Missing configured channel ID: '+key)
        channel=get('/chats/'+chat_id,token)
        if not isinstance(channel,dict) or str(channel.get('chat_id'))!=chat_id or channel.get('type')!='channel' or channel.get('status')!='active' or channel.get('is_public') is not True or str(channel.get('link','')).rstrip('/').lower()!=('https://max.ru/'+slug).lower():fail('Channel is not verified as the expected public source: '+key)
        result=get('/messages?'+urllib.parse.urlencode({'chat_id':chat_id,'count':50}),token)
        if not isinstance(result,dict) or not isinstance(result.get('messages'),list):fail('Unexpected MAX response: '+key)
        raw_total+=len(result['messages'])
        items=[normalize(m,slug,chat_id,excluded) for m in result['messages']]
        posts.extend(i for i in items if i)
    if not posts:fail('No suitable materials; keep previous feed')
    # Deduplicate by canonical link and deterministic ID.
    unique={};seen=set()
    for item in sorted(posts,key=lambda x:x['published_at'],reverse=True):
        if item['link'] in seen or item['id'] in unique:continue
        seen.add(item['link']);unique[item['id']]=item
    return {'schema':1,'updated_at':datetime.now(timezone.utc).isoformat(),'items':list(unique.values())[:100]}, raw_total
def main():
    token=os.environ.get('MAX_BOT_TOKEN','').strip()
    if not token:fail('MAX_BOT_TOKEN secret not configured')
    try: ids=json.loads(os.environ.get('MAX_CHANNEL_IDS','{}'))
    except ValueError:fail('MAX_CHANNEL_IDS secret must be JSON')
    if not isinstance(ids,dict):fail('MAX_CHANNEL_IDS secret must be object')
    excluded=set(json.loads(Path('exclude.json').read_text(encoding='utf-8')))
    out,raw=collect(ids,token,excluded)
    path=Path('public');path.mkdir(exist_ok=True)
    (path/'feed.json.tmp').write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    (path/'feed.json.tmp').replace(path/'feed.json')
    (path/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>ВашФитнесКод · Лента</title><p>Публичная лента приложения ВашФитнесКод.</p><a href="feed.json">feed.json</a>',encoding='utf-8')
    print(f'Feed created. Checked {raw}, published {len(out["items"])} eligible public items. No raw API data logged.')
if __name__=='__main__':
    try:main()
    except Exception as e:
        print('Sync stopped: '+str(e),file=sys.stderr);sys.exit(1)
