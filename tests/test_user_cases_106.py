import threading
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch,Mock
from email.utils import formatdate
import time

from assistant_akira import AkiraAssistant
from assistant_controls import AssistantControls
from engine import Engine
from global_sources import news_feed,prioritize_bitcoin
from identity_lookup import lookup,subject
from settings import load_config
from studio_presenter import entry_explanation
from tests.fixtures import PendingCase
from voice_conversation import CallConversation


class UserCases(TestCase):
    def test_whatsapp(self):
        actions=AssistantControls()
        with patch('pc_actions.sys.platform','win32'),patch('os.startfile',create=True) as start:
            for phrase in ('¿Puedes abrir mi WhatsApp?','Akira, ¿podrías abrirme WhatsApp por favor?', 'abre mi Whats App'):
                for channel in ('call:1','chat:1'):
                    self.assertIn('Windows recibió',actions.reply(None,phrase,channel))
                    start.assert_called_with('whatsapp:')
            self.assertEqual(start.call_count,6)
            for phrase in ('no abras mi WhatsApp','¿Qué significa abre WhatsApp?', 'abre WhatsApp y envía un mensaje','abre WhatsApp & calc'):
                self.assertIsNone(actions.reply(None,phrase,'chat:1'))
            self.assertEqual(start.call_count,6)
            start.side_effect=[OSError(),None]
            self.assertIn('WhatsApp Web',actions.reply(None,'abre mi whatsapp','call:1'))
            start.assert_called_with('https://web.whatsapp.com/')

    def test_identity_chat_and_call(self):
        q='¿Quién es Whatever Tomorrow?'
        def web(term,**kwargs):
            return {'results':[dict(url='https://portal.sat.gob.gt/',title='SAT',text='Registro tributario'),
                               dict(url='https://example.org/channel',title='Werevertumorro',text='Gabriel Montiel, creador de videos.')]}
        def yt(term):
            return [dict(url='https://www.youtube.com/watch?v=1',title='Chet Faker - Whatever Tomorrow',author='Chet Faker'),
                    dict(url='https://www.youtube.com/watch?v=2',title='Mi video',author='Werevertumorro')]
        with tempfile.TemporaryDirectory() as tmp,patch('identity_lookup.lookup_current_fact',side_effect=web),patch('identity_lookup.youtube_search',side_effect=yt),patch('assistant_akira.ollama_agent',side_effect=AssertionError()):
            bot=AkiraAssistant(load_config({}),Path(tmp))
            answer=bot.reply(q,{},False)
            self.assertNotIn('SAT',answer)
            self.assertIn('Chet Faker',answer)
            self.assertIn('Quizá',answer)
            self.assertIn('Gabriel Montiel',answer)
            self.assertIn('youtube.com',answer)
            call=CallConversation(bot,lambda:bot.cfg,lambda:{},Mock())
            call._reply(q,threading.Event())
            spoken=call.history[-1]['content']
            self.assertNotIn('https:',spoken)
            self.assertIn('Werevertumorro',spoken)
            call.close()

    def test_windows_result_does_not_identify_creator_by_film_credits(self):
        movie=dict(title='Dedicada a mi ex',url='https://es.wikipedia.org/wiki/Dedicada_a_mi_ex',
                   text='Dedicada a mi ex es una película de comedia. En la película aparecen personalidades de YouTube como Werevertumorro.')
        channel=dict(title='LOS PEORES VECINOS ◀︎▶︎WEREVERTUMORRO◀︎▶︎',author='Werever2morro',url='https://www.youtube.com/watch?v=hGJbfMbJm3M')
        song=dict(title='Chet Faker - Whatever Tomorrow (Official Music Video)',author='Chet Faker',url='https://www.youtube.com/watch?v=EWvZF-Nu9ZU')
        with patch('identity_lookup.lookup_current_fact',return_value={'results':[movie]}),patch('identity_lookup.youtube_search',return_value=[channel,song]):
            for spoken in (True,False):
                answer,rows=lookup('¿Quién es Whatever Tomorrow?',None,spoken=spoken)
                self.assertIn('Gabriel Montiel',answer)
                self.assertIn('Chet Faker',answer)
                self.assertNotIn('película',answer)
                self.assertNotIn(movie['url'],[r['url'] for r in rows])

    def test_irrelevant_and_offline(self):
        q='quien es cualquier artista'
        with patch('identity_lookup.lookup_current_fact',return_value={'results':[dict(url='https://www.sat.gob.gt/',title='SAT',text='registro público')]}),patch('identity_lookup.youtube_search',side_effect=TimeoutError):
            self.assertIn('No pude verificar',lookup(q,None)[0])
            self.assertIn('No tengo conexión',lookup(q,None,False)[0])
        for private in ('Quién es mi jefe','Quién es el presidente','quién es tu creador','quién es 123456789'):
            self.assertFalse(subject(private))

    def test_bitcoin(self):
        now=time.time()
        rows=[dict(title=title,date=formatdate(now-age),url='https://example.org/') for title,age in
              [('Bitcoin ETF',120),('Oro',60),('BTC',90000)]]
        with patch('global_sources.parse_rss',return_value=rows):
            feed=news_feed('CoinDesk Bitcoin')
        self.assertEqual([r['title'] for r in feed],['Bitcoin ETF'])
        self.assertEqual(prioritize_bitcoin([{'title':'Otro'}]*25+feed)[0]['title'],'Bitcoin ETF')


class RiskCases(PendingCase,TestCase):
    def test_two_positions(self):
        self.cfg=load_config({})
        self.cfg['mode']='trade'
        self.g.cfg=self.cfg
        engine=Engine(self.g,self.cfg,self.g.log)
        self.addCleanup(engine.close)
        positions=[self.api.add_position('BTCUSDm',magic=0,sl=0,tp=0) for _ in range(2)]
        view=engine.step()
        report=entry_explanation(view)
        for p in positions:
            self.assertIn('#'+str(p.ticket),report)
            self.assertNotIn('#'+str(p.ticket),entry_explanation(view,True))
        self.assertIn('sin SL',report)
        self.assertFalse(self.api.sent)
        self.assertEqual(view['portfolio_risk']['available_usd'],0)

    def test_known_risk(self):
        for _ in range(2):self.api.add_position('BTCUSDm',magic=0,entry=60000,sl=59999,tp=60003)
        ledger=self.g.reservation_ledger(self.g.snapshot())
        self.assertTrue(ledger['risk_known'])
        self.assertGreater(ledger['available_usd'],0)
