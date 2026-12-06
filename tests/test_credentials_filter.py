import unittest,os
from akira.credentials import transform
from akira.performance import filter_report
class CredentialFilter(unittest.TestCase):
    @unittest.skipUnless(os.name=="nt","DPAPI Windows")
    def test_dpapi(self):
        source=b"synthetic-test-not-a-secret"
        encoded=transform(source,True);self.assertNotEqual(encoded,source);self.assertEqual(transform(encoded,False),source)
    def test_filter(self):
        row=dict(symbol="BTCUSDm",time=1,ticket=1,profit=3,commission=-1,swap=0,fee=0,net=2)
        result=filter_report({"rows":[row],"other_cash_flows":[],"note":"test"},"XAUUSDm")
        self.assertEqual(result["summary"]["net"],0)
