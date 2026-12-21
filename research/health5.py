"""Verify Streamlit startup locally and stop only our subprocess."""
import socket, subprocess, sys, time
from urllib.request import urlopen

if __name__ == '__main__':
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    proc=subprocess.Popen([sys.executable,'-m','streamlit','run','app.py',
        '--server.address=127.0.0.1','--server.headless=true',f'--server.port={port}'])
    try:
        for i in range(60):
            if proc.poll() is not None:
                raise RuntimeError('Streamlit exited')
            try:
                with urlopen(f'http://127.0.0.1:{port}/_stcore/health',timeout=2) as response:
                    if response.status==200 and response.read()==b'ok':
                        print('HTTP 200 ok')
                        break
            except OSError:
                pass
            time.sleep(.25)
        else:
            raise TimeoutError('Streamlit startup')
    finally:
        proc.terminate()
        proc.wait(timeout=15)
