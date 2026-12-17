from unittest import TestCase
from unittest.mock import Mock,patch
import tempfile
from pathlib import Path
from types import SimpleNamespace
from assistant_controls import AssistantControls
from bundled_model import QWEN_PATH,MODEL_PATH,MODEL_NAME
from settings import load_config
from akira_model_runtime import ManagedLlamaProcess
from language_normalization import followup_definition
import economic_calendar as cal
import pc_actions


class DesktopActions(TestCase):
    def setUp(self):
        self.actions=AssistantControls()
        self.owner=SimpleNamespace(cfg=load_config({}))

    def ask(self,text,channel='chat:1'):
        return self.actions.reply(self.owner,text,channel)

    def test_definition(self):
        for key in ('content','text'):
            history=[{'role':'user',key:'DIME QUE ES GTTA 6'},{'role':'assistant',key:'¿Qué significa?'}]
            self.assertEqual(followup_definition('GTA 6',history),'¿Qué es GTA 6?')
            self.assertEqual(followup_definition('BTCUSD',history),'BTCUSD')
            self.assertEqual(followup_definition('GTA 6',[{'role':'user',key:'abre GTTA 6'}]),'GTA 6')

    def test_model_status_and_selection(self):
        a=self.owner.cfg['assistant']
        a['local_runtime_model']=QWEN_PATH
        cfg=load_config(self.owner.cfg)
        self.owner.cfg=cfg
        a=cfg['assistant']
        for key in ('local_model','local_model_lite','fast_chat_model'):
            self.assertEqual(a[key],Path(QWEN_PATH).name)
        runtime=ManagedLlamaProcess(a)
        self.owner.assistant=SimpleNamespace(_managed_model=runtime)
        self.assertIn('Todavía',self.ask('¿Usas Qwen?'))
        runtime._launch_command=['test','--model',QWEN_PATH]
        runtime.record_generation()
        a['local_runtime_model']=MODEL_PATH
        self.owner.cfg=load_config(cfg)
        self.assertEqual(self.owner.cfg['assistant']['local_model'],MODEL_NAME)
        answer=self.ask('¿Qué modelo usas?','call:1')
        self.assertIn('verificada en esta sesión: '+Path(QWEN_PATH).name,answer)
        self.assertIn(MODEL_NAME,answer)

    def test_folder(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path,'home',return_value=Path(tmp)):
            base=Path(tmp)/'Documents'
            base.mkdir()
            self.assertIn('Creé',self.ask('Akira, crea una carpeta llamada Pruebas'))
            self.assertIn('Ya existe',self.ask('crea la carpeta Pruebas','call:1'))
            self.assertIn('sin rutas',self.ask('crea carpeta ../escape'))
            self.assertEqual(list(base.iterdir()),[base/'Pruebas'])

    def test_no_untrusted_commands(self):
        for text in ('no abras paint','abre paint && calc','explica cómo abre paint','abre cmd','"abre paint"','no apagues las luces'):
            self.assertIsNone(self.ask(text))
        with patch('pc_actions.sys.platform','win32'),patch.dict('os.environ',SystemRoot='C:/Windows'),patch('pc_actions.subprocess.Popen') as launch:
            for channel in ('call:2','chat:1'):
                self.assertIn('Windows recibió',self.ask('Akira, ¿puedes abrir Paint por favor?',channel))
            self.assertEqual(launch.call_count,2)
            self.assertFalse(launch.call_args.kwargs['shell'])

    @patch('pc_actions.http.client.HTTPConnection')
    def test_lights(self,connect):
        for ip in ('','127.0.0.1','8.8.8.8','localhost','169.254.1.1','192.168.0.2/path'):
            self.assertIn('IP privada',pc_actions.wled(ip,'apaga'))
        connect.assert_not_called()
        self.owner.cfg['assistant']['wled_ip']='192.168.0.10'
        def response(body):
            return Mock(status=200,read=Mock(return_value=body))
        for rgb in ('255,0,0','0,0,255'):
            connect.return_value.getresponse.side_effect=[
                response('{"on":false,"seg":[]}'),response('{}'),
                response('{"on":true,"seg":[{"id":0,"fx":0,"col":[['+rgb+']]}]}')]
            answer=self.ask('pon las luces en azul','call:1')
            self.assertIn('confirmó' if rgb=='0,0,255' else 'No pude',answer)

    def test_fallback(self):
        from datetime import datetime,timezone
        now=datetime.now(timezone.utc)
        def row(year):
            return f"New Residential Sales {cal.MONTHS[now.month-1]} {now.day}, {year} 10:00 AM".encode()
        with patch('studio059.research_hub.get',side_effect=[ValueError(),row(now.year-1)+b' '+row(now.year)]):
            self.assertEqual([x['url'] for x in cal.download('Census',now.year)],[cal.CENSUS_LIST])
        with patch('studio059.research_hub.get',side_effect=[b'',row(now.year-1)]):
            with self.assertRaises(ValueError):
                cal.download('Census',now.year)
