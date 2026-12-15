""" Classes that implement different criteria for selecting matching images.
    It should have at least:
    A name label
    A active switch (click on the name label)
    A switch to make this criterion obligatory (must match)
    A method to do something when _something_changed
    A method that returns which images match each other
"""
import heapq
import itertools
import math
import tkinter as tk
from array import array
from datetime import datetime
from tkinter import ttk

import simimg.classes.customscales as CS
import simimg.classes.tooltip as TT


_EPOCH = datetime(1970, 1, 1)


def _groups_from_pairs(pairs):
    """dict checksum: set of the checksums that match it (including itself)
    for each checksum that has matches"""
    groups = {}
    for a, b in pairs:
        groups.setdefault(a, {a}).add(b)
        groups.setdefault(b, {b}).add(a)
    return groups


def _pairs_within_window(items, width):
    "Pairs of (value, checksum) items, sorted by value, whose values differ at most width"
    for i in range(len(items)):
        value_i, checksum_i = items[i]
        for j in range(i + 1, len(items)):
            value_j, checksum_j = items[j]
            if value_j - value_i > width:
                break
            yield (checksum_i, checksum_j)


class ConditionModule(ttk.Frame):
    "A frame that holds one selection criterion with options"
    name = ""
    _condition_name = ""
    # the attributes that change the outcome of the matching
    _config_params = ()
    # the method of the hash values that are needed, if any
    hash_method = None

    def __init__(self, parent, controller=None):
        super().__init__(parent)

        self.config(borderwidth=1, relief="sunken")

        # keep a handle of the controller object
        self._ctrl = controller
        self.active = False
        self.must_match = tk.BooleanVar()

        self._current_config = dict.fromkeys(self._config_params)
        self._current_matching_groups = {}
        self._checksums = set()

        header_frame = ttk.Frame(self)
        header_frame.pack(fill="x")

        self._label = ttk.Label(header_frame, text=self._condition_name)
        self._label.bind("<Button-1>", self._active_toggled)
        self._label.pack(side="left", fill="x")

        self._fold_button = ttk.Label(header_frame, text="^")
        self._fold_button.bind("<Button-1>", self.toggle_folding)
        self._fold_button.pack(side="right", fill="x")
        self.is_folded = False

        self._options_frame = ttk.Frame(self)
        self._options_frame.pack(fill="x")
        self._must_match_toggle = ttk.Checkbutton(
            self._options_frame,
            text="Must Match",
            variable=self.must_match,
            command=self._something_changed
        )
        self._must_match_toggle.pack(fill="x")
        self._child_widgets = [self._must_match_toggle]

        self.missingmatches = None
        self.scalevalue = None

        self._make_additional_widgets()
        self._set_active(False)

    def _make_additional_widgets(self):
        pass

    def _set_active(self, value):
        self.active = value
        if self.active:
            self.config(relief="raised")
            for widget in self._child_widgets:
                if widget.winfo_class() == "TCombobox":
                    widget.config(state="readonly")
                else:
                    widget.config(state="normal")
        else:
            self.config(relief="sunken")
            for widget in self._child_widgets:
                widget.config(state="disabled")

    def toggle_folding(self, *args):
        self.is_folded = not self.is_folded
        if self.is_folded:
            self._fold_button.config(text="v")
            self._options_frame.pack_forget()
        else:
            self._fold_button.config(text="^")
            self._options_frame.pack()

    def _active_toggled(self, *args):
        self._set_active(not self.active)
        self._something_changed()

    def _something_changed(self, *args):
        self._ctrl.on_change()

    def _update_from_previous(self, checksums):
        "True if the images or the parameters changed since the last time"
        checksums = set(checksums)
        config = {param: getattr(self, param) for param in self._config_params}
        if checksums == self._checksums and config == self._current_config:
            return False
        self._checksums = checksums
        self._current_config = config
        return True

    def _prepare(self, records, checksums):
        "Get from the records what is needed to compare the images"

    def _matching_pairs(self):
        "The pairs of checksums that match, in whatever order"
        return []

    def _post_matching(self):
        pass

    def matching_groups(self, records, checksums):
        "dict checksum: set of matching checksums, for the images in checksums"
        # if nothing changed the previous result still holds
        if not self._update_from_previous(checksums):
            return self._current_matching_groups
        self._prepare(records, sorted(checksums))
        self._current_matching_groups = _groups_from_pairs(self._matching_pairs())
        self._post_matching()
        return self._current_matching_groups

    # this is a trick to make sure that ctrl-a works on the thumbnails
    # even if the Scale has foocus
    def _do_select_all(self, *args):
        self._ctrl.toggle_select_all_thumbnails()
        return "break"


class HashingCondition(ConditionModule):
    "Images match when the distance between their hash values is small enough"
    _config_params = ("method", "limit")
    _methods = [""]
    method = ""
    limit = 1

    def __init__(self, parent, controller=None):
        super().__init__(parent, controller=controller)
        self._features = {}
        # the distance of every pair of images, in the order of
        # itertools.combinations(sorted checksums, 2); calculated for one
        # method and set of images
        self._pair_checksums = []
        self._distances = array("d")
        self._smallest_distances = []
        self._distances_key = None

    @property
    def hash_method(self):
        return self.method

    def _make_additional_widgets(self):
        self._combo = ttk.Combobox(
            self._options_frame,
            values=self._methods,
            width=15,
            state="readonly",
        )
        self._combo.set(self.method)
        self._combo.bind("<<ComboboxSelected>>", self._combo_changed)
        if len(self._methods) > 1:
            self._combo.pack()
        limit_var = tk.IntVar()
        limit_var.set(self.limit)
        self._scale = CS.LabelScale(
            self._options_frame,
            from_=1,
            to=50,
            takefocus=1,
            command=self._scale_changed,
            variable=limit_var,
            orient="horizontal",
        )
        self._scale.bind("<Control-a>", self._do_select_all)
        self._scale.pack()
        self._scale_tip = TT.Tooltip(self._scale, text="")
        self._child_widgets.extend([self._combo, self._scale])

    def _combo_changed(self, *args):
        self.method = self._combo.get()
        self._combo.focus_set()
        self._something_changed()

    def _scale_changed(self, *args):
        self.limit = self._scale.get()
        self._scale.focus_set()
        self._something_changed()

    def _feature(self, hash_value):
        "The hash value in the form that _distance needs"
        return hash_value

    def _distance(self, feature_a, feature_b):
        raise NotImplementedError

    def _prepare(self, records, checksums):
        self._features = {
            checksum: self._feature(records[checksum].hashes[self.method])
            for checksum in checksums
            if self.method in records[checksum].hashes
        }

    def _matching_pairs(self):
        # the distances do not depend on the limit: calculate them only once
        key = (self.method, frozenset(self._features))
        if key != self._distances_key:
            self._pair_checksums = sorted(self._features)
            self._distances = array("d", (
                self._distance(self._features[a], self._features[b])
                for a, b in itertools.combinations(self._pair_checksums, 2)
            ))
            self._smallest_distances = heapq.nsmallest(10, self._distances)
            self._distances_key = key
        return [
            pair for pair, dist in zip(
                itertools.combinations(self._pair_checksums, 2), self._distances
            )
            if dist <= self.limit
        ]

    def _post_matching(self):
        smallest = self._smallest_distances
        if not smallest:
            self._scale_tip.text = ""
        elif len(smallest) < 10:
            self._scale_tip.text = f"Min: {math.ceil(smallest[0])}"
        else:
            self._scale_tip.text = (
                f"min={math.ceil(smallest[0])}; "
                f">10 pairs={math.ceil(smallest[9])}"
            )


class GradientCondition(HashingCondition):
    name = "gradients"
    _condition_name = "GRADIENTS"
    _methods = ["Gradient"]
    method = "Gradient"
    limit = 28

    def _feature(self, hash_value):
        # one integer per image so that a comparison is a xor and a bit count
        return int.from_bytes(bytes(hash_value), "big")

    def _distance(self, feature_a, feature_b):
        return (feature_a ^ feature_b).bit_count()


class ColorCondition(HashingCondition):
    name = "colordistance"
    _condition_name = "COLOR DISTANCE"
    _methods = [
        "HSV",
        "HSV (5 regions)",
        "RGB",
        "RGB (5 regions)",
        "Luminosity",
        "Luminosity (5 regions)"
    ]
    method = "HSV (5 regions)"
    limit = 10

    def _distance(self, feature_a, feature_b):
        # we need to take care of the median hue value (0, 6, .. th element)
        # when calculating distance because this is a measure that wraps at 255
        # back to 0. The correct distance is the minimum of:
        # (h1-h2) % 255 and (h2-h1) % 255
        # in all other cases use abs(v1 -v2)
        if self.method in ["HSV", "HSV (5 regions)"]:
            dist_arr = [
                abs(a - b) if i % 6
                else min((a - b) % 255, (b - a) % 255)
                for i, (a, b) in enumerate(zip(feature_a, feature_b))
            ]
        else:
            dist_arr = [abs(a - b) for a, b in zip(feature_a, feature_b)]
        return sum(dist_arr)/len(dist_arr)


class ExifCondition(ConditionModule):
    """Images match depending on information in the file.
    Images that miss the information match each other never,
    and match the images that have it only if missingmatches is set."""
    _config_params = ("missingmatches", "scalevalue")
    _scale_dict = {"": 0}
    _initial_scale_val = ""
    _show_missing_matches = True

    def _make_additional_widgets(self):
        self.missingmatches = False
        self.scalevalue = self._scale_dict[self._initial_scale_val]
        self._missing_var = tk.BooleanVar()
        self._missing_matches_check = ttk.Checkbutton(
            self._options_frame,
            text="Missing Matches",
            variable=self._missing_var,
            command=self._toggle_changed,
        )
        if self._show_missing_matches:
            self._missing_matches_check.pack(fill="x")

        labels = list(self._scale_dict)
        scale_var = tk.IntVar()
        scale_var.set(labels.index(self._initial_scale_val))
        self._scale = CS.TextScale(
            self._options_frame,
            text_labels=labels,
            command=self._scale_changed,
            variable=scale_var,
            orient="horizontal"
        )
        self._scale.bind("<Control-a>", self._do_select_all)
        self._scale.pack()
        self._child_widgets.extend([self._missing_matches_check, self._scale])

    def _toggle_changed(self, *args):
        self.missingmatches = self._missing_var.get()
        self._something_changed()

    def _scale_changed(self, *args):
        self.scalevalue = self._scale_dict[self._scale.get()]
        self._scale.focus_set()
        self._something_changed()

    def _split_missing(self, values):
        """(checksums that have a value, checksums that miss it)
        for a dict checksum: value, where a missing value is None or empty"""
        present = [c for c, value in values.items() if value]
        missing = [c for c, value in values.items() if not value]
        return present, missing

    def _pairs_with_missing(self, present, missing):
        return itertools.product(present, missing) if self.missingmatches else []


class CameraCondition(ExifCondition):
    name = "cameramodel"
    _condition_name = "CAMERA MODEL"
    _scale_dict = {"Same": True, "Different": False}
    _initial_scale_val = "Same"

    def _prepare(self, records, checksums):
        self._models = {c: records[c].camera_model for c in checksums}

    def _matching_pairs(self):
        present, missing = self._split_missing(self._models)
        if self.scalevalue:
            by_model = {}
            for checksum in present:
                by_model.setdefault(self._models[checksum], []).append(checksum)
            pairs = [
                pair for group in by_model.values()
                for pair in itertools.combinations(group, 2)
            ]
            return itertools.chain(pairs, self._pairs_with_missing(present, missing))
        pairs = [
            (a, b) for a, b in itertools.combinations(present, 2)
            if self._models[a] != self._models[b]
        ]
        return itertools.chain(pairs, self._pairs_with_missing(present, missing))


class DateCondition(ExifCondition):
    name = "closeintime"
    _condition_name = "CLOSE IN TIME"
    _scale_dict = {
        "1 minute": 60,
        "10 minutes": 600,
        "1 hour": 3600,
        "1 day": 24*3600,
        "1 week": 7*24*3600,
        "4 weeks": 4*7*24*3600,
        "1 year": 365*24*3600
    }
    _initial_scale_val = "10 minutes"

    def _prepare(self, records, checksums):
        self._taken = {c: records[c].taken for c in checksums}

    def _matching_pairs(self):
        present, missing = self._split_missing(self._taken)
        seconds = sorted(((self._taken[c] - _EPOCH).total_seconds(), c) for c in present)
        return itertools.chain(
            _pairs_within_window(seconds, self.scalevalue),
            self._pairs_with_missing(present, missing)
        )


class ShapeCondition(ExifCondition):
    name = "pictureshape"
    _condition_name = "PICTURE SHAPE"
    _scale_dict = {
        "Different Size": -2,
        "Portrait/Landscape": -1,
        "Exact": 0,
        "<5%": 5,
        "<10%": 10,
        "<20%": 20,
        "<30%": 30,
        "<50%": 50
    }
    _initial_scale_val = "Portrait/Landscape"
    _show_missing_matches = False

    def _prepare(self, records, checksums):
        self._sizes = {c: frozenset(records[c].size) for c in checksums}
        self._shapes = {c: records[c].shape_parameter() for c in checksums}

    def _matching_pairs(self):
        if self.scalevalue == -2:
            return [
                (a, b) for a, b in itertools.combinations(sorted(self._sizes), 2)
                if self._sizes[a] != self._sizes[b]
            ]
        if self.scalevalue == -1:
            # landscape together, portrait together and square together
            by_orientation = {}
            for checksum, shape in self._shapes.items():
                by_orientation.setdefault((shape > 0) - (shape < 0), []).append(checksum)
            return [
                pair for group in by_orientation.values()
                for pair in itertools.combinations(sorted(group), 2)
            ]
        shapes = sorted((shape, checksum) for checksum, shape in self._shapes.items())
        return _pairs_within_window(shapes, self.scalevalue)
