""" library of little function to make code more readable"""
import gzip
import hashlib
import os
import shutil
from collections import defaultdict


def pairlist2dict(lst: list[dict]) -> dict[str]:
    """take a list containing key,values pairs and return
    a dict where each key holds a list of matching values.
    """
    dct = defaultdict(list)
    for key, value in lst:
        dct[key].append(value)
    return dct


def stringlist2commonunique(sl: list[str]) -> tuple[str, list[str]]:
    """split list of strings (filenames) into a common part and unique part
    like ["/home/user/pictures/pic1.jpg", "/home/user/pictures/pic2.jpg"]
    =>
    ("/home/user/pictures/pic", ["1.jpg","2.jpg"])
    """
    common = os.path.commonprefix(sl)
    unique = [s[len(common):] for s in sl]
    return common, unique


def partial_file_hash(file: str) -> str:
    "Hash of the first 64 KiB and the size of a file: fast and enough to identify images"
    hasher = hashlib.sha1()
    with open(file, "rb") as afile:
        hasher.update(afile.read(65536))
    hasher.update(str(os.path.getsize(file)).encode())
    return hasher.hexdigest()


def gzipfile(file: str) -> None:
    with open(file, "rb") as f_in:
        with gzip.open(file+".gz", "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
            os.remove(file)


def free_destination(file: str, dirname: str) -> str:
    "Path for file in dirname that does not exist yet, adding a numeric suffix if needed"
    stem, extension = os.path.splitext(os.path.basename(file))
    destination = os.path.join(dirname, stem + extension)
    number = 0
    while os.path.exists(destination):
        number += 1
        destination = os.path.join(dirname, f"{stem}_{number}{extension}")
    return destination


def merge_group_dicts(list_g_dict: list[dict]) -> dict:
    """ this routine takes a list of group dicts
    each element containing a dict of matching images
    returned by a condition modules.

    So if for example the date module returned:
    GL1 = { 1:{1,2,3}, 2:{2,3,6}, 5:{5,6} }
    and the hash module returned:
    GL2 = { 2:{2,3,4}, 5:{5,6}, 6:{6,7} }
    the ListGDict will be [G1, G2]

    This function should return the union of each by element:
    GL = { 1:{1,2,3}, 2:{2,3,4,6}, 5:{5,6}, 6:{6,7} }
    """
    g_dict = defaultdict(set)
    for d in list_g_dict:
        for m, g in d.items():
            g_dict[m] |= g
    return g_dict


def apply_mm_group_dicts(g_dict: dict, list_g_dict: list[dict]) -> dict:
    """ this routine take a group dict and a list of group dicts
    The first list contains groups of images that matched at least one
    active condition.
    The list of dicts contains groups that statisfy an mustmatch condition.
    We want to keep only the intersection of both element by element
    """
    for k in g_dict:
        for mm_dict in list_g_dict:
            mm_set = mm_dict[k] if k in mm_dict else set()
            g_dict[k] = g_dict[k] & mm_set
    # remove sets with less than two element
    return {k: v for k, v in g_dict.items() if len(v) > 1}


def remove_redundant_subgroups(g_dict: dict) -> dict:
    """ Remove groups that exists entirely as subgroups elsewhere"""
    # We sort by reverse length of the groups so we know that
    # subgroups can only be found later in the list
    checksums_sorted_by_length_of_group = sorted(
        g_dict,
        key=lambda k: len(g_dict[k]),
        reverse=True
    )
    cleaned_g_dict = {}
    for m in checksums_sorted_by_length_of_group:
        # if this set exists as a subgroup already pass to the next
        if exists_as_sub_group(g_dict[m], cleaned_g_dict.values()):
            continue
        cleaned_g_dict[m] = g_dict[m]
    return cleaned_g_dict


def exists_as_sub_group(g: set[str], group_list: list[set[str]]) -> bool:
    "Test whether g exists as a subgroup in any of the groups in group_list"
    for other_group in group_list:
        if g - other_group == set():
            return True
    return False
