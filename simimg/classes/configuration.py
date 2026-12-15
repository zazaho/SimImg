"""communicate and read/write configuration info"""
import sys
import os.path
import configparser

# the settings that are kept in the ini file: name -> (default value, type)
_SAVED_SETTINGS = {
    "searchinsubfolders": (False, "bool"),
    "confirmdelete": (True, "bool"),
    "gzipinsteadofdelete": (False, "bool"),
    "savesettings": (True, "bool"),
    "showbuttons": (True, "bool"),
    "filenameonthumbnail": (False, "bool"),
    "thumbnailsize": (150, "int"),
    "upscalethumbnails": (False, "bool"),
    "startupfolder": ("", "str"),
    "findergeometry": ("1200x800+0+0", "str"),
    "viewergeometry": ("1200x800+50+0", "str"),
    "restoremovefolders": (False, "bool"),
    "smartzoomtofit": (False, "bool"),
    # the number of images that is loaded and shown at a time
    "maxthumbnails": (300, "int"),
}
_NUM_FOLDERS = 3
_FOLDED_SUFFIX = "_folded"
_SECTION = "simimg"


def str2bool(string):
    """convert a string to a boolean
    we use only the first letter"""
    return {
        "0": False,
        "n": False,
        "N": False,
        "f": False,
        "F": False,
        "1": True,
        "y": True,
        "Y": True,
        "t": True,
        "T": True,
    }[string[0]]


class Configuration():
    " Object that can initialise, change and inform about App configuration"

    def __init__(self, script_path=None):
        # The path of the appdata and ini file
        config_path = os.path.join(
            os.environ.get("APPDATA") or
            os.environ.get("XDG_CONFIG_HOME") or
            os.path.join(os.path.expanduser("~"), ".config"),
            "simimg"
        )
        self.ini_path = os.path.join(config_path, "simimg.ini")

        # dict to store all settings
        self.configuration_dict = {}
        self.set("cmdlinearguments", sys.argv[1:])
        self.set("iconpath", os.path.join(script_path, "icons"))
        self.set("databasename", os.path.join(config_path, "simimg.db"))

        self._set_default_configuration()
        self._read_configuration()

    def _set_default_configuration(self):
        "Default configuration parameters"
        # not saved
        self.set("channeltoshow", "Default")
        self.set("numfolders", _NUM_FOLDERS)

        # can be overwritten from ini file
        for name, (default, _) in _SAVED_SETTINGS.items():
            self.set(name, default)
        for i in range(1, _NUM_FOLDERS+1):
            self.set("folder"+str(i), "")

    def _read_configuration(self):
        """Function to get configurable parameters from SimImg.ini."""
        config = configparser.ConfigParser(converters={"strbool": str2bool})
        if not config.read(self.ini_path) or _SECTION not in config:
            return
        section = config[_SECTION]

        readers = {"bool": section.getstrbool, "int": section.getint, "str": section.get}
        for name, (default, kind) in _SAVED_SETTINGS.items():
            try:
                self.set(name, readers[kind](name, default))
            except (ValueError, KeyError, IndexError):
                # an invalid value in the ini file: keep the default
                pass

        # restore move folders enabled
        if self.get("restoremovefolders"):
            for i in range(1, _NUM_FOLDERS+1):
                self.set("folder"+str(i), section.get("folder"+str(i), ""))

        # restore folded folder state
        for key in section.keys():
            if key.endswith(_FOLDED_SUFFIX):
                try:
                    self.set(key, section.getstrbool(key, False))
                except (ValueError, KeyError, IndexError):
                    pass

    def write_configuration(self):
        "save configuration info"

        # save settings disabled
        if not self.get("savesettings"):
            return

        config = configparser.ConfigParser()
        config[_SECTION] = {name: self.get(name) for name in _SAVED_SETTINGS}
        for i in range(1, _NUM_FOLDERS+1):
            config[_SECTION]["folder"+str(i)] = self.get("folder"+str(i))

        # add the folding state of the condition modules
        folding_dict = self.get("folding_dict")
        if isinstance(folding_dict, dict):
            for k, v in folding_dict.items():
                config[_SECTION][f"{k}{_FOLDED_SUFFIX}"] = str(v)

        os.makedirs(os.path.dirname(self.ini_path), exist_ok=True)
        with open(self.ini_path, "w", encoding="utf-8") as configfile:
            config.write(configfile)

    def get(self, parameter):
        "Return one value of the configuration"
        if parameter not in self.configuration_dict:
            return None
        return self.configuration_dict[parameter]

    def set(self, param, value):
        "Add/Change a configuration parameter"
        self.configuration_dict[param] = value
