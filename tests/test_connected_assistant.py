import time,unittest
from unittest.mock import Mock
from akira.connected_assistant import PendingMessage,public_query,connected_answer,brief_context
from akira.assistant import compact_context,conversation_messages
import json


class ConnectedAssistant(unittest.TestCase):
    def test_public_query_never_contains_account_or_user_text(self):
        q=public_query('Analiza BTCUSDm ahora; cuenta 123456, saldo 44, contraseña PRIVADA')
        self.assertEqual(q,'(bitcoin)')
        self.assertIsNone(public_query('Recuerda que mi nombre es Luis'))
        self.assertIn('gold price',public_query('Noticias del oro hoy'))

    def test_pending_invalidated_by_edit_conversation_attachment_and_expiry(self):
        attachment={'name':'x'};pending=PendingMessage.create('Hola','one',attachment)
        self.assertTrue(pending.valid('Hola','one',attachment))
        self.assertFalse(pending.valid('Otro','one',attachment))
        self.assertFalse(pending.valid('Hola','two',attachment))
        self.assertFalse(pending.valid('Hola','one',dict(attachment)))
        self.assertFalse(pending.valid('Hola','one',attachment,now=pending.expires+1))

    def test_current_sources_reach_model_and_have_citations(self):
        lookup=Mock(return_value=[{'title':'Verified headline','url':'https://example.org/news','indexed_at':time.time()-60,'kind':'indexed_headline'}]);generate=Mock(return_value='Respuesta')
        answer=connected_answer('Qué noticias hay de BTC hoy',{'account':{'balance':44}},'gemma',lookup=lookup,generate=generate)
        context=generate.call_args.args[1]
        self.assertEqual(context['web_status'],'CURRENT_HEADLINES');self.assertEqual(len(context['web_sources']),1)
        self.assertIn('[1]',answer);self.assertIn('https://example.org/news',answer)

    def test_old_undated_and_unsafe_links_are_not_current_evidence(self):
        lookup=lambda _:[{'title':'old','url':'https://example.org','indexed_at':time.time()-90000},{'title':'unknown','url':'https://example.org/2'},{'title':'bad','url':'javascript:alert(1)','indexed_at':time.time()}]
        generate=Mock(return_value='No hay datos')
        answer=connected_answer('Analiza BTC ahora',{},'gemma',lookup=lookup,generate=generate)
        self.assertEqual(generate.call_args.args[1]['web_sources'],[])
        self.assertIn('sin resultados verificables',answer)

    def test_lookup_failure_does_not_disable_conversation_or_fabricate_live_data(self):
        generate=Mock(return_value='Hola')
        answer=connected_answer('Noticias BTC hoy',{},'gemma',lookup=Mock(side_effect=TimeoutError()),generate=generate)
        self.assertEqual(generate.call_count,1);self.assertIn('sin resultados verificables',answer)
        self.assertEqual(generate.call_args.args[1]['web_error'],'TimeoutError')

    def test_disabled_internet_attachment_and_cancel_send_no_queries(self):
        for options in ({'internet':False},{'images':('data:image/jpeg;base64,abc',)},{'cancel':lambda:True}):
            lookup=Mock();generate=Mock(return_value='Hola')
            connected_answer('Noticias BTC hoy',{},'gemma',lookup=lookup,generate=generate,**options);lookup.assert_not_called()
        lookup=Mock();connected_answer('Noticias BTC hoy',{'attachment':{'name':'private'}},'gemma',lookup=lookup,generate=Mock(return_value='ok'));lookup.assert_not_called()

    def test_account_profiles_cannot_evict_live_sources(self):
        generate=Mock(return_value='ok');lookup=lambda _:[{'title':'News','url':'https://example.org','indexed_at':time.time()}]
        context={'risk':{'profiles':{'BTCUSDm':dict((str(i),'x'*1000) for i in range(60))}},'account':{'balance':44}}
        connected_answer('BTC hoy',context,'gemma',lookup=lookup,generate=generate)
        packed=json.loads(compact_context(generate.call_args.args[1]))
        self.assertEqual(packed['web_sources'][0]['title'],'News')

    def test_multiturn_preserves_more_than_previous_single_pair(self):
        history=[('user','Mi nombre es Ana y mi color es azul'),('assistant','Entendido'),('user','Prefiero español'),('assistant','De acuerdo')]
        messages,output=conversation_messages('AKIRA','¿Cuál es mi color?',{},history,2048,lambda ms:sum(len(m['content'])//4+8 for m in ms))
        self.assertIn('Mi nombre es Ana',messages[1]['content']);self.assertEqual(len(messages),6)

    def test_long_history_fits_budget_and_preserves_new_question(self):
        history=[(role,'Texto de conversación '*80) for _ in range(12) for role in ('user','assistant')]
        count=lambda ms:sum(len(m['content'])//3+8 for m in ms)
        messages,output=conversation_messages('Eres AKIRA','Pregunta actual',{'memory':'x'*900},history,1024,count)
        self.assertLessEqual(count(messages)+output+40,1024);self.assertIn('Pregunta actual',messages[-1]['content'])


if __name__=='__main__':unittest.main()
