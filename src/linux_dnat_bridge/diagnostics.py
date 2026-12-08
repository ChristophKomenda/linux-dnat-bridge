"""Bounded, read-only connectivity probes and local history."""
from contextlib import closing
import argparse
import json
import socket
import sqlite3
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from .config import ConfigError, load_config

@dataclass(frozen=True)
class Observation:
    name: str
    address: str
    port: int
    status: str
    latency_ms: float | None


def probe(name, address, port, timeout=3.0):
    start = time.monotonic()
    try:
        with socket.create_connection((address, port), timeout=timeout):
            return Observation(name, address, port, 'reachable', round((time.monotonic()-start)*1000, 2))
    except TimeoutError:
        status = 'timeout'
    except ConnectionRefusedError:
        status = 'refused'
    except OSError:
        status = 'network_error'
    return Observation(name, address, port, status, None)


def diagnose(config, probe_fn=probe):
    results = []
    for rule in config.redirects:
        if not rule.enabled:
            continue
        if rule.protocol != 'tcp':
            results.append({'name': rule.name, 'status': 'unsupported_udp'})
            continue
        direct = probe_fn(rule.name, rule.destination, rule.port)
        alias = probe_fn(rule.name, rule.source, rule.port)
        if direct.status == alias.status == 'reachable':
            status = 'both_reachable'
        elif direct.status == 'reachable':
            status = 'alias_unreachable'
        elif alias.status == 'reachable':
            status = 'direct_unreachable'
        else:
            status = 'both_unreachable'
        results.append({'name': rule.name, 'status': status, 'direct': asdict(direct), 'alias': asdict(alias)})
    return {'schema_version': 1, 'observed_at': time.time(), 'redirects': results,
            'limitations': ['TCP reachability does not establish device identity or NAT rule ownership.', 'UDP health is not inferred from TCP.', 'Root cause is not confirmed.']}


def store(path, report):
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS observations (observed_at REAL NOT NULL, name TEXT NOT NULL, status TEXT NOT NULL, PRIMARY KEY(observed_at,name))')
        db.executemany('INSERT OR REPLACE INTO observations VALUES (?,?,?)', [(report['observed_at'], r['name'], r['status']) for r in report['redirects']])
        db.execute('DELETE FROM observations WHERE observed_at < ?', (report['observed_at']-30*86400,))


def metrics(report):
    lines = ['# TYPE linux_dnat_bridge_tcp_reachable gauge']
    for r in report['redirects']:
        for side in ('direct', 'alias'):
            if side in r:
                value = int(r[side]['status'] == 'reachable')
                lines.append(f'linux_dnat_bridge_tcp_reachable{{redirect="{r["name"]}",endpoint="{side}"}} {value}')
    return '\n'.join(lines)+'\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--history', type=Path)
    parser.add_argument('--format', choices=('json','prometheus'), default='json')
    args = parser.parse_args(argv)
    try:
        report = diagnose(load_config(args.config))
        if args.history is not None:
            store(args.history, report)
    except (ConfigError, sqlite3.Error, OSError) as exc:
        parser.exit(2, f'Diagnostics error: {exc}\n')
    print(metrics(report) if args.format == 'prometheus' else json.dumps(report, indent=2), end='\n' if args.format == 'json' else '')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
