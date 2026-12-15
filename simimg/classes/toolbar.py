""" Modules that defines a oolbar with action items"""
import os
from tkinter import ttk

import simimg.classes.tooltip as TT
import simimg.dialogs.infowindow as IW
import simimg.utils.pillowplus as PP


class Toolbar(ttk.Frame):
    " A toolbar frame that holds the action buttons"

    def __init__(self, parent, controller=None):
        super().__init__(parent)

        self.ctrl = controller
        iconpath = self.ctrl.cfg.get("iconpath")
        self.add_img = PP.photo_image_open(os.path.join(iconpath, "add.png"))
        self.copy_img = PP.photo_image_open(os.path.join(iconpath, "copy.png"))
        self.delete_img = PP.photo_image_open(os.path.join(iconpath, "delete.png"))
        self.move_img = PP.photo_image_open(os.path.join(iconpath, "move.png"))
        self.exit_img = PP.photo_image_open(os.path.join(iconpath, "exit.png"))
        self.hide_img = PP.photo_image_open(os.path.join(iconpath, "hide.png"))
        self.info_img = PP.photo_image_open(os.path.join(iconpath, "info.png"))
        self.open_img = PP.photo_image_open(os.path.join(iconpath, "open.png"))
        self.play_img = PP.photo_image_open(os.path.join(iconpath, "play.png"))
        self.refresh_img = PP.photo_image_open(os.path.join(iconpath, "refresh.png"))
        self.settings_img = PP.photo_image_open(os.path.join(iconpath, "settings.png"))
        self.uncheck_img = PP.photo_image_open(os.path.join(iconpath, "uncheck.png"))

        self.exit_button = ttk.Button(self, image=self.exit_img, style="Picture.TButton", command=self.ctrl.exit_program)
        self.settings_button = ttk.Button(self, image=self.settings_img, style="Picture.TButton", command=self.ctrl.configure_program)
        #
        self.info_button = ttk.Button(self, image=self.info_img, style="Picture.TButton", command=IW.show_info_dialog)

        self.open_button = ttk.Button(self, image=self.open_img, style="Picture.TButton", command=self._open_folder)
        self.add_button = ttk.Button(self, image=self.add_img, style="Picture.TButton", command=self._add_folder)
        #
        self.refresh_button = ttk.Button(self, image=self.refresh_img, style="Picture.TButton", command=self.ctrl.reset_thumbnails)

        self.uncheck_button = ttk.Button(self, image=self.uncheck_img, style="Picture.TButton", command=self.ctrl.toggle_select_all_thumbnails)
        self.copy_button = ttk.Button(self, image=self.copy_img, style="Picture.TButton", command=self.ctrl.copy_selected)
        self.delete_button = ttk.Button(self, image=self.delete_img, style="Picture.TButton", command=self.ctrl.delete_selected)
        self.move_button = ttk.Button(self, image=self.move_img, style="Picture.TButton", command=self.ctrl.move_selected)
        self.hide_button = ttk.Button(self, image=self.hide_img, style="Picture.TButton", command=self.ctrl.hide_selected)
        self.play_button = ttk.Button(self, image=self.play_img, style="Picture.TButton", command=self.ctrl.view_selected)

        self.exit_button.grid(column=0, row=0)
        self.settings_button.grid(column=1, row=0)
        #
        self.copy_button.grid(column=2, row=0)
        self.info_button.grid(column=3, row=0)

        self.open_button.grid(column=0, row=1)
        self.add_button.grid(column=1, row=1)
        #
        self.hide_button.grid(column=2, row=1)
        self.refresh_button.grid(column=3, row=1)

        self.delete_button.grid(column=0, row=2)
        self.move_button.grid(column=1, row=2)
        self.uncheck_button.grid(column=2, row=2)
        self.play_button.grid(column=3, row=2)

        TT.Tooltip(self.add_button, text="Add folder of images")
        TT.Tooltip(self.copy_button, text="Copy Selected Images to the selected folder")
        TT.Tooltip(self.delete_button, text="Delete Selected Images")
        TT.Tooltip(self.move_button, text="Move Selected Images")
        TT.Tooltip(self.exit_button, text="Quit")
        TT.Tooltip(self.hide_button, text="Hide Selected Images")
        TT.Tooltip(self.info_button, text="Quick instructions")
        TT.Tooltip(self.open_button, text="Open folder of images")
        TT.Tooltip(self.play_button, text="View Selected Images")
        TT.Tooltip(self.refresh_button, text="Start fresh with all images shown")
        TT.Tooltip(self.settings_button, text="Settings")
        TT.Tooltip(self.uncheck_button, text="Select/Unselect all images")

    def _open_folder(self, *args):
        self.ctrl.add_or_open_folder(action="open")

    def _add_folder(self, *args):
        self.ctrl.add_or_open_folder(action="add")
