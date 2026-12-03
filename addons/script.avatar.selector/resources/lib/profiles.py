# -*- coding: utf-8 -*-
"""Pure helpers for Avatar Selector (no Kodi dependencies)."""
import os
import re
import xml.etree.ElementTree as ET

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")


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
