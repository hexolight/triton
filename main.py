"""Entry point for Triton.

    Triton.exe                  the main window
    Triton.exe --quick [files]  the small quick-convert window (right-click menu)
    Triton.exe --agent          the background tray/hotkey process
    Triton.exe --selftest DIR   headless end-to-end check of the engines
"""

import sys

from app.utils.tcl_fix import fix_tcl_tk_env

fix_tcl_tk_env()

_argv = sys.argv[1:]

if "--selftest" in _argv:
    # headless end-to-end check of the engines; see app/selftest.py
    from app.selftest import run as _selftest

    sys.exit(_selftest(_argv[_argv.index("--selftest") + 1]))

if sys.platform == "win32" and "--agent" in _argv:
    from app.shell.agent import run as _run_agent

    sys.exit(_run_agent())

if sys.platform == "win32" and "--quick" in _argv:
    # nothing from the UI is imported until it is known that no agent is
    # running: handing the paths over is the common case and should be cheap
    from app.shell import explorer as _explorer, ipc as _ipc

    _paths = [a for a in _argv[_argv.index("--quick") + 1:] if not a.startswith("--")]
    _paths = _explorer.expand_selection(_paths)
    if not _ipc.send("open", paths=_paths):
        from app.ui.quick_window import run as _run_quick

        _run_quick(_paths)
    sys.exit(0)

from app.ui.main_window import run  # noqa: E402  (must follow the env fix above)

if __name__ == "__main__":
    run()
