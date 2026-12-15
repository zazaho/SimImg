"""Utilities for reading and dealing with pillow images"""
from PIL import Image, ImageChops, ImageTk

_EXIF_ORIENTATION_CODE = 274
_ORIENTATION_TRANSFORMS = {
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_270,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_90,
}
# orientations that swap the width and the height of the image
_SWAPPING_ORIENTATIONS = (5, 6, 7, 8)
_TABLE16 = [i/256 for i in range(65536)]


def image_open_no_rotate(fn):
    "Open an image without applying the exif orientation, None if that fails"
    try:
        img = Image.open(fn)
        if (
                img.format == "PNG" and
                img.mode == "I" and
                img.getextrema()[1] > 255
        ):
            img = img.point(_TABLE16, "L")
    except Exception:
        return None
    return img


def read_exif(img):
    "The exif data of an opened image (empty if there is none)"
    try:
        return img.getexif()
    except Exception:
        return Image.Exif()


def exif_orientation(exif):
    return exif.get(_EXIF_ORIENTATION_CODE, 1)


def oriented_size(size, orientation):
    "Size of an image of the given size once its orientation has been applied"
    if orientation in _SWAPPING_ORIENTATIONS:
        return (size[1], size[0])
    return size


def apply_orientation(img, orientation):
    "Return the image rotated/flipped as the exif orientation asks, or unchanged"
    if orientation not in _ORIENTATION_TRANSFORMS:
        return img
    try:
        return img.transpose(_ORIENTATION_TRANSFORMS[orientation])
    except Exception:
        return img


def image_open(fn):
    img = image_open_no_rotate(fn)
    if img is None:
        return None
    return apply_orientation(img, exif_orientation(read_exif(img)))


def image_resize(img, w, h):
    try:
        res = img.resize((w, h), Image.Resampling.LANCZOS)
    except Exception:
        res = None
    return res


def image_resize_to_fit(img, w, h):
    ratio = max(img.size[0]/w, img.size[1]/h)
    return image_resize(img, int(img.size[0]/ratio), int(img.size[1]/ratio))


def tk_photo_image(img):
    try:
        return ImageTk.PhotoImage(img)
    except Exception:
        return None


def photo_image_open(fn):
    img = image_open(fn)
    if not img:
        return None
    return tk_photo_image(img)


def photo_image_open_and_resize_to_fit(fn, w, h):
    img = image_resize_to_fit(image_open(fn), w, h)
    if not img:
        return None
    return tk_photo_image(img)


def make_thumbnail(img, w, h, channel=None, upscale=False):
    "A thumbnail of the opened image, showing the requested channel. None if that fails"
    try:
        # thumbnail does not check that the file can be actually loaded
        img.load()
        # if upscale is true and image is smaller than requested
        if upscale and img.size[0] < w and img.size[1] < h:
            img = image_resize_to_fit(img, w, h)
        else:
            img.thumbnail((w, h))
    except Exception:
        return None
    if img is None:
        return None

    if (
            not channel or
            channel == "Default" or
            len(img.getbands()) == 1
    ):
        return img

    try:
        hsv = img.split() if img.getbands() == ("H", "S", "V") else img.convert("HSV").split()
    except Exception:
        return img

    if channel == "Hue":
        img = Image.merge(
            "HSV",
            (
                hsv[0],
                ImageChops.constant(hsv[0], 255),
                ImageChops.constant(hsv[0], 255),
            )
        )
    if channel == "Saturation":
        img = hsv[1]
    if channel == "Value":
        img = hsv[2]
    return img
