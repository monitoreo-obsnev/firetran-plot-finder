"""
launcher.py: opens MonitorEO4Restoration in its own window.

Same design as the Borreguiles app (borreguil-detector, branch pywebview): the
Streamlit server runs in another process (this same program with --server), because
pywebview and Streamlit both want the main thread; the window (pywebview: Edge
WebView2 on Windows, WebKit on Mac, Qt or GTK on Linux) shows it, and closing the
window stops the server. If the window cannot be opened, the app opens in the
web browser instead.

Self-update from GitHub (actualizador.py in Borreguiles) comes with the installer.

Run:  python launcher.py
Options:
  --browser       open the app in the web browser instead of its window.
  --server        (internal) only the Streamlit server; the window starts it.
  --test-window   open the window, check the app shows in it, close it (exit code).
  --selftest      check that nothing is missing (modules, data, the app runs) and exit.
"""
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from firetran.storage import data_dir  # noqa: E402

TITLE = 'MonitorEO4Restoration'
APP_MARKER = 'MonitorEO4Restoration'   # text app.py writes; --test-window looks for it

_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>{title}</title><style>
html,body{{height:100%;margin:0}}
body{{display:flex;align-items:center;justify-content:center;background:#F7F5F3;
color:#231F20;font-family:"Source Sans 3","Segoe UI",system-ui,sans-serif}}
.box{{max-width:34em;padding:2em;text-align:center}}
h1{{color:#231F20;font-family:"Source Serif 4",Georgia,serif;font-weight:500;font-size:1.9em;margin:0 0 .4em}} p{{line-height:1.5;margin:.4em 0}}
.spin{{width:2.2em;height:2.2em;margin:1.4em auto 0;border-radius:50%;
border:.3em solid #F7E4E5;border-top-color:#CB2A31;animation:s 1s linear infinite}}
@keyframes s{{to{{transform:rotate(360deg)}}}}
</style></head><body><div class="box">{body}</div></body></html>"""

LOADING = _PAGE.format(
    title=TITLE,
    body='<h1>MonitorEO4Restoration</h1><p>Paired post-fire plots by habitat type and '
         'burn severity</p><p>Opening the app…</p><div class="spin"></div>')

NOT_STARTED = _PAGE.format(
    title=TITLE,
    body='<h1>The app could not start</h1><p>The reason is in the console window.</p>'
         '<p>Close this window and open the program again.</p>')


def free_port(preferred: int = 8511) -> int:
    for port in range(preferred, preferred + 5):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(('127.0.0.1', port)) != 0:
                return port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return int(s.getsockname()[1])


def start_server_process(port: int):
    cmd = [sys.executable] + ([] if getattr(sys, 'frozen', False) else [__file__])
    return subprocess.Popen(cmd + ['--server'],
                            env=dict(os.environ, FIRETRAN_PORT=str(port)))


def wait_server(port: int, child, timeout: float = 180.0) -> bool:
    url = f'http://localhost:{port}/_stcore/health'
    end = time.time() + timeout
    while time.time() < end:
        if child is not None and child.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.4)
    return False


def stop(child):
    if child is None or child.poll() is not None:
        return
    child.terminate()
    try:
        child.wait(timeout=10)
    except Exception:
        child.kill()


def open_window(url: str, port: int, test: bool = False):
    """Returns 'closed' | 'no_window' (with the server process, if started) |
    with test: 'ok' | 'not_started' | 'not_shown'."""
    try:
        import webview
    except Exception as exc:                     # noqa: BLE001
        print(f'  (no window: {type(exc).__name__}: {exc})', flush=True)
        return 'no_window', None

    child = start_server_process(port)
    result = {'state': 'closed'}

    def load(win):
        if not wait_server(port, child):
            result['state'] = 'not_started'
            win.load_html(NOT_STARTED)
            if test:
                win.destroy()
            return
        win.load_url(url)
        if not test:
            return
        result['state'] = 'not_shown'
        end = time.time() + 120
        while time.time() < end:
            time.sleep(2)
            try:
                text = win.evaluate_js('document.body ? document.body.innerText : ""') or ''
            except Exception:                    # noqa: BLE001
                text = ''
            if APP_MARKER in text:
                result['state'] = 'ok'
                break
        win.destroy()

    webview.settings['ALLOW_DOWNLOADS'] = True
    webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER'] = True
    win = webview.create_window(TITLE, html=LOADING, width=1400, height=900,
                                min_size=(900, 600), maximized=not test, text_select=True)
    try:
        webview.start(load, (win,), private_mode=False,
                      storage_path=str(data_dir() / '.window'))
    except KeyboardInterrupt:
        pass
    except Exception as exc:                     # noqa: BLE001
        print(f'  (the window could not open: {type(exc).__name__}: {exc})', flush=True)
        return 'no_window', child
    stop(child)
    return result['state'], None


def run_streamlit(app_path: Path, port: int):
    flags = {
        'global_developmentMode': False,
        'server_address': 'localhost',
        'server_port': port,
        'server_headless': True,
        'server_fileWatcherType': 'none',
        'server_maxUploadSize': 200,
        'browser_gatherUsageStats': False,
        'client_toolbarMode': 'viewer',      # no "Deploy" button or developer menu
        # Universidad de Granada identity (firetran/ui.py)
        'theme_primaryColor': '#CB2A31',
        'theme_backgroundColor': '#F7F5F3',
        'theme_secondaryBackgroundColor': '#FFFFFF',
        'theme_textColor': '#231F20',
        'theme_borderColor': '#DDD7D3',
        'theme_showWidgetBorder': True,
        'theme_baseRadius': '0.375rem',
        'theme_buttonRadius': '0.375rem',
        'theme_linkColor': '#CB2A31',
        'theme_showSidebarBorder': False,
        'theme_dataframeHeaderBackgroundColor': '#F7F5F3',
        'theme_dataframeBorderColor': '#E4DFDC',
        # light sidebar with the six steps (same as .streamlit/config.toml and ui.LOOKS['light'])
        'theme_sidebar_backgroundColor': '#FFFFFF',
        'theme_sidebar_secondaryBackgroundColor': '#F7F5F3',
        'theme_sidebar_textColor': '#231F20',
        'theme_sidebar_borderColor': '#E4DFDC',
        'theme_sidebar_primaryColor': '#CB2A31',
    }
    from streamlit import config as st_config
    from streamlit.web import bootstrap
    st_config._main_script_path = str(app_path)
    bootstrap.load_config_options(flag_options=flags)
    try:
        bootstrap.run(str(app_path), is_hello=False, args=[], flag_options=flags)
    except KeyboardInterrupt:
        print('\nClosing…')


def main():
    if '--selftest' in sys.argv:
        from firetran import selftest
        sys.exit(1 if selftest.run() else 0)

    app_path = HERE / 'app.py'
    out = data_dir()
    os.environ['FIRETRAN_DATA_DIR'] = str(out)

    server = '--server' in sys.argv
    port = int(os.environ['FIRETRAN_PORT']) if server and os.environ.get('FIRETRAN_PORT') \
        else free_port()
    url = f'http://localhost:{port}'
    if server:
        run_streamlit(app_path, port)
        return

    test = '--test-window' in sys.argv
    with_window = test or '--browser' not in sys.argv
    print('=' * 60)
    from firetran import __date__, __version__
    print(f'  {TITLE} {__version__} ({__date__})')
    print(f'  Your fires and plots: {out}')
    print('  Keep this console open while you use the program.')
    print('=' * 60, flush=True)

    if with_window:
        state, child = open_window(url, port, test=test)
        if test:
            print(f'  Window test: {state}', flush=True)
            sys.exit(0 if state == 'ok' else 1)
        if state != 'no_window':
            return
        print('  Opening the web browser instead:', url, flush=True)
        if child is not None:
            threading.Thread(target=lambda: wait_server(port, child) and webbrowser.open(url),
                             daemon=True).start()
            try:
                child.wait()
            except KeyboardInterrupt:
                stop(child)
            return

    threading.Thread(target=lambda: wait_server(port, None) and webbrowser.open(url),
                     daemon=True).start()
    run_streamlit(app_path, port)


if __name__ == '__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    main()
