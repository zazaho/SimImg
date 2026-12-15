""" Controller module:
Reacts to the events of the user interface and connects the parts of the program:
the catalog of images, the grid of thumbnails, the matching of similar images
and the operations on files.
 """
import contextlib
import os
import sys
from tkinter import ttk
from tkinter import filedialog as tkfiledialog

import simimg.classes.catalog as CAT
import simimg.classes.conditionmodules as CM
import simimg.classes.fileops as FOPS
import simimg.classes.matcher as MATCH
import simimg.classes.miscmodules as MM
import simimg.classes.thumbgrid as TG
import simimg.classes.thumbnails as TN
import simimg.classes.toolbar as TB
import simimg.classes.tooltip as TT
import simimg.dialogs.configurationwindow as CW
import simimg.dialogs.confirmdeletedialog as CDD
import simimg.dialogs.infowindow as IW
import simimg.dialogs.viewer as VI
import simimg.utils.database as DB
import simimg.utils.pooling as POOL

# a group of similar images is shown truncated to this many
_MAX_GROUP_SIZE = 25


class Controller():
    "Controller object that initializes the program and reacts to events."

    def __init__(self, parent):

        self.top_window = parent
        self.cfg = parent.cfg

        self.catalog = CAT.Catalog(self.cfg.get("maxthumbnails"))
        self._pool = POOL.WorkerPool()
        self._thumbnails = TN.ThumbnailCache()
        self._file_ops = FOPS.FileOps(self.cfg)
        self._grid = TG.ThumbGrid(parent.thumb_pane, self)
        self._db_connection = None
        self._busy_count = 0
        # the number of columns of thumbnails that was last used
        self._columns = 0

        # call the exit_program function when the user clicks the X
        self.top_window.protocol("WM_DELETE_WINDOW", self.exit_program)
        self.top_window.bind("<Key>", self._on_key_press)
        # bind clicking in an empty area of the thumb_pane to unselect_thumbnails
        self.top_window.thumb_pane.view_port.bind("<Button-1>", self.unselect_thumbnails)
        self.top_window.thumb_pane.canvas.bind("<Button-1>", self.unselect_thumbnails)
        self.top_window.thumb_pane.bind("<Configure>", self._on_configure)

        self._build_side_panel()
        self._matcher = MATCH.Matcher(self._cm_list, self._ensure_hashes)

        self.start_database()
        self._reload_files()

    def _build_side_panel(self):
        "Put the toolbar, the options, the filters and the folders in the module pane"
        module_pane = self.top_window.module_pane

        def header(text):
            label = ttk.Label(module_pane, text=text, style="HeaderText.TLabel")
            label.pack(fill="x")
            return label

        TB.Toolbar(module_pane, controller=self).pack(side="top", fill="x")

        header("Batch")
        self._batch_panel = MM.BatchPanel(module_pane, controller=self)
        self._batch_panel.pack(side="top", fill="x")

        header("Display")
        MM.ThumbOptions(module_pane, controller=self).pack(side="top", fill="x")

        header("Filters")
        # put the condition modules in a list so that we can easily iterate over them
        self._cm_list = [
            CM.ColorCondition(module_pane, controller=self),
            CM.GradientCondition(module_pane, controller=self),
            CM.DateCondition(module_pane, controller=self),
            CM.CameraCondition(module_pane, controller=self),
            CM.ShapeCondition(module_pane, controller=self),
        ]
        for cm in self._cm_list:
            cm.pack(side="top", fill="x")
            # restore the saved folded/unfolded state
            if self.cfg.get(f"{cm.name}_folded"):
                cm.toggle_folding()

        move_header = header("Move / Copy")
        msg = """Move or copy file(s) to the folder selected below.

1) Click on the move button below each thumbnail

2) For selected pictures by clicking on the move or copy icon in the toolbar
   or pressing Ctrl-m or Ctrl-c

3) Press m in the viewer window

Right click on the folders below to set or change its path"""
        TT.Tooltip(move_header, text=msg)

        self._move_panel = MM.MovePanel(module_pane, controller=self)
        self._move_panel.pack(side="top", fill="x")

    # -- events
    def _on_configure(self, event):
        "The thumbnail pane changed size: fewer or more columns need a new layout"
        columns = max(1, event.width // (self.cfg.get("thumbnailsize") + 2))
        if columns != self._columns and not self._matcher.any_active():
            self.on_change()

    def _on_key_press(self, event):
        if event.keysym == "F1":
            IW.show_info_dialog()
            return
        if (event.state & 0x4) != 0:
            key_dict = {
                "a": self.toggle_select_all_thumbnails,
                "c": self.copy_selected,
                "d": self.delete_selected,
                "h": self.hide_selected,
                "m": self.move_selected,
                "n": self.next_batch,
                "p": self.previous_batch,
                "v": self.view_selected,
                "q": self.exit_program
            }
            if event.keysym in key_dict:
                key_dict[event.keysym]()

    # -- feedback
    def show_in_statusbar(self, txt):
        self.top_window.statusbar.config(text=txt)
        self.top_window.statusbar.update_idletasks()

    @contextlib.contextmanager
    def _busy(self):
        "Show with the cursor that the program is doing a (long) calculation"
        self._busy_count += 1
        self.top_window.config(cursor="watch")
        try:
            yield
        finally:
            self._busy_count -= 1
            if not self._busy_count:
                self.top_window.config(cursor="")

    @contextlib.contextmanager
    def _status(self, message):
        "Show a message in the status bar for the duration of the block"
        self.show_in_statusbar(message)
        try:
            yield
        finally:
            self.show_in_statusbar("...")

    def _progress(self, message):
        "A function that shows the progress of a calculation in the status bar"
        def report(done, total):
            if done == total or done % max(1, total // 50) == 0:
                self.show_in_statusbar(f"{message} ({done}/{total})")
        return report

    # -- database and program
    def start_database(self, clear=None):
        self._db_connection = DB.create_connection(
            self.cfg.get("databasename")
        )
        if not self._db_connection:
            sys.exit(1)

        if not DB.create_tables(self._db_connection, clear=clear):
            sys.exit(1)

    def stop_database(self):
        DB.close_connection(self._db_connection)

    def exit_program(self):
        self.stop_database()
        self._pool.close()
        self.cfg.set("findergeometry", self.top_window.geometry())
        # make a dictionary of cm.name: is_folded
        folding_dict = {cm.name: cm.is_folded for cm in self._cm_list}
        self.cfg.set("folding_dict", folding_dict)
        self.cfg.write_configuration()
        self.top_window.quit()

    def configure_program(self):
        old_thumbsize = self.cfg.get("thumbnailsize")
        old_upscale = self.cfg.get("upscalethumbnails")
        CW.CfgWindow(self.top_window, controller=self)
        if (
                self.cfg.get("thumbnailsize") != old_thumbsize or
                self.cfg.get("upscalethumbnails") != old_upscale
        ):
            self.on_thumb_params_changed()

    # -- files and batches
    def add_or_open_folder(self, action=None):
        selected_folder = tkfiledialog.askdirectory()
        if not selected_folder:
            return
        if action == "add":
            self._reload_files(add=selected_folder)
        else:
            self._reload_files(replace=selected_folder)

    def _reload_files(self, replace=None, add=None):
        "Gather the files and show the first batch (or the current one when adding)"
        with self._busy(), self._status("Gathering the files to show"):
            if replace or add:
                locations = [replace or add]
            else:
                locations = self.cfg.get("cmdlinearguments")
                if not locations and self.cfg.get("startupfolder"):
                    locations = [self.cfg.get("startupfolder")]
            files = self.catalog.find_files(locations, self.cfg.get("searchinsubfolders"))
            self.catalog.set_files(files, add=bool(add))
        self._show_batch(self.catalog.batch_index)

    def _show_batch(self, index):
        "Load the images of a batch, replacing those of the previous batch"
        paths = self.catalog.start_batch(index)
        self._thumbnails.clear()
        self._load_images(paths)
        self.on_change()
        self._update_batch_panel()
        self._grid.scroll_to_top()

    def _load_images(self, paths):
        "Find the images in the files and make their thumbnails"
        catalog = self.catalog
        with self._busy(), self._status("Processing file list"):
            unknown = catalog.paths_without_checksum(paths)
            catalog.set_checksums(POOL.compute_checksums(
                self._pool, unknown, self._progress("Calculating file hash values")
            ))
            by_checksum = catalog.paths_by_checksum(paths)
            loaded = POOL.load_images(
                self._pool,
                [(checksum, files[0]) for checksum, files in by_checksum.items()],
                TN.ThumbnailCache.params(self.cfg),
                self._progress("Reading the images"),
            )
            for checksum, (info, thumbnail) in loaded.items():
                if info is not None and self._thumbnails.set(checksum, thumbnail):
                    catalog.add_record(checksum, by_checksum[checksum], info)
        if not catalog.records:
            self.show_in_statusbar("Warning: no files containing image data found")

    def _update_batch_panel(self):
        first, last = self.catalog.batch_range
        self._batch_panel.show(
            self.catalog.batch_index,
            self.catalog.batch_count,
            first,
            last,
            len(self.catalog.all_paths),
        )

    def _go_to_batch(self, index):
        if 0 <= index < self.catalog.batch_count and index != self.catalog.batch_index:
            self._show_batch(index)

    def next_batch(self, *args):
        self._go_to_batch(self.catalog.batch_index + 1)

    def previous_batch(self, *args):
        self._go_to_batch(self.catalog.batch_index - 1)

    # -- the thumbnails
    def on_change(self):
        "Show the images that are loaded, grouped by the active conditions"
        with self._busy():
            if self._matcher.any_active():
                self._show_matching_groups()
            else:
                self._show_all_images()

    def _show_all_images(self):
        "An overview of all images in order, as many next to each other as fit"
        self._columns = self._grid.columns()
        layout = {
            (i % self._columns, i // self._columns): checksum
            for i, checksum in enumerate(self.catalog.visible_checksums())
        }
        self._grid.show(layout, self.catalog.records, self._thumbnails)

    def _show_matching_groups(self):
        "Each group of similar images in a row"
        self.show_in_statusbar("...")
        records = self.catalog.records
        groups = self._matcher.groups(records, self.catalog.visible_checksums())
        rows = sorted(
            (self.catalog.sorted_checksums(group) for group in groups.values()),
            key=lambda row: records[row[0]].path
        )
        layout = {}
        warning = ""
        for y, row in enumerate(rows):
            if len(row) > _MAX_GROUP_SIZE:
                warning = f"A group with too many matches is truncated to {_MAX_GROUP_SIZE}"
                row = row[:_MAX_GROUP_SIZE]
            layout.update({(x, y): checksum for x, checksum in enumerate(row)})
            if len(layout) > self.catalog.batch_size:
                warning = f"Warning too many matches: truncated to ~{self.catalog.batch_size}"
                break
        self._grid.show(layout, records, self._thumbnails)
        if warning:
            self.show_in_statusbar(warning)

    def _ensure_hashes(self, method, checksums):
        "Make sure that the hash values for this method are available"
        records = [self.catalog.records[checksum] for checksum in checksums]
        if all(method in record.hashes for record in records):
            return
        with self._busy(), self._status("Calculating Image Hash values, please be patient"):
            POOL.ensure_hashes(
                self._pool, records, method, self._db_connection,
                self._progress("Calculating image hash values"),
            )

    def on_thumb_elements_changed(self):
        self._grid.show_optional_elements()

    def on_thumb_params_changed(self):
        "The size, channel or upscaling changed: make the thumbnails again"
        with self._busy():
            with self._status("Making file thumbnails, please be patient"):
                thumbnails = POOL.make_thumbnails(
                    self._pool,
                    [(checksum, record.path) for checksum, record in self.catalog.records.items()],
                    TN.ThumbnailCache.params(self.cfg),
                    self._progress("Making thumbnails"),
                )
                for checksum, thumbnail in thumbnails.items():
                    if not self._thumbnails.set(checksum, thumbnail):
                        self.catalog.drop_record(checksum)
            self.on_change()

    def reset_thumbnails(self):
        self.catalog.show_all()
        self.on_change()

    # -- selection
    def unselect_thumbnails(self, *args):
        self._grid.unselect_all()

    def toggle_select_all_thumbnails(self, *args):
        self._grid.toggle_select_all()

    def _selected_records(self):
        return [self.catalog.records[c] for c in self._grid.selected_checksums()]

    def _records(self, checksums):
        return [self.catalog.records[c] for c in checksums if c in self.catalog.records]

    # -- actions on images
    def view_selected(self):
        records = self._selected_records()
        if records:
            VI.Viewer(records=records, controller=self)

    def hide_checksums(self, checksums):
        self.catalog.hide(checksums)
        self.on_change()

    def hide_selected(self):
        self.hide_checksums(self._grid.selected_checksums())

    def _valid_target_dir(self, action, **kwargs):
        "Return the folder set in the move panel or warn and return None"
        target_dir = self._move_panel.get(**kwargs)
        if not target_dir:
            self.show_in_statusbar(f"Warning: no target folder set for {action} files")
            return None
        if not os.path.isdir(target_dir):
            self.show_in_statusbar(
                f"Warning: target folder {target_dir} for {action} files is not valid"
            )
            return None
        return target_dir

    def copy_records(self, records, **kwargs):
        target_dir = self._valid_target_dir("copying", **kwargs)
        if not target_dir:
            return None
        paths = [path for record in records for path in record.paths]
        num_copied = sum(self._file_ops.copy(path, target_dir) for path in paths)
        self.show_in_statusbar(f"Copied {num_copied} of {len(paths)} file(s) to {target_dir}")
        return num_copied > 0

    def move_records(self, records, **kwargs):
        target_dir = self._valid_target_dir("moving", **kwargs)
        if not target_dir:
            return None
        something_moved = False
        for record in records:
            for path in list(record.paths):
                if self._file_ops.move(path, target_dir):
                    self.catalog.remove_path(path)
                    something_moved = True
        if something_moved:
            self.on_change()
        return something_moved

    def delete_records(self, records, owner=None):
        owner = owner or self.top_window
        paths = [path for record in records for path in record.paths]
        must_confirm = self.cfg.get("confirmdelete")
        something_deleted = False
        for path in paths:
            if must_confirm:
                answer = CDD.CDDialog(
                    owner,
                    filename=self.catalog.unique_name(path),
                    simple=len(paths) == 1
                ).result
            else:
                answer = "yes"
            if answer == "abort":
                break
            if answer == "yestoall":
                must_confirm = False
                answer = "yes"
            if answer == "yes" and self._file_ops.delete(path):
                self.catalog.remove_path(path)
                something_deleted = True

        if something_deleted:
            self.on_change()
        return something_deleted

    def move_checksums(self, checksums):
        self.move_records(self._records(checksums))

    def delete_checksums(self, checksums):
        self.delete_records(self._records(checksums))

    def copy_selected(self):
        self.copy_records(self._selected_records())

    def move_selected(self):
        self.move_records(self._selected_records())

    def delete_selected(self):
        self.delete_records(self._selected_records())
