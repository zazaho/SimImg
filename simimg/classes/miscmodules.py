""" Some modules to be put in the left panel that are not related to image matching"""
import os
import tkinter as tk
from tkinter import ttk
from tkinter import filedialog as tkfiledialog

import simimg.classes.tooltip as TT
import simimg.classes.customscales as CS


class ThumbOptions(ttk.Frame):
    " A frame that holds some options for the thumbnail panels"

    def __init__(self, parent, controller=None):
        super().__init__(parent)
        self.config(borderwidth=1, relief="raised")

        # keep a handle of the controller object
        self._ctrl = controller

        label = ttk.Label(self, text="Output channel")
        label.pack(fill="x")
        self.channeltoshow = "Default"
        self._combo = ttk.Combobox(
            self,
            values=["Default", "Hue", "Saturation", "Value"],
            width=15,
        )
        self._combo.set(self.channeltoshow)
        self._combo.config(state="normal")
        self._combo.bind("<<ComboboxSelected>>", self._combo_changed)
        self._combo.pack()

        self.showfilename = tk.BooleanVar()
        self.showfilename.set(self._ctrl.cfg.get("filenameonthumbnail"))
        sfn = ttk.Checkbutton(
            self,
            text="Filenames",
            variable=self.showfilename,
            command=self._show_option_changed
        )
        sfn.pack(fill="x")
        msg = """Show the filename on each thumbnail."""
        TT.Tooltip(sfn, text=msg)

        self.showbuttons = tk.BooleanVar()
        self.showbuttons.set(self._ctrl.cfg.get("showbuttons"))
        shb = ttk.Checkbutton(
            self,
            text="Show buttons",
            variable=self.showbuttons,
            command=self._show_option_changed
        )
        shb.pack(fill="x")
        msg = "Show the individual Hide/Move/Delete buttons with each thumbnail"
        TT.Tooltip(shb, text=msg)

        label = ttk.Label(self, text="Thumbnail size")
        label.pack(fill="x")

        size_var = tk.IntVar()
        size_var.set(self._ctrl.cfg.get("thumbnailsize"))
        self._scale = CS.LabelScale(
            self,
            from_=50,
            to=250,
            resolution=10,
            takefocus=1,
            command=self._scale_changed,
            variable=size_var,
            orient="horizontal",
        )
        self._scale.bind("<Control-a>", self._do_select_all)
        self._scale.pack()

    def _combo_changed(self, *args):
        self._combo.focus_set()
        if self.channeltoshow != self._combo.get():
            self.channeltoshow = self._combo.get()
            self._ctrl.cfg.set("channeltoshow", self.channeltoshow)
            self._ctrl.on_thumb_params_changed()

    def _show_option_changed(self, *args):
        self._ctrl.cfg.set("showbuttons", self.showbuttons.get())
        self._ctrl.cfg.set("filenameonthumbnail", self.showfilename.get())
        self._ctrl.on_thumb_elements_changed()

    def _scale_changed(self, *args):
        self._ctrl.cfg.set("thumbnailsize", self._scale.get())
        self._scale.focus_set()
        self._ctrl.on_thumb_params_changed()

    def _do_select_all(self, *args):
        self._ctrl.toggle_select_all_thumbnails()
        return "break"

class BatchPanel(ttk.Frame):
    " A frame to step through the batches of files that are loaded one at a time"

    def __init__(self, parent, controller=None):
        super().__init__(parent)
        self.config(borderwidth=1, relief="raised")

        self._label = ttk.Label(self, text="no files", anchor="center")
        self._label.pack(fill="x")
        self._label_tip = TT.Tooltip(self._label, text="")
        self._previous_button = ttk.Button(
            self, text="<", width=3, command=controller.previous_batch
        )
        self._previous_button.pack(side="left", expand=True)
        self._next_button = ttk.Button(
            self, text=">", width=3, command=controller.next_batch
        )
        self._next_button.pack(side="right", expand=True)
        TT.Tooltip(self._previous_button, text="Load the previous batch of files (Ctrl-p)")
        TT.Tooltip(self._next_button, text="Load the next batch of files (Ctrl-n)")

    def show(self, index, count, first_file, last_file, total_files):
        "Update the label and enable the buttons that have a batch to go to"
        if count:
            self._label.config(text=f"Batch {index + 1}/{count}")
            self._label_tip.text = f"Files {first_file}-{last_file} of {total_files}"
        else:
            self._label.config(text="no files")
            self._label_tip.text = ""
        self._previous_button.config(state="normal" if index > 0 else "disabled")
        self._next_button.config(state="normal" if index < count - 1 else "disabled")


class MovePanel(ttk.Frame):
    " A frame that holds a list of target folders for moving files"

    def __init__(self, parent, controller=None):
        super().__init__(parent)
        self.config(borderwidth=1, relief="raised")

        # keep a handle of the controller object
        self._ctrl = controller

        self._active_folder = ""
        self._folder_dict = {}
        self._active_folder_idx = tk.IntVar()

        for i in range(1, self._ctrl.cfg.get("numfolders")+1):
            txt = "right-click to set"
            if self._ctrl.cfg.get("restoremovefolders"):
                fld = self._ctrl.cfg.get("folder"+str(i))
                if fld:
                    self._folder_dict[i] = fld
                    txt = os.path.basename(fld)
            radio_button = ttk.Radiobutton(
                self,
                variable=self._active_folder_idx,
                text=txt,
                command=self._set_active_folder,
                value=i
            )
            radio_button.pack(anchor="w")
            radio_button.bind("<Button-3>", self._change_folder)

    def _set_active_folder(self):
        if self._active_folder_idx.get() in self._folder_dict:
            self._active_folder = self._folder_dict[self._active_folder_idx.get()]

    def _change_folder(self, event):
        this_widget_id = event.widget.cget("value")
        selected_folder = tkfiledialog.askdirectory(mustexist=False)
        if not selected_folder:
            return
        # try to create the directory
        if not os.path.isdir(selected_folder):
            os.mkdir(selected_folder)
        if not os.path.isdir(selected_folder):
            return
        self._folder_dict[this_widget_id] = selected_folder
        event.widget.config(text=os.path.basename(selected_folder))
        # set this button active if none are active
        if self._active_folder_idx.get() == 0:
            self._active_folder_idx.set(this_widget_id)
        # make sure the folder string is updated
        self._set_active_folder()
        self._ctrl.cfg.set("folder"+str(this_widget_id), self._active_folder)

    def get(self, index=None):
        if not index:
            return self._active_folder
        if index not in self._folder_dict:
            return None
        return self._folder_dict[index]
