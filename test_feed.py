import unittest
from build_feed import normalize,collect,SOURCES
from urllib.parse import parse_qs,urlsplit
BASE=1798030800000
def message(chat=11,slug='yourfitnesscode',ident='a1',text='Тренировка ног: приседания и техника выполнения',attachments=None,markup=None):
 return {'recipient':{'chat_id':chat,'chat_type':'channel'},'timestamp':BASE,'url':f'https://max.ru/{slug}/{ident}','link':None,
  'body':{'mid':ident,'text':text,'attachments':attachments or [],'markup':markup or []}}
class Tests(unittest.TestCase):
 def test_normal(self):
  self.assertEqual(normalize(message(),'yourfitnesscode',11,set())['cat'],'Тренировки')
  self.assertEqual(normalize(message(attachments=[{'type':'video','payload':{'token':'SECRET'}}]),'yourfitnesscode',11,set())['cat'],'Видео')
  self.assertNotIn('SECRET',str(normalize(message(attachments=[{'type':'video','payload':{'token':'SECRET'}}]),'yourfitnesscode',11,set())))
 def test_ads(self):
  for text in ['Фитнес тренажер: купите в магазине', 'Рецепт протеина #Реклама', 'Тренировка, скидка 20%','Смузи https://ya.cc/sales','Фитнес erid 123','Упражнения за 800 ₽','Фитнес — промокод ABC']:
   self.assertIsNone(normalize(message(text=text),'yourfitnesscode',11,set()),text)
  self.assertIsNone(normalize(message(attachments=[{'type':'inline_keyboard','payload':{'url':'https://example.com'}}]),'yourfitnesscode',11,set()))
  self.assertIsNone(normalize(message(markup=[{'type':'link','url':'https://example.com'}]),'yourfitnesscode',11,set()))
 def test_unmarked_promos_and_caption_noise(self):
  for text in ['Бесплатное приложение для бокса по ссылке в профиле. Упражнения на мешке', 'Тренировка мышц: скачайте приложение', '#тренер #боксфитнес #упражнения']:
   self.assertIsNone(normalize(message(text=text),'yourfitnesscode',11,set()),text)
  text='Вот перевод вашего текста на русский язык, адаптированный для социальных сетей:\n\nТренировка ног: приседания и техника выполнения\n⚡ Подписывайтесь на канал'
  item=normalize(message(text=text),'yourfitnesscode',11,set())
  self.assertEqual(item['title'],'Тренировка ног: приседания и техника выполнения')
  self.assertNotIn('Подписывайтесь',item['body'])
 def test_wrong_source(self):
  self.assertIsNone(normalize(message(chat=12),'yourfitnesscode',11,set()))
  self.assertIsNone(normalize(message(slug='other_channel'),'yourfitnesscode',11,set()))
  self.assertIsNone(normalize(message(),'yourfitnesscode',11,{'a1'}))
  forwarded=message();forwarded['link']={'type':'forward'};self.assertIsNone(normalize(forwarded,'yourfitnesscode',11,set()))
 def test_collect(self):
  ids={'yourfitnesscode':'11','channel_your_fit_path':'12','channel_muskflash':'13'}
  def get(path,token):
   if path.startswith('/chats/'):
    chat=path.split('/')[-1];slug={'11':'yourfitnesscode','12':'channel_your_fit_path','13':'channel_MuskFlash'}[chat]
    return {'chat_id':int(chat),'type':'channel','status':'active','is_public':True,'link':'https://max.ru/'+slug}
   chat=parse_qs(urlsplit(path).query)['chat_id'][0]
   slug={ '11':'yourfitnesscode','12':'channel_your_fit_path','13':'channel_MuskFlash' }[chat]
   s=message(chat=int(chat),slug=slug,ident=chat,text='Бокс: тренировка защиты и стойки' if chat=='13' else 'Тренировка мышц: упражнения и подходы')
   return {'messages':[s,s,message(chat=int(chat),slug=slug,ident='ad'+chat,text='Тренировки, #реклама магазин')]}
  out,raw=collect(ids,'TEST-TOKEN',set(),get)
  self.assertEqual(raw,9)
  self.assertEqual(len(out['items']),3)
  self.assertEqual({i['source'] for i in out['items']},{'ВашФитнесКод','ТвойФитПуть','MuskFlash'})
  self.assertNotIn('TEST-TOKEN',str(out))
 def test_failure_does_not_make_feed(self):
  with self.assertRaises(RuntimeError):collect({},'x',set(),lambda *_:{})
if __name__=='__main__':unittest.main()
