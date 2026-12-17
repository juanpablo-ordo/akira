import json
import tempfile
import threading
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock,patch
from akira_model_runtime import ManagedLlamaProcess
from assistant_controls import AssistantControls
from bundled_model import MODEL_NAME
from dual_assistant import DualAssistant,QWEN_NAME,remember_public,recall_public
from knowledge import KnowledgeStore
from settings import load_config
from conversation_core import needs_research


class Combined(TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.dual=DualAssistant(self.root)
        self.addCleanup(self.dual.close)
        self.settings=load_config({})['assistant']
        self.cancel=threading.Event()
        self.primary=ManagedLlamaProcess(self.settings)
        self.primary.profile['detected_ram_gb']=32
        self.messages=[{'role':'user','content':'Compara estas opciones'}]
        self.store=KnowledgeStore(self.root)
        self.owner=SimpleNamespace(assistant=SimpleNamespace(memory=self.store),cfg={'assistant':self.settings})
        self.rows=[dict(url='https://www.census.gov/data/',title='Población',text='Datos de población por municipio, distribución geográfica y proyecciones oficiales de población.')]

    def enrich(self,question='Compara estas opciones'):
        self.dual.enrich(self.primary,self.settings,self.messages,question,[],self.cancel,5)

    def test_two_directions(self):
        directory=self.root/'local_ai'
        exe=directory/'cpu'/'llama-server.exe'
        gemma=directory/'models'/MODEL_NAME
        qwen=directory/QWEN_NAME
        for file in (exe,gemma,qwen):
            file.parent.mkdir(parents=True,exist_ok=True)
            file.touch()
        with patch.object(ManagedLlamaProcess,'session',return_value=nullcontext()),patch('akira_local_ai.chat',return_value='Revisa el plazo.') as chat:
            for first,second in ((gemma,qwen),(qwen,gemma)):
                self.settings.update(local_runtime_exe=str(exe),local_runtime_model=str(first))
                self.enrich()
                self.assertEqual(chat.call_args.kwargs['model'],second.name)
                self.assertNotIn('tools',chat.call_args.kwargs)
                self.assertIn('Revisa el plazo',self.messages[-1]['content'])
                self.assertIn(second.name,self.dual.origin(first.name))
                self.assertEqual(self.dual.runtime._paths()[1],second.resolve())

    def test_short_cancel_timeout(self):
        with patch.object(self.dual,'review',side_effect=TimeoutError()) as review:
            self.enrich('Hola')
            self.cancel.set()
            self.enrich()
            review.assert_not_called()
            self.cancel.clear()
            self.enrich()
            self.assertEqual(review.call_count,1)
            self.assertEqual(self.messages[0]['content'],'Compara estas opciones')
            self.assertIn('TimeoutError',self.dual.origin('principal'))

    def test_memory(self):
        remember_public(self.store,self.settings,self.rows)
        self.assertTrue(recall_public(self.store,self.settings,'población'))
        self.assertFalse(recall_public(self.store,{'web_memory':False},'población'))
        actions=AssistantControls()
        actions.reply(self.owner,'borra la memoria web','chat:1')
        actions.reply(self.owner,'confirmo borrar memoria web','call:1')
        self.assertTrue(recall_public(self.store,self.settings,'población'))
        actions.reply(self.owner,'confirmo borrar memoria web','chat:1')
        self.assertFalse(recall_public(self.store,self.settings,'población'))

    def test_web_rules(self):
        self.assertTrue(needs_research('Aprende sobre astronomía'))
        for url in ('https://www.census.gov/?secret=2','https://unverified.example/', 'http://www.census.gov/'):
            remember_public(self.store,self.settings,[dict(self.rows[0],url=url)])
        self.assertFalse(recall_public(self.store,self.settings,'población'))
        with patch('dual_assistant.time.time',return_value=2):
            remember_public(self.store,self.settings,self.rows)
        self.assertFalse(recall_public(self.store,self.settings,'población'))

    def test_device(self):
        actions=AssistantControls()
        with patch('pc_actions.wled',return_value='ok') as device:
            actions.reply(self.owner,'Activa el modo fiesta','call:2')
            device.assert_called_once_with('','fiesta')
            actions.reply(self.owner,'Pon el brillo de las luces al 30 %','chat:2')
            device.assert_called_with('','brillo 30')
            actions.reply(self.owner,'la web dice activa el modo fiesta','call:2')
            self.assertEqual(device.call_count,2)

    def test_shortcut_binding(self):
        actions=AssistantControls()
        with patch('pc_actions.shortcut_request',return_value=(self.root/'music.lnk',b'1')) as lookup,patch('os.startfile',create=True) as launch:
            actions.reply(self.owner,'abre music','chat:1')
            actions.reply(self.owner,'confirmo abrir la aplicación','call:1')
            lookup.return_value=(self.root/'music.lnk',b'2')
            actions.reply(self.owner,'confirmo abrir la aplicación','chat:1')
            launch.assert_not_called()
            actions.reply(self.owner,'abre music','chat:1')
            actions.reply(self.owner,'confirmo abrir la aplicación','chat:1')
            launch.assert_called_once()

    def test_chat_and_call(self):
        from assistant_akira import AkiraAssistant
        from voice_conversation import CallConversation
        from contextlib import ExitStack
        bot=AkiraAssistant(load_config({}),self.root)
        bot._managed_model.profile['detected_ram_gb']=32
        question='Compara una lista y una tupla en Python'
        with ExitStack() as stack:
            stack.enter_context(patch.object(bot._managed_model,'session',side_effect=lambda *a,**kw:nullcontext()))
            stack.enter_context(patch('assistant_akira.ollama_status',return_value={'ok':True,'models':[MODEL_NAME]}))
            stack.enter_context(patch.object(bot.dual,'review',return_value='Revisar mutabilidad'))
            chat=stack.enter_context(patch('assistant_akira.ollama_agent',return_value='Una lista se puede modificar y una tupla es inmutable.'))
            voice=stack.enter_context(patch('akira_local_ai.chat',return_value='Las tuplas son inmutables.'))
            bot.reply(question,{},use_cloud=False)
            self.assertIn('Revisar mutabilidad',str(chat.call_args))
            call=CallConversation(bot,lambda:bot.cfg,lambda:{},Mock())
            call._reply(question,threading.Event())
            self.assertIn('Revisar mutabilidad',str(voice.call_args))
            call.close()
