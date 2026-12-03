import hashlib
import os
import sys
import unittest
import zipfile

from helpers import ROOT

sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_repo  # noqa: E402

try:
    from PIL import Image
except ImportError:  # Pillow is optional
    Image = None


class BuildToolTests(unittest.TestCase):
    def test_all_addons_validate(self):
        for addon_id in build_repo.addon_dirs():
            self.assertEqual(build_repo.validate(addon_id), [], addon_id)

    def test_expected_addons_present(self):
        self.assertEqual(build_repo.addon_dirs(), [
            "repository.theonestopteam", "script.avatar.selector",
            "service.the.edl.skipper", "service.the.playback.watcher"])

    def test_committed_output_is_up_to_date(self):
        # Fails after editing an addon until `python tools/build_repo.py` is run.
        self.assertEqual(build_repo.sync(build_repo.collect_outputs(build_repo.addon_dirs()), check=True), [])

    def test_builds_are_deterministic(self):
        for addon_id in build_repo.addon_dirs():
            self.assertEqual(build_repo.build_zip_bytes(addon_id), build_repo.build_zip_bytes(addon_id))

    def test_checksum_matches_addons_xml(self):
        outputs = build_repo.collect_outputs(build_repo.addon_dirs())
        xml = outputs[os.path.join(build_repo.ZIPS_DIR, "addons.xml")]
        md5 = outputs[os.path.join(build_repo.ZIPS_DIR, "addons.xml.md5")]
        self.assertEqual(md5, hashlib.md5(xml).hexdigest().encode())
        self.assertEqual(len(md5), 32)
        self.assertNotIn(b"\r", xml)

    def test_addons_xml_is_well_formed_and_repo_entry_is_valid(self):
        import xml.etree.ElementTree as ET
        root = ET.fromstring(build_repo.build_addons_xml(build_repo.addon_dirs()))
        ids = [a.get("id") for a in root.findall("addon")]
        self.assertEqual(len(ids), 4)
        repo = next(a for a in root.findall("addon") if a.get("id") == build_repo.REPO_ADDON_ID)
        self.assertEqual([e.get("point") for e in repo.findall("extension")][0], "xbmc.addon.repository")
        urls = [e.text for e in repo.iter() if e.text and e.text.startswith("http") and "raw.githubusercontent" in e.text]
        self.assertEqual(len(urls), 3)
        self.assertTrue(all("/main/" in u and "/master/" not in u for u in urls))

    def test_zip_layout(self):
        import io
        for addon_id in build_repo.addon_dirs():
            with zipfile.ZipFile(io.BytesIO(build_repo.build_zip_bytes(addon_id))) as archive:
                names = archive.namelist()
                self.assertIn(addon_id + "/addon.xml", names)
                self.assertTrue(all(n.startswith(addon_id + "/") for n in names))
                self.assertFalse([n for n in names if "screenshots/" in n or "__pycache__" in n])
                for name in names:
                    if name.endswith((".xml", ".py", ".po")):
                        self.assertNotIn(b"\r", archive.read(name), name)

    def test_zips_with_different_compression_count_as_equal(self):
        import io
        data = build_repo.build_zip_bytes("service.the.edl.skipper")
        with zipfile.ZipFile(io.BytesIO(data)) as source:
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as target:
                for name in source.namelist():
                    target.writestr(name, source.read(name))
        self.assertNotEqual(buffer.getvalue(), data)
        self.assertTrue(build_repo.zips_equivalent(buffer.getvalue(), data))
        self.assertFalse(build_repo.zips_equivalent(b"not a zip", data))

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_asset_images_are_sane(self):
        for addon_id in build_repo.addon_dirs():
            base = os.path.join(build_repo.ADDONS_DIR, addon_id)
            with Image.open(os.path.join(base, "icon.png")) as icon:
                self.assertEqual(icon.size[0], icon.size[1], addon_id)
            self.assertLessEqual(os.path.getsize(os.path.join(base, "icon.png")), 600 * 1024)
            with Image.open(os.path.join(base, "fanart.jpg")) as fanart:
                self.assertEqual(fanart.format, "JPEG")
                self.assertAlmostEqual(fanart.size[0] / fanart.size[1], 16 / 9, places=2, msg=addon_id)

    def test_index_page_lists_only_the_repository_zip_the_way_kodi_reads_links(self):
        # Kodi's file browser reads '<a href="...">' links (href first), one per line.
        import re
        outputs = build_repo.collect_outputs(build_repo.addon_dirs())
        page = outputs[os.path.join(build_repo.DOCS_DIR, "index.html")].decode("utf-8")
        links = []
        for line in page.splitlines():
            match = re.search(r'<a href="([^"]*)"[^>]*>(.*)</a>', line)
            if match:
                links.append(match.group(1))
        zips = [os.path.basename(p) for p in outputs if os.path.dirname(p) == build_repo.DOCS_DIR and p.endswith(".zip")]
        self.assertEqual(len(zips), 1)
        self.assertEqual(links, zips)
        self.assertEqual(page.count("<a "), 1, "any other link would appear as a bogus entry in Kodi")
        self.assertIn(os.path.join(build_repo.DOCS_DIR, ".nojekyll"), outputs)


if __name__ == "__main__":
    unittest.main()
