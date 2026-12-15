from tkinter import ttk


class DelayedScale(ttk.Scale):
    """A ttk scale widget that only fires the command when the mouse is released
       if using the mouse to drag the slider
       We also modify the behaviour to always returns integer values"""

    def __init__(self, parent, *args, command=None, resolution=None, **kwargs):
        self.realcommand = command
        self._step = int(resolution) if resolution else 1
        super().__init__(parent, *args, command=self._command, **kwargs)
        self.bind("<ButtonPress-1>", self._scale_pressed)
        self.bind("<ButtonRelease-1>", self._scale_released)
        self.bind("<Key-Left>", self._left_pressed)
        self.bind("<Key-Right>", self._right_pressed)
        self.bind("<ButtonPress-1>", self._scale_pressed)
        self._mouse_is_pressed = False

    def _left_pressed(self, *args):
        self.set(int(self.get()-self._step))
        return "break"

    def _right_pressed(self, *args):
        self.set(int(self.get()+self._step))
        return "break"

    def _scale_pressed(self, *args):
        self._mouse_is_pressed = True

    def _scale_released(self, *args):
        self._mouse_is_pressed = False
        self._command()

    def _command(self, *args):
        val = self.get()
        rval = int(val)
        if val != rval:
            super().set(rval)
            return
        self.mousedowncommand()
        if self._mouse_is_pressed:
            return
        if self.realcommand:
            self.realcommand()

    def get(self, *args):
        return int(super().get())

    def set(self, value):
        super().set(int(value))

    def mousedowncommand(self, *args):
        pass

class LabelScale(ttk.Frame):
    "A scale widget (slider) with a label to indicate its value"

    def __init__(self, parent, *args, **kwargs):
        super().__init__(parent)

        self._label = ttk.Label(self, text="")
        self._label.pack()

        self._scale = DelayedScale(self, *args, **kwargs)
        self._scale.pack()
        self._scale.mousedowncommand = self._update_label
        self._label.config(text=self._int2label(self._scale.get()))

    def _int2label(self, i):
        return str(i)

    def _update_label(self):
        self._label.config(text=self._int2label(self._scale.get()))

    def get(self):
        return self._scale.get()

    def set(self, val):
        self._label.config(text=self._int2label(val))
        self._scale.set(val)

    def focus_set(self):
        self._scale.focus_set()

    def config(self, *args, **kwargs):
        self._scale.config(*args, **kwargs)

    def bind(self, *args, **kwargs):
        self._scale.bind(*args, **kwargs)


class TextScale(LabelScale):
    "A scale widget (slider) with text rather than numerical labels"

    def __init__(self, parent, *args, text_labels=None, **kwargs):
        self.text_labels = text_labels
        super().__init__(parent, *args, from_=0, to=len(self.text_labels)-1, **kwargs)

    def _int2label(self, i):
        return self.text_labels[i]

    def get(self):
        return self._int2label(self._scale.get())

    def set(self, val):
        self._label.config(text=val)
        self._scale.set(self.text_labels.index(val))
