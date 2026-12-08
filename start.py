"""Start Synthesis Search on this computer and open it in the browser.

    python start.py            (Windows: double-click start.bat)

Nothing to install: only Python's own libraries are used. The page is reachable from this
computer only. Stop it with Ctrl+C or by closing the window.
"""
import sys
import threading
import webbrowser

MINIMUM = (3, 9)   # not tested below 3.13; this stops older versions with a plain message
PORTS = (8000, 8001, 8002, 8010)


def python_ok(version=None):
    return tuple((version or sys.version_info)[:2]) >= MINIMUM


def main():
    if not python_ok():
        print(f"Synthesis Search needs Python {MINIMUM[0]}.{MINIMUM[1]} or newer; this is "
              f"{sys.version_info[0]}.{sys.version_info[1]}. Get Python from python.org.")
        return 1
    from allsearch import web
    for port in PORTS:
        try:
            server = web.Server(port)
        except OSError:
            continue  # that port is taken (often Synthesis Search already running): try the next
        break
    else:
        print("None of the ports " + ", ".join(map(str, PORTS)) + " is free. Close the other "
              "Synthesis Search window, or run: python -m allsearch serve --port 8123")
        return 1
    address = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Synthesis Search is at {address}  (Ctrl+C stops it)", flush=True)
    threading.Timer(1.0, webbrowser.open, args=(address,)).start()
    with server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
