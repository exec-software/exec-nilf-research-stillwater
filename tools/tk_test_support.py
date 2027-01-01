# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Share one Tk interpreter across the GUI tests in this process."""

import atexit
from functools import cache


@cache
def application():
    import tkinter as tk

    # Replacing a destroyed interpreter can crash Tk during the next focus change.
    app = tk.Tk()
    app.withdraw()
    atexit.register(app.destroy)
    return app
