import tkinter as tk
from tkinter import ttk

# ************************
# Scrollable Frame Class
# ************************


class ScrollFrame(ttk.Frame):
    """ Frame with two scrollbars
    to be able to view content bigger than the window. """

    def __init__(self, parent):
        super().__init__(parent)

        self.canvas = tk.Canvas(self)
        self.view_port = ttk.Frame(self.canvas)
        self.hsb = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)

        self.canvas.configure(xscrollcommand=self.hsb.set)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas_window = self.canvas.create_window(
            (0, 0),
            window=self.view_port,
            anchor="nw",
            tags="self.viewPort"
        )
        self.view_port.bind("<Configure>", self._frame_configure)
        parent.bind("<MouseWheel>", self._mouse_scroll)
        parent.bind("<Button-4>", self._mouse_scroll)
        parent.bind("<Button-5>", self._mouse_scroll)
        self.hsb.pack(side="bottom", fill="x")
        self.vsb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

    def _frame_configure(self, _):
        """Reset the scroll region to encompass the inner frame"""
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _mouse_scroll(self, event):
        if event.delta:
            self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")
            return
        if event.num == 5:
            move = 1
        else:
            move = -1
        self.canvas.yview_scroll(move, "units")
