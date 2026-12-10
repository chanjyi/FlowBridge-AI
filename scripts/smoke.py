"""Start a loopback-only app, check health and bundled maps, then terminate our child."""
import os
import socket
import subprocess
import sys
import time
import urllib.request

with socket.socket() as sock:
    sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
env=os.environ.copy(); env.setdefault('OMP_NUM_THREADS','2')
proc=subprocess.Popen([sys.executable,'-m','streamlit','run','app.py','--server.headless=true',
                       '--server.address=127.0.0.1',f'--server.port={port}'],env=env,
                       stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
try:
    for _ in range(60):
        if proc.poll() is not None: raise RuntimeError(proc.stdout.read().decode(errors='replace'))
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/_stcore/health',timeout=2) as r:
                if r.read()==b'ok': break
        except OSError: time.sleep(.5)
    else: raise RuntimeError('Health endpoint did not become ready')
    with urllib.request.urlopen(f'http://127.0.0.1:{port}/app/static/world_110m.json',timeout=5) as r:
        assert r.status==200 and b'Topology' in r.read()
    print('PASS: loopback health and local map asset. Browser rendering is tested separately.')
finally:
    proc.terminate()
    try: proc.wait(timeout=10)
    except subprocess.TimeoutExpired: proc.kill(); proc.wait()
