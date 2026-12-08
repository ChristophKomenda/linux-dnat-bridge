from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from linux_dnat_bridge.config import parse_config
from linux_dnat_bridge.diagnostics import Observation, diagnose, metrics, probe, store

class DiagnosticsTests(unittest.TestCase):
    def config(self, protocol='tcp', enabled=True):
        return parse_config({'schema_version':1,'redirects':[{'name':'device','source':'192.168.10.30','destination':'192.168.20.24','port':80,'protocol':protocol,'enabled':enabled}]})

    def test_classification(self):
        for direct, alias, expected in [('reachable','reachable','both_reachable'),('reachable','timeout','alias_unreachable'),('timeout','reachable','direct_unreachable'),('timeout','refused','both_unreachable')]:
            with self.subTest(expected=expected):
                def fake(name, address, port):
                    return Observation(name,address,port,direct if address.endswith('.24') else alias,None)
                report=diagnose(self.config(),fake)
                self.assertEqual(report['redirects'][0]['status'],expected)
                self.assertIn('linux_dnat_bridge_tcp_reachable',metrics(report))
    def test_udp(self):
        self.assertEqual(diagnose(self.config('udp'))['redirects'][0]['status'],'unsupported_udp')
    def test_disabled(self):
        self.assertEqual(diagnose(self.config(enabled=False))['redirects'],[])
    def test_history(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'history.db'
            report={'observed_at':100,'redirects':[{'name':'device','status':'both_unreachable'}]}
            store(path,report)
            store(path,report)
            with closing(sqlite3.connect(path)) as db, db:
                self.assertEqual(db.execute('SELECT count(*) FROM observations').fetchone()[0],1)
    def test_probe_errors(self):
        for error,status in [(TimeoutError(),'timeout'),(ConnectionRefusedError(),'refused'),(OSError(),'network_error')]:
            with patch('socket.create_connection',side_effect=error):
                self.assertEqual(probe('device','192.168.10.30',80).status,status)
