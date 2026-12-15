""" Module for show the viewer window """
import os
import shutil
import subprocess
import tempfile
import tkinter as tk
from dataclasses import dataclass
from functools import partial
from tkinter import messagebox as tkmessagebox

import simimg.utils.imageops as IO
import simimg.utils.pillowplus as PP

_HAS_JPEGTRAN = shutil.which("jpegtran") is not None
# (rotate_clockwise, rotate_counter_clockwise) -> clockwise angle for jpegtran
_JPEGTRAN_ANGLES = {(True, False): "90", (False, True): "270", (True, True): "180"}
# the wheel steps through these magnifications
_ZOOM_FACTORS = {1: 2, 2: 3, 3: 4, 4: 10, 5: 20, 6: 100}
_RESIZE_DELAY_MS = 100


@dataclass
class ShownImage:
    "An image as it was prepared for the canvas"
    photo: tk.PhotoImage
    width: int
    height: int
    # the size of the canvas that the image was fitted to
    target_width: int
    target_height: int
    ops: dict


class Viewer(tk.Toplevel):
    "A viewer window to display the selected pictures"

    def __init__(self, records=None, controller=None):
        super().__init__()

        self._records = list(records)
        self._index = 0
        self._ctrl = controller

        self.geometry(self._ctrl.cfg.get("viewergeometry"))
        self.protocol("WM_DELETE_WINDOW", self._exit_viewer)

        # per checksum: the operations that are on and the prepared image
        self._ops = {}
        self._shown = {}
        # the full size image with the operations of the image that is shown
        self._full_image = None
        self._zoom_level = 0
        self._zoom_img = None
        self._zoom_img_id = None
        self._resize_job = None

        self._key_dict = {
            "space": self._show_next,
            "n": self._show_next,
            "Right": self._show_next,
            "p": self._show_previous,
            "Left": self._show_previous,
            "d": self._delete_file,
            "Delete": self._delete_file,
            "h": self._show_help,
            "m": self._move_file,
            "c": partial(self._toggle_image_op, "contrast"),
            "e": partial(self._toggle_image_op, "equalize"),
            "f": partial(self._toggle_image_op, "flip"),
            "g": partial(self._toggle_image_op, "grayscale"),
            "r": partial(self._toggle_image_op, "rotate_clockwise"),
            "l": partial(self._toggle_image_op, "rotate_counter_clockwise"),
            "b": partial(self._toggle_image_op, "brighten"),
            "F1": self._show_help,
            "q": self._exit_viewer,
            "Escape": self._exit_viewer
            }
        if _HAS_JPEGTRAN:
            self._key_dict["S"] = self._persist_rotation
        for i in range(1, self._ctrl.cfg.get("numfolders")+1):
            self._key_dict.update({str(i): lambda idx=i: self._move_file(index=idx)})
        self.bind("<Key>", self._key)

        self._canvas = tk.Canvas(self)
        self._canvas.pack(fill="both", expand=True)
        self._canvas.update_idletasks()
        self._canvas.bind("<Button-1>", self._click)
        self._canvas.bind("<Button-3>", self._click)
        self._canvas.bind("<Button-4>", self._change_zoom)
        self._canvas.bind("<Button-5>", self._change_zoom)
        self._canvas.bind("<MouseWheel>", self._change_zoom)
        self._canvas.bind("<Motion>", self._show_zoom)

        self.bind("<Configure>", self._on_configure)
        self._show_image()

    def destroy(self):
        if self._resize_job:
            self.after_cancel(self._resize_job)
            self._resize_job = None
        super().destroy()

    @property
    def _record(self):
        return self._records[self._index]

    def _ops_of(self, record):
        return self._ops.setdefault(record.checksum, {})

    def _prepare_image(self, record):
        "The image of the record fitted to the canvas, made again only when needed"
        max_w = self._canvas.winfo_width()
        max_h = self._canvas.winfo_height()
        ops = dict(self._ops_of(record))
        smart_zoom = self._ctrl.cfg.get("smartzoomtofit")

        shown = self._shown.get(record.checksum)
        if shown and shown.ops == ops:
            # if the canvas did not change, fine!
            if shown.target_width == max_w and shown.target_height == max_h:
                return shown
            # if the canvas did change, but the image is smaller than the old and
            # the new canvas no scaling was done and should be done, fine!
            if (
                    not smart_zoom
                    and shown.width <= min(max_w, shown.target_width)
                    and shown.height <= min(max_h, shown.target_height)
            ):
                return shown

        img = IO.apply_ops(PP.image_open(record.path), ops)
        self._full_image = img
        width, height = img.size
        # scale down if too large
        # scale up if smartzoomtofit and smaller than the window but not too small
        if (
                (width > max_w or height > max_h)
                or (smart_zoom and width > 0.3 * max_w and height > 0.3 * max_h)
        ):
            img = PP.image_resize_to_fit(img, max_w, max_h)
        shown = ShownImage(PP.tk_photo_image(img), width, height, max_w, max_h, ops)
        self._shown[record.checksum] = shown
        return shown

    def _show_image(self, *args):
        self._canvas.delete("all")
        self._full_image = None
        self._zoom_level = 0
        shown = self._prepare_image(self._record)
        self._canvas.create_image(
            self._canvas.winfo_width()/2,
            self._canvas.winfo_height()/2,
            anchor="center",
            image=shown.photo,
        )
        self._show_status("Press F1 for Help")

    def _show_status(self, message):
        self.title(f"Similar Image Viewer: {self._record.path} --- {message}")

    def _on_configure(self, event):
        "Show the image again once the window stopped changing size"
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(_RESIZE_DELAY_MS, self._show_image)

    # clicks
    def _click(self, event):
        if event.num == 1:
            self._show_next()
        else:
            self._show_previous()

    # keys
    def _key(self, event):
        if event.keysym not in self._key_dict:
            return
        self._key_dict[event.keysym]()

    def _step(self, step):
        self._index = (self._index + step) % len(self._records)
        self._show_image()

    def _show_next(self):
        self._step(1)

    def _show_previous(self):
        self._step(-1)

    def _forget_current_record(self):
        "Stop showing the record whose files are all gone"
        record = self._records.pop(self._index)
        self._shown.pop(record.checksum, None)
        self._ops.pop(record.checksum, None)
        if not self._records:
            self.destroy()
            return
        self._step(0)

    def _after_files_removed(self, record):
        if record.paths:
            self._show_image()
        else:
            self._forget_current_record()

    def _delete_file(self):
        record = self._record
        if self._ctrl.delete_records([record], owner=self):
            self._after_files_removed(record)

    def _move_file(self, **kwargs):
        record = self._record
        if self._ctrl.move_records([record], **kwargs):
            self._after_files_removed(record)

    def _toggle_image_op(self, name):
        ops = self._ops_of(self._record)
        ops[name] = not ops.get(name, False)
        self._show_image()

    def _persist_rotation(self):
        "Save the rotation shown in the viewer into the file without recompressing it"
        ops = self._ops_of(self._record)
        rotation = (
            ops.get("rotate_clockwise", False),
            ops.get("rotate_counter_clockwise", False),
        )
        file = self._record.path
        if rotation not in _JPEGTRAN_ANGLES:
            self._show_status("No rotation to save")
            return

        # work on a copy so that a failure cannot corrupt the original
        file_descriptor, tmp_file = tempfile.mkstemp(suffix=".jpg", dir=os.path.dirname(file))
        os.close(file_descriptor)
        try:
            result = subprocess.run(
                ["jpegtran", "-rotate", _JPEGTRAN_ANGLES[rotation], "-copy", "all",
                 "-outfile", tmp_file, file],
                capture_output=True, timeout=10, check=False
            )
            if result.returncode != 0:
                self._show_status("jpegtran failed (not a JPEG?)")
                return
            shutil.copymode(file, tmp_file)
            os.replace(tmp_file, file)
        except (OSError, subprocess.TimeoutExpired):
            self._show_status("Failed to run jpegtran")
            return
        finally:
            if os.path.exists(tmp_file):
                os.unlink(tmp_file)

        ops["rotate_clockwise"] = False
        ops["rotate_counter_clockwise"] = False
        self._shown.pop(self._record.checksum, None)
        self._show_image()
        self._show_status("Rotation saved")

    def _change_zoom(self, event):
        if (event.delta > 0 or event.num == 4):
            if self._zoom_level < len(_ZOOM_FACTORS):
                self._zoom_level += 1
        elif (event.delta < 0 or event.num == 5):
            if self._zoom_level > 0:
                self._zoom_level -= 1
        self._show_zoom(event)

    def _show_zoom(self, event):
        # remove the old zoom
        if self._zoom_img_id:
            self._canvas.delete(self._zoom_img_id)

        # if no zoom requested return
        if not self._zoom_level:
            return

        record = self._record
        shown = self._shown[record.checksum]
        if self._full_image is None:
            self._full_image = IO.apply_ops(PP.image_open(record.path), shown.ops)

        box, zoom_size = IO.zoom_box(
            event.x,
            event.y,
            (shown.target_width, shown.target_height),
            (shown.photo.width(), shown.photo.height()),
            (shown.width, shown.height),
            _ZOOM_FACTORS[self._zoom_level],
        )
        # take ROI of the original image and scale it
        self._zoom_img = PP.tk_photo_image(
            PP.image_resize(self._full_image.crop(box), zoom_size, zoom_size)
        )
        self._zoom_img_id = self._canvas.create_image(
            event.x,
            event.y,
            anchor="center",
            image=self._zoom_img
        )

    def _show_help(self):
        save_rotation_help = (
            "S: save the rotation losslessly via jpegtran (JPEG only)\n"
            if _HAS_JPEGTRAN else ""
        )
        msg = f"""
SiMilar ImaGe viewer:

This windows show the selected images to be able to compare them.
The mouse allow to browse though the images:
Left button: forward
Right button: backward
The scrollwheel allow to zoom on part of the image

The following keys are defined:
i, F1: show this help
n, Right, Spacebar: show the next image
p, Left: show the previous images
d, Delete: delete the file from your hard disk!
f: flip the image horizontally
c: toggle automatically adjusting the contrast
e: toggle equalizing the image
g: toggle converting the image to grayscale
r: toggle rotating the image to the right (clockwise)
l: toggle rotating the image to the left (anti-clockwise)
b: toggle brightening the image by 20%
{save_rotation_help}m: move the file to the folder set in the main window
<n>: move the file to the folder #n move panel of the main window
q, Escape: quit the viewer
"""
        tkmessagebox.showinfo("Information", msg, parent=self)

    def _exit_viewer(self):
        self._ctrl.cfg.set("viewergeometry", self.geometry())
        self.destroy()
