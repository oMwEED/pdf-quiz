import socket
import subprocess
import sys
import time
from urllib.request import urlopen


def test_server_starts_and_stops():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    process = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py",
                                "--server.headless=true", "--server.address=127.0.0.1",
                                f"--server.port={port}", "--browser.gatherUsageStats=false"])
    try:
        for _ in range(100):
            assert process.poll() is None
            try:
                with urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=1) as response:
                    assert response.read() == b"ok"
                break
            except OSError:
                time.sleep(.15)
        else:
            raise AssertionError("啟動逾時")
    finally:
        process.terminate()
        process.wait(timeout=10)
