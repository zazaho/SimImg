""" Modules that defines a oolbar with action items"""
import os
import tkinter as tk
from tkinter import ttk
from tkinter import filedialog as tkfiledialog

import simimg.classes.tooltip as TT
import simimg.utils.pillowplus as PP


class CfgWindow(tk.Toplevel):
    def __init__(self, parent, controller=None):
        super().__init__()

        self.title("Settings")

        self.parent = parent
        self.transient(self.parent)

        self.ctrl = controller
        iconpath = self.ctrl.cfg.get("iconpath")

        self.recurse = tk.BooleanVar()
        self.recurse.set(self.ctrl.cfg.get("searchinsubfolders"))
        self.upscale = tk.BooleanVar()
        self.upscale.set(self.ctrl.cfg.get("upscalethumbnails"))
        self.confirm_del = tk.BooleanVar()
        self.confirm_del.set(self.ctrl.cfg.get("confirmdelete"))
        self.do_gzip = tk.BooleanVar()
        self.do_gzip.set(self.ctrl.cfg.get("gzipinsteadofdelete"))
        self.save_settings = tk.BooleanVar()
        self.save_settings.set(self.ctrl.cfg.get("savesettings"))
        self.startup_dir = tk.StringVar()
        self.startup_dir.set(self.ctrl.cfg.get("startupfolder"))
        self.restore_folders = tk.BooleanVar()
        self.restore_folders.set(self.ctrl.cfg.get("restoremovefolders"))
        self.smartzoomtofit = tk.BooleanVar()
        self.smartzoomtofit.set(self.ctrl.cfg.get("smartzoomtofit"))

        startup_frame = ttk.Frame(self)
        startup_frame.pack(fill="x", padx=5)
        startlabel = ttk.Label(
            startup_frame,
            style="LargeText.TLabel",
            text="Startup Folder"
        )
        startentry = ttk.Entry(
            startup_frame,
            font=("", 11),
            textvariable=self.startup_dir
        )
        self.open_img = PP.photo_image_open_and_resize_to_fit(os.path.join(iconpath, "open.png"), 16 , 16)
        openbutton = ttk.Button(
            startup_frame,
            image=self.open_img,
            style="Picture.TButton",
            command=self._open_folder
        )
        startlabel.pack(pady=5, side="left")
        startentry.pack(pady=5, side="left")
        openbutton.pack(side="left", padx=5)
        msg = """Folder to read upon starting the application.

. Means the directory from which the script was started.

Leave empty to start without reading files"""
        TT.Tooltip(startlabel, text=msg)
        TT.Tooltip(startentry, text=msg)
        TT.Tooltip(openbutton, text="Select Startup Folder")

        clear_db_frame = ttk.Frame(self)
        clear_db_frame.pack(fill="x", padx=5)
        self.clear_db_img = PP.photo_image_open(os.path.join(iconpath, "refresh.png"))
        clear_db_button = ttk.Button(
            clear_db_frame,
            image=self.clear_db_img,
            text="Clear Database",
            style="LargeText.TButton",
            compound="left",
            command=self._clear_db
        )
        clear_db_button.pack(side="left")
        msg = "Empty the database that holds the calculated image properties"
        TT.Tooltip(clear_db_button, text=msg)

        toggle_frame = ttk.Frame(self)
        toggle_frame.pack(fill="x", padx=5)
        subdir = ttk.Checkbutton(
            toggle_frame,
            text="Search in Subfolders",
            style="LargeText.TCheckbutton",
            variable=self.recurse
        )
        msg = "Search recursively in the subfolders for image files"
        TT.Tooltip(subdir, text=msg)

        upscale = ttk.Checkbutton(
            toggle_frame,
            text="Zoom small images as thumbnails",
            style="LargeText.TCheckbutton",
            variable=self.upscale
        )
        msg = "While making thumbnail stretch small images to the thumbnail size"
        TT.Tooltip(upscale, text=msg)

        cnfrm = ttk.Checkbutton(
            toggle_frame,
            text="Confirm File Delete",
            style="LargeText.TCheckbutton",
            variable=self.confirm_del
        )
        msg = "Ask before deleting files"
        TT.Tooltip(cnfrm, text=msg)

        gzp = ttk.Checkbutton(
            toggle_frame,
            text="Gzip File Instead of Delete",
            style="LargeText.TCheckbutton",
            variable=self.do_gzip
        )
        msg = "Instead of deleting the file gzip it (adds .gz to the filename)"
        TT.Tooltip(gzp, text=msg)

        svs = ttk.Checkbutton(
            toggle_frame,
            text="Save Settings on Exit",
            style="LargeText.TCheckbutton",
            variable=self.save_settings
        )

        rfl = ttk.Checkbutton(
            toggle_frame,
            text="Remember Move Folders",
            style="LargeText.TCheckbutton",
            variable=self.restore_folders
        )

        ztf = ttk.Checkbutton(
            toggle_frame,
            text="Smart Zoom in Viewer",
            style="LargeText.TCheckbutton",
            variable=self.smartzoomtofit
        )

        subdir.pack(pady=5, anchor="w")
        upscale.pack(pady=5, anchor="w")
        cnfrm.pack(pady=5, anchor="w")
        gzp.pack(pady=5, anchor="w")
        svs.pack(pady=5, anchor="w")
        rfl.pack(pady=5, anchor="w")
        ztf.pack(pady=5, anchor="w")

        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill="x")
        ttk.Button(
            btn_frame,
            text="Ok",
            width=15,
            style="LargeText.TButton",
            command=self._ok
        ).pack(padx=10, side="left")
        ttk.Button(
            btn_frame,
            text="Cancel",
            width=15,
            style="LargeText.TButton",
            command=self._cancel
        ).pack(padx=10, side="right")

        self.bind("<Escape>", self._cancel)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.geometry = self.parent.geometry()
        self.grab_set()
        self.wait_window(self)

    def _open_folder(self):
        selected_folder = tkfiledialog.askdirectory()
        if not selected_folder:
            return
        if not os.path.isdir(selected_folder):
            return
        self.startup_dir.set(selected_folder)

    def _clear_db(self):
        self.ctrl.stop_database()
        self.ctrl.start_database(clear=True)

    def _ok(self, *args):
        self.ctrl.cfg.set("searchinsubfolders", self.recurse.get())
        self.ctrl.cfg.set("upscalethumbnails", self.upscale.get())
        self.ctrl.cfg.set("confirmdelete", self.confirm_del.get())
        self.ctrl.cfg.set("gzipinsteadofdelete", self.do_gzip.get())
        self.ctrl.cfg.set("savesettings", self.save_settings.get())
        self.ctrl.cfg.set("restoremovefolders", self.restore_folders.get())
        self.ctrl.cfg.set("smartzoomtofit", self.smartzoomtofit.get())
        self.ctrl.cfg.set("startupfolder", self.startup_dir.get())
        self._returntoparent()

    def _cancel(self, *args):
        self._returntoparent()

    def _returntoparent(self):
        self.withdraw()
        self.update_idletasks()
        self.parent.focus_set()
        self.destroy()
