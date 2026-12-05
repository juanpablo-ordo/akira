import copy
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from subprocess import CompletedProcess
from unittest.mock import Mock

from akira_model_runtime import _model_gpu
from chart_evidence import liquidation_events, chart_marks, indicator_history
from engine import Engine
from settings import DEFAULT
from settings_effects import validate_form
from runner import impulse_side

class Tester052(unittest.TestCase):
    def test_small_gpu_with_1600_mib_can_share_weights(self):
        def probe(command, **kwargs):
            data='NVIDIA GTX 1650, 1600' if command[0]=='nvidia-smi' else ' Vulkan0: NVIDIA GTX 1650 (4096 MiB, 3000 MiB free)'
            return CompletedProcess(command,0,data,'')
        self.assertIsNotNone(_model_gpu(Path('llama-server.exe'),run=probe)['fit_target_mib'])

    def test_bad_protection_rejected_and_rr_can_be_lowered(self):
        cfg=copy.deepcopy(DEFAULT)
        cfg['strategy']['min_rr_pending']=1.5
        self.assertEqual(validate_form(cfg)['strategy']['min_rr_pending'],1.5)
        cfg['management']['trail_atr']=100
        with self.assertRaises(ValueError):validate_form(cfg)

    def test_liquidations_stay_with_the_right_venue_and_candle(self):
        row={'T':1000200,'p':'100','v':'2','s':'BTCUSDT','S':'Buy'}
        events=liquidation_events({'topic':'allLiquidation.BTCUSDT','data':[row,{**row,'p':'nan'},{**row,'s':'ETHUSDT'}]},1001)
        self.assertEqual(chart_marks(events,[{'time':960},{'time':1020}],60),((0,100.,2.,'Buy'),))

    def test_closed_bar_history_is_causal(self):
        rows=[dict(time=60*i,open=100+i,high=102+i,low=99+i,close=101+i,volume=100) for i in range(66)]
        self.assertEqual(indicator_history('M1',rows)[60*63],indicator_history('M1',rows[:64])[60*63])

    def test_both_directions_require_fresh_frames(self):
        for side in (1,-1):
            bars=[NS(time=900*i,open=100,close=100,high=101,low=99) for i in range(7)]
            bars[-1].close=100+side*2
            frames={'M15':NS(bars=bars,trend=side,atr=1,volume_ratio=2),'H1':NS(bars=[NS(time=0)],trend=side)}
            self.assertEqual(impulse_side(frames,6300),side)
            self.assertEqual(impulse_side(frames,9000),0)

    def test_ai_outage_retires_only_owned_unreviewed_ticket(self):
        e=Engine.__new__(Engine)
        e.cfg={'execution':{'orphan_review_minutes':2},'mode':'trade'}
        e.paused=False
        e.planner=NS(research_context={'sources':{'pending_ai':{'error':'timeout'}}})
        e.g=Mock()
        e.g.journal.data={'orders':{'2':{'plan':{'side':-1}}},'intents':{}}
        e.g.owned_order.side_effect=lambda o:o.ticket==2
        orders=[NS(ticket=t,symbol='BTCUSDm',time_setup=0) for t in (1,2)]
        snap=NS(orders=orders)
        e.retire_unreviewed(snap,1000)
        e.g.cancel.assert_not_called()
        e.retire_unreviewed(snap,1121)
        self.assertIs(e.g.cancel.call_args.args[0],orders[1])
