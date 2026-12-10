# -*- coding: utf-8 -*-
"""Pure helpers for Avatar Selector (no Kodi dependencies)."""
import os
import re
import xml.etree.ElementTree as ET

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")
MAX_IMAGE_MB = 10
MAX_IMAGE_BYTES = MAX_IMAGE_MB * 1024 * 1024

# Problems check_image() can report.
PROBLEM_UNREADABLE = "unreadable"
PROBLEM_NOT_IMAGE = "not_image"
PROBLEM_TOO_BIG = "too_big"


def image_extension(header):
    """The real type of an image from its first bytes: '.png', '.jpg', '.webp' or None.

    A file's name can say anything, so the content decides.
    """
    header = bytes(header or b"")
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if header.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return ".webp"
    return None


def check_image(size, header):
    """None if a picked file is usable, otherwise one of the PROBLEM_ values."""
    if not size or size < 0 or not header:
        return PROBLEM_UNREADABLE
    if size > MAX_IMAGE_BYTES:
        return PROBLEM_TOO_BIG
    if image_extension(header) is None:
        return PROBLEM_NOT_IMAGE
    return None


def safe_filename(name, extension=None):
    """A file name made only of letters, digits, '_' and '-' plus a known image extension.

    Used for pictures the user picks, so odd names (spaces, accents, very long
    names) can never cause trouble in profiles.xml or on disk.
    """
    stem, ext = os.path.splitext(os.path.basename(name or ""))
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_")[:40] or "picture"
    ext = (extension or ext).lower()
    if ext not in IMAGE_EXTENSIONS:
        ext = ".png"
    return stem + ext


def natural_key(text):
    """Sort key giving 'avatar2' < 'avatar10' (plain sorting puts 10 first)."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", text)]


def display_name(filename):
    """'avatar12.jpg' -> 'Avatar 12', 'my_cool-pic.png' -> 'My Cool Pic'."""
    base = os.path.splitext(filename)[0]
    match = re.match(r"^avatar[\s_-]*(\d+)$", base, re.IGNORECASE)
    if match:
        return "Avatar %d" % int(match.group(1))
    return base.replace("_", " ").replace("-", " ").title()


def list_images(names):
    """Filter to image files and sort them naturally."""
    images = [name for name in names if name.lower().endswith(IMAGE_EXTENSIONS)]
    return sorted(images, key=natural_key)


def set_profile_thumbnail(xml_bytes, profile_name, image_path):
    """Return (new_xml_bytes, found) with the profile's <thumbnail> updated.

    Creates the <thumbnail> element when the profile does not have one yet.
    ``found`` is False (and the XML unchanged) if no profile has that name.
    """
    root = ET.fromstring(xml_bytes)
    for profile in root.findall("profile"):
        name = profile.find("name")
        if name is None or (name.text or "").strip() != profile_name:
            continue
        thumb = profile.find("thumbnail")
        if thumb is None:
            thumb = ET.SubElement(profile, "thumbnail")
        thumb.set("pathversion", "1")
        thumb.text = image_path
        if hasattr(ET, "indent"):  # Python 3.9+
            ET.indent(root, space="    ", level=0)
        return ET.tostring(root, encoding="utf-8", xml_declaration=True), True
    return xml_bytes, False
