import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from datetime import datetime,timezone
from akira.performance import day_window, daily_report, report


class CalendarProfit(unittest.TestCase):
    def test_guatemala_day_differs_from_utc_day(self):
        now=datetime(2026,12,8,2,tzinfo=timezone.utc)
        start,end=day_window("America/Guatemala",now)
        self.assertEqual(start,datetime(2026,12,7,6,tzinfo=timezone.utc))
        self.assertEqual(end,now)

    def test_dst_25_hour_day_uses_midnight_not_last_24_hours(self):
        start,end=day_window("America/New_York",datetime(2026,11,2,4,30,tzinfo=timezone.utc))
        self.assertEqual((end-start).total_seconds(),24.5*3600)

    def test_naive_time_rejected(self):
        with self.assertRaises(ValueError):day_window("UTC",datetime(2026,12,8))

    def fake_api(self,accounts):
        self.queries=[];self.closed=[]
        rows=[SimpleNamespace(time=t,ticket=i,symbol="BTCUSDm",position_id=i,type=0,entry=1,volume=.01,profit=profit,commission=-.1,swap=0,fee=0) for i,(t,profit) in enumerate(((100,1),(200,2),(300,3)))]
        def history(start,end):self.queries.append((start,end));return rows
        return SimpleNamespace(ACCOUNT_TRADE_MODE_DEMO=0,ACCOUNT_TRADE_MODE_REAL=2,DEAL_TYPE_BUY=0,DEAL_TYPE_SELL=1,account_info=lambda:next(accounts),history_deals_get=history,shutdown=lambda:self.closed.append(True))

    def test_report_filters_bounds_and_confirms_account_after_read(self):
        account=SimpleNamespace(login=1,server="demo",trade_mode=0,currency="USD")
        api=self.fake_api(iter([account,account]))
        start=datetime.fromtimestamp(200,timezone.utc);end=datetime.fromtimestamp(250,timezone.utc)
        with patch.dict(sys.modules,{"MetaTrader5":api}),patch("akira.performance.initialize",return_value=True):
            data=report(1,(1,"demo","DEMO"),start=start,end=end)
        self.assertEqual(data["summary"]["deals"],1)
        self.assertAlmostEqual(data["summary"]["net"],1.9)
        self.assertEqual(self.closed,[True])

    def test_account_switch_discards_report(self):
        a=SimpleNamespace(login=1,server="demo",trade_mode=0,currency="USD")
        b=SimpleNamespace(login=2,server="demo",trade_mode=0,currency="USD")
        api=self.fake_api(iter([a,b]))
        with patch.dict(sys.modules,{"MetaTrader5":api}),patch("akira.performance.initialize",return_value=True):
            with self.assertRaises(RuntimeError):report(1,(1,"demo","DEMO"))
        self.assertEqual(self.closed,[True])
