"""Open the graphical interface in its own desktop window."""

import os
import sys

from modules.paths import get_custom_database_dir, get_user_data_dir, resource_path
from modules.version import __version__
from modules.webui.api import Api


ASSETS = ("modules", "webui", "assets")


def run_webview(analyze, initial_evtx=None):
    """Show the window. Returns False when pywebview is unavailable."""

    try:
        import webview
    except ImportError:
        return False

    # Let "add my own explanation" work when running from source too.
    if get_custom_database_dir() is None:
        os.environ["WINDOWS_EVENT_ANALYZER_DATABASE_DIR"] = str(
            get_user_data_dir() / "database"
        )

    api = Api(analyze, initial_evtx)
    index = resource_path(*ASSETS, "index.html")

    window = webview.create_window(
        f"Windows Event Analyzer {__version__}",
        url=str(index),
        js_api=api,
        width=1280,
        height=820,
        min_size=(960, 640),
    )
    api._set_window(window)
    webview.start(private_mode=False,
                  storage_path=str(get_user_data_dir() / "webview"))

    return True
