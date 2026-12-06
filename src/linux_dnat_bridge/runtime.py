"""Atomic native nftables runtime; never manages foreign rules."""
import argparse
import fcntl
import json
import os
import subprocess
import sys
from contextlib import contextmanager
from .config import ConfigError, load_config

TABLE = 'linux_dnat_bridge'
OWNER = 'linux-dnat-bridge:runtime-v1'
NFT = '/usr/sbin/nft'

class RuntimeErrorSafe(RuntimeError):
    pass

def run(args, data=None):
    result = subprocess.run([NFT, *args], input=data, text=True,
                            capture_output=True, timeout=20, check=False)
    if result.returncode:
        raise RuntimeErrorSafe(result.stderr.strip() or 'nft failed')
    return result.stdout

def document():
    return json.loads(run(['-j', 'list', 'ruleset']))['nftables']

def inspect(entries):
    owned = []
    for entry in entries:
        kind, obj = next(iter(entry.items()))
        if obj.get('family') == 'ip' and ((kind == 'table' and obj.get('name') == TABLE) or obj.get('table') == TABLE):
            owned.append((kind, obj))
        elif kind == 'chain' and obj.get('family') in ('ip','inet') and obj.get('hook') == 'output' and obj.get('type') == 'nat':
            raise RuntimeErrorSafe('Foreign OUTPUT NAT chain: refuse to mutate')
    if not owned:
        return False
    tables = [o for k,o in owned if k == 'table']
    chains = [o for k,o in owned if k == 'chain']
    if len(tables) != 1 or tables[0].get('comment') != OWNER:
        raise RuntimeErrorSafe('Reserved table is not owned')
    if len(chains) != 1 or any(chains[0].get(k) != v for k,v in {'name':'output','type':'nat','hook':'output','prio':-100,'policy':'accept'}.items()):
        raise RuntimeErrorSafe('Unexpected chain structure')
    for k,o in owned:
        if k not in ('table','chain','rule') or (k == 'rule' and (o.get('chain') != 'output' or not str(o.get('comment','')).startswith(OWNER+':'))):
            raise RuntimeErrorSafe('Unexpected object in reserved table')
    return True

def batch(config, exists, remove=False):
    if config.backend != 'nftables':
        raise RuntimeErrorSafe('Mutation requires explicit nftables backend')
    lines = [f'delete table ip {TABLE}'] if exists else []
    if not remove:
        lines += [f'create table ip {TABLE} {{ comment "{OWNER}"; }}',
                  f'add chain ip {TABLE} output {{ type nat hook output priority -100; policy accept; }}']
        for r in config.redirects:
            if r.enabled:
                lines.append(f'add rule ip {TABLE} output ip daddr {r.source} {r.protocol} dport {r.port} dnat to {r.destination} comment "{OWNER}:{r.name}"')
    return '\n'.join(lines)+'\n' if lines else ''

@contextmanager
def lock():
    fd = os.open('/run/lock/linux-dnat-bridge.lock', os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)

def apply(config, remove=False):
    if os.geteuid() != 0:
        raise RuntimeErrorSafe('Root required')
    with lock():
        exists = inspect(document())
        script = batch(config, exists, remove)
        if script:
            run(['-c','-f','-'], script)
            # Single netlink transaction: kernel rejects the entire batch on error.
            run(['-f','-'], script)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', required=True)
    p.add_argument('action', choices=('apply','remove','check'))
    p.add_argument('--execute', action='store_true')
    a=p.parse_args(argv)
    try:
        c=load_config(a.config)
        if a.action == 'check':
            print(batch(c, inspect(document())),end='')
        else:
            if not a.execute:
                raise RuntimeErrorSafe('Explicit --execute required')
            apply(c,a.action=='remove')
    except (ConfigError, RuntimeErrorSafe, OSError, ValueError, subprocess.SubprocessError) as e:
        print(str(e),file=sys.stderr); return 2
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
