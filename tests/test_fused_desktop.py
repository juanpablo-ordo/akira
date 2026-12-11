import tempfile
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
from PySide6.QtWidgets import QApplication


class FusedDesktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_avatar_and_indicator_use_one_classic_window(self):
        from desktop_qt import StudioWindow
        from studio_widgets import CandleChart
        with tempfile.TemporaryDirectory() as root:
            window=StudioWindow(root,preview=True,start_actor=False)
            try:
                window.show();self.app.processEvents()
                self.assertTrue(all(a.cortex.avatar_shape=='Samoyedo' for a in window.avatars))
                chart=next(iter(window.analysis_widgets.values()))[2]
                self.assertIsInstance(chart,CandleChart)
                chart.plot_frame='M5';chart.set_mode('rsi14')
                bars=[{'time':300*i,'open':100+i*.3,'high':101+i*.3,'low':99+i*.3,
                       'close':100.5+i*.3,'tick_volume':10+i} for i in range(80)]
                chart.set_data(bars)
                window.navigate(3);self.app.processEvents()
                self.assertFalse(chart.grab().isNull())
                self.assertTrue(chart.plot.values.get('rsi14'))
                self.assertEqual(chart.plot.mode,'rsi14')
                self.assertFalse(any(b.text()=='LABORATORIO' for b in window.findChildren(__import__('PySide6.QtWidgets',fromlist=['QPushButton']).QPushButton)))
                self.assertEqual(len([w for w in self.app.topLevelWidgets() if w.isVisible()]),1)
            finally:
                window.controller.close();window.close();window.deleteLater();self.app.processEvents()

    def test_video_question_requires_sources_and_followup(self):
        from conversation_core import needs_research
        from assistant_akira import AkiraAssistant
        for question in ('que opinas de gta 6','dime de que trata','que sabes sobre esta serie'):
            self.assertTrue(needs_research(question),question)
            self.assertTrue(AkiraAssistant._should_research_fact(question),question)
        self.assertFalse(needs_research('hola, como estas'))

    def test_history_refuses_account_change(self):
        from integrated_research import history
        api=NS(symbol_info=lambda s:NS(visible=True),TIMEFRAME_M15=15,
               copy_rates_from_pos=lambda *a:[])
        with patch.object(api,'account_info',side_effect=[NS(login=1,server='A'),NS(login=2,server='A')],create=True):
            self.assertFalse(history(api,'BTCUSDm','M15',10000)['ok'])

    def test_numbered_title_and_followup_do_not_pick_another_game(self):
        from web_facts import _matches_requested_publisher,public_subject
        self.assertEqual(public_subject('que opinas de gta6 dime de que trata'),'gta 6')
        self.assertFalse(_matches_requested_publisher('gta 6',{'title':'Grand Theft Auto V',
            'url':'https://www.rockstargames.com/gta-v','text':'Grand Theft Auto V'}))
        self.assertTrue(_matches_requested_publisher('gta 6',{'title':'Grand Theft Auto VI',
            'url':'https://www.rockstargames.com/VI','text':'Grand Theft Auto VI'}))
