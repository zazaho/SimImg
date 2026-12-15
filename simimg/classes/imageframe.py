""" class related to the display of one thumbnail """
import tkinter as tk
from tkinter import ttk


class ImageFrame(ttk.Frame):
    " A frame that holds one image thumbnail with its buttons"

    def __init__(self, parent, grid):
        super().__init__(parent)

        self.checksum = None
        self.selected = False
        self.x = None
        self.y = None

        self._grid = grid
        self._shown = None
        self._photo = None
        self._text = None
        self._backtext = None

        self._thumb_canvas = tk.Canvas(self)
        self._def_bg_clr = self._thumb_canvas.cget("background")
        self._sel_bg_clr = "blue"
        self._thumb_canvas.bind("<Button-1>", self._click)
        self._thumb_canvas.pack(side="top")

        self._hide_button = self._make_button("Hide", grid.hide_checksums)
        self._move_button = self._make_button("Move", grid.move_checksums)
        self._delete_button = self._make_button("Delete", grid.delete_checksums)

    def _make_button(self, text, action):
        return ttk.Button(
            self,
            text=text,
            command=lambda: action([self.checksum]),
            style="Thumb.TButton"
        )

    def show(self, record, photo, x, y):
        "Show this image at position x, y of the grid, not selected"
        self.x = x
        self.y = y
        self.checksum = record.checksum
        self.set_selected(False)
        self.grid(column=x, row=y)
        tsize = self._grid.cfg.get("thumbnailsize")
        # nothing to redraw if it shows the same already
        shown = (record.checksum, tuple(record.paths), id(photo), tsize)
        if shown != self._shown:
            self._create_thumb_content(record, photo, tsize)
            self._shown = shown
        self.show_optional_elements()

    def _create_thumb_content(self, record, photo, tsize):
        self._photo = photo
        self._thumb_canvas.delete("all")
        self._thumb_canvas.config(width=tsize, height=tsize)
        self._thumb_canvas.create_image(
            tsize/2,
            tsize/2,
            anchor="center",
            image=photo
        )
        self._text = self._thumb_canvas.create_text(
            tsize/2,
            tsize,
            anchor="s",
            text=record.file_name,
        )
        self._backtext = self._thumb_canvas.create_rectangle(
            self._thumb_canvas.bbox(self._text),
            fill=self._def_bg_clr,
            width=0,
        )
        self._thumb_canvas.tag_lower(self._backtext, self._text)
        # images that exist as several files have a green border
        self._thumb_canvas.config(
            highlightthickness=1,
            highlightbackground="green" if record.has_copies else self._def_bg_clr,
        )

    def show_optional_elements(self):
        state = "normal" if self._grid.cfg.get("filenameonthumbnail") else "hidden"
        self._thumb_canvas.itemconfigure(self._text, state=state)
        self._thumb_canvas.itemconfigure(self._backtext, state=state)

        buttons = (self._hide_button, self._move_button, self._delete_button)
        for button in buttons:
            if self._grid.cfg.get("showbuttons"):
                button.pack(side="left")
            else:
                button.pack_forget()

    def set_selected(self, value):
        self.selected = value
        self._thumb_canvas.config(bg=self._sel_bg_clr if value else self._def_bg_clr)

    def _click(self, event):
        self._grid.on_click(self, event)
