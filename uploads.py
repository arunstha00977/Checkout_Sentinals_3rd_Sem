"""Safe product image uploads.

An uploaded file is untrusted input, just like a form field, so it is checked before it is saved:
  1. the file must have an allowed extension (.jpg, .jpeg, .png, .gif, .webp)
  2. the first bytes of the file must really look like that type of image
     (so a renamed .php or .html file is rejected)
  3. the file must not be bigger than MAX_IMAGE_BYTES
  4. the file is saved under a new random name, so the user cannot choose the
     path (no "../" tricks) and cannot overwrite another file
"""
import os
import secrets

from flask import current_app

# First bytes ("magic numbers") of each allowed image type
IMAGE_SIGNATURES = {
    "jpg": [b"\xff\xd8\xff"],
    "png": [b"\x89PNG\r\n\x1a\n"],
    "gif": [b"GIF87a", b"GIF89a"],
    "webp": [b"RIFF"],   # plus "WEBP" at byte 8, checked below
}
ALLOWED_EXTENSIONS = {"jpg": "jpg", "jpeg": "jpg", "png": "png", "gif": "gif", "webp": "webp"}


def upload_folder():
    return os.path.join(current_app.static_folder, "uploads", "products")


def get_extension(filename):
    """Return the lower-case extension without the dot, or '' if there is none."""
    if not filename or "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower()


def looks_like_image(header, kind):
    """Check the file's first bytes match the image type its extension claims."""
    for signature in IMAGE_SIGNATURES[kind]:
        if header.startswith(signature):
            if kind == "webp":
                return header[8:12] == b"WEBP"
            return True
    return False


def save_product_image(file):
    """Check and save an uploaded image.

    Returns (error, filename). On success error is None and filename is the new random name.
    """
    ext = get_extension(file.filename)
    if ext not in ALLOWED_EXTENSIONS:
        return "Image must be a JPG, PNG, GIF or WebP file.", None
    kind = ALLOWED_EXTENSIONS[ext]

    data = file.read(current_app.config["MAX_IMAGE_BYTES"] + 1)
    if len(data) == 0:
        return "The image file is empty.", None
    if len(data) > current_app.config["MAX_IMAGE_BYTES"]:
        limit_mb = current_app.config["MAX_IMAGE_BYTES"] // (1024 * 1024)
        return f"Image is too large. The limit is {limit_mb} MB.", None
    if not looks_like_image(data[:16], kind):
        return "That file is not a real image.", None

    filename = secrets.token_hex(16) + "." + kind      # e.g. 3f9a...c1.png
    os.makedirs(upload_folder(), exist_ok=True)
    with open(os.path.join(upload_folder(), filename), "wb") as f:
        f.write(data)
    return None, filename


def delete_product_image(filename):
    """Remove an old image file. Only names we created ourselves are accepted."""
    if not filename or os.path.basename(filename) != filename:
        return
    path = os.path.join(upload_folder(), filename)
    if os.path.isfile(path):
        os.remove(path)
