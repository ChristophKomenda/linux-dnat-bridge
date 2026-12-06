import unittest
from linux_dnat_bridge.config import parse_config
from linux_dnat_bridge.runtime import batch, inspect, OWNER, RuntimeErrorSafe
class RuntimeTests(unittest.TestCase):
    def config(self,backend='nftables'):
        return parse_config({'schema_version':1,'backend':backend,'redirects':[{'name':'test','source':'10.9.0.30','destination':'10.9.0.2','port':8080}]})
    def test_batch(self):
        self.assertIn('dnat to 10.9.0.2',batch(self.config(),False))
    def test_remove(self):
        self.assertEqual(batch(self.config(),True,True),'delete table ip linux_dnat_bridge\n')
    def test_backend(self):
        with self.assertRaises(RuntimeErrorSafe): batch(self.config('iptables'),False)
    def test_foreign(self):
        with self.assertRaises(RuntimeErrorSafe): inspect([{'table':{'family':'ip','name':'linux_dnat_bridge'}}])
    def test_foreign_hook(self):
        with self.assertRaises(RuntimeErrorSafe): inspect([{'chain':{'family':'inet','hook':'output','type':'nat'}}])
    def test_empty(self):
        self.assertFalse(inspect([]))
