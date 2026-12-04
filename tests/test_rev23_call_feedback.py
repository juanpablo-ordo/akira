import builtins
import sys
import tempfile
import threading
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import Mock, patch

from voice_conversation import CallConversation
from voice_session import VoiceSession, transcribe_with_recovery


class CallFeedbackTests(unittest.TestCase):
    def test_streaming_sentences_handles_cjk_without_splitting_decimal_prices(self):
        from voice_conversation import SentenceStream
        spoken=[];stream=SentenceStream(spoken.append)
        stream.update('目标是3.50美元。现在继续！')
        self.assertEqual(spoken,['目标是3.50美元。','现在继续！'])
        stream.finish('目标是3.50美元。现在继续！')
        self.assertEqual(len(spoken),2)
        spoken=[];stream=SentenceStream(spoken.append)
        stream.update('La meta es 3.')
        self.assertEqual(spoken,[])
        stream.update('La meta es 3.50 dólares. ')
        self.assertEqual(spoken,['La meta es 3.50 dólares.'])
        stream.finish('La meta es 3.50 dólares. ')
        self.assertEqual(len(spoken),1)

    def test_interruption_preserves_next_turn_until_previous_reply_unwinds(self):
        entered=threading.Event();release=threading.Event();answered=threading.Event()
        voice=Mock();assistant=SimpleNamespace(chats=Mock())
        def operation(text,_snapshot):
            if text=='primero':
                entered.set();release.wait(3);return 'respuesta anterior'
            answered.set();return 'respuesta nueva'
        call=CallConversation(assistant,dict,dict,voice,operation=operation)
        self.assertTrue(call.ask('primero'))
        self.assertTrue(entered.wait(3))
        call.interrupt()
        self.assertTrue(call.ask('segundo'))
        self.assertFalse(answered.is_set())
        release.set()
        self.assertTrue(answered.wait(3))
        for thread in threading.enumerate():
            if thread.name=='AkiraSpokenTurn':thread.join(3)
        answers=[c.kwargs['text'] for c in voice.event.call_args_list if c.args and c.args[0]=='answer']
        self.assertEqual(answers,['respuesta nueva'])
        call.close()

    def test_voice_source_followup_preserves_the_subject(self):
        from voice_conversation import call_research_query
        history=[{'role':'user','content':'Busca noticias de Xbox'},{'role':'assistant','content':'Encontré una noticia.'}]
        self.assertEqual(call_research_query('Dame otras fuentes',history),'Busca noticias de Xbox')
        self.assertEqual(call_research_query('Hola',history),'Hola')

    def test_call_searches_general_topics_when_explicitly_requested(self):
        from voice_conversation import call_web_lookup
        result={'results':[{'title':'Referencia','url':'https://example.org/','text':'Evidencia'}]}
        with patch('web_facts.lookup_current_fact',return_value=result) as general,patch('web_facts.lookup_verified_current_fact') as strict:
            self.assertEqual(call_web_lookup('Busca información sobre las cámaras Nikon'),result)
            general.assert_called_once()
            strict.assert_not_called()

    def test_call_keeps_public_office_verification_and_skips_casual_search(self):
        from voice_conversation import call_web_lookup
        with patch('web_facts.lookup_current_fact') as general,patch('web_facts.lookup_verified_current_fact',return_value={'results':[]}) as strict:
            self.assertIsNone(call_web_lookup('Hola'))
            self.assertEqual(call_web_lookup('Quién es el presidente actual de Guatemala'),{'results':[]})
            strict.assert_called_once()
            general.assert_not_called()

    def test_short_voice_retries_when_vad_misses_the_entire_utterance(self):
        model = Mock()
        model.transcribe.side_effect = [
            ([], None),
            ([SimpleNamespace(text='¿Me oyes?')], None),
        ]

        result = transcribe_with_recovery(model, [0.01] * 9600)

        self.assertEqual(result, '¿Me oyes?')
        self.assertTrue(model.transcribe.call_args_list[0].kwargs['vad_filter'])
        self.assertFalse(model.transcribe.call_args_list[1].kwargs['vad_filter'])

    def test_resuming_during_a_reply_keeps_the_microphone_gated(self):
        voice = VoiceSession('.', Mock(), {}, {})
        voice.pause()
        voice.start_response()
        voice.resume()

        self.assertFalse(voice.paused.is_set())
        self.assertTrue(voice.awaiting.is_set())
        voice.finish_response()
        self.assertFalse(voice.awaiting.is_set())

    def test_generated_answer_is_visible_even_when_audio_is_unavailable(self):
        voice = Mock()
        assistant = SimpleNamespace(chats=Mock())
        call = CallConversation(assistant, dict, dict, voice)

        call._reply('Recuerda que el oro es mi activo favorito.', threading.Event())

        voice.event.assert_called_once_with('answer', text='Lo recordaré.')
        voice.enqueue_speech.assert_called_once_with('Lo recordaré.')
        voice.finish_response.assert_called_once()

    def test_missing_inference_dependency_does_not_leave_the_call_busy(self):
        voice = Mock()
        call = CallConversation(Mock(), dict, dict, voice)
        call.busy = True
        original_import = builtins.__import__

        def import_without_inference(name, *args, **kwargs):
            if name == 'local_inference':
                raise ImportError('Dependencia de IA ausente')
            return original_import(name, *args, **kwargs)

        with patch('builtins.__import__', side_effect=import_without_inference):
            call._reply('¿Me oyes?', threading.Event())

        self.assertFalse(call.busy)
        self.assertEqual(voice.event.call_args.args[0], 'error')
        voice.finish_response.assert_called_once()

    def test_empty_wave_is_reported_before_playback(self):
        def write_empty_wave(request, _cancelled):
            with wave.open(request['path'], 'wb') as wav:
                wav.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))

        with tempfile.TemporaryDirectory() as root:
            events = []
            voice = VoiceSession(root, events.append, {'streaming_call': True}, {})
            synthesizer = SimpleNamespace(render=write_empty_wave, close=Mock())
            with patch('voice_session.SpeechServer', return_value=synthesizer), patch.dict(
                sys.modules, {'numpy': Mock(), 'sounddevice': Mock()}
            ):
                voice.speak('Esta respuesta debería producir audio.')
                voice._threads[-1].join(3)

            self.assertFalse(voice.speaking.is_set())
            self.assertNotIn('playback_start', [event['kind'] for event in events])
            self.assertTrue(
                any('audio vacío' in event.get('text', '') for event in events if event['kind'] == 'error')
            )


if __name__ == '__main__':
    unittest.main()
