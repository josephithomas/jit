"""Tests for Titus Recovery Software core logic, reclaim bridge, chatbot, and headless UI."""

import json
import os
import tempfile
import unittest

from recovery_app.core.chatbot_service import RecoveryChatbotService, RecoveryContext
from recovery_app.core.models import (
    FoundFile,
    ScanMedia,
    ScanStats,
    SearchQuery,
    ValidationStatus,
    category_index,
    filter_and_sort_files,
    format_bytes,
    parse_recycle_bin_i_file,
    resolve_recycle_bin_names,
    sanitize_recovery_name,
)
from recovery_app.core.python_carver import (
    create_demo_disk_image,
    format_hex_dump,
    read_sector_bytes,
    recover_item,
    scan_file_python,
)
from recovery_app.core.reclaim_bridge import (
    RecoveryEngine,
    export_scan_report_csv,
    export_scan_report_json,
    find_reclaim_binary,
    parse_reclaim_json_event,
)


class TestRecoveryModels(unittest.TestCase):
    def test_scan_media_categories(self):
        pics = ScanMedia.from_category_index(1)
        self.assertTrue(pics.allows_kind("png"))
        self.assertTrue(pics.allows_kind("jpg"))
        self.assertFalse(pics.allows_kind("pdf"))
        self.assertTrue(ScanMedia.ALL.allows_kind("pdf"))
        self.assertEqual(category_index("docx"), 2)
        self.assertEqual(category_index("mp4"), 5)

    def test_sanitize_recovery_name_handles_reserved_and_unsafe(self):
        self.assertEqual(sanitize_recovery_name("CON.txt"), "_CON.txt")
        self.assertEqual(sanitize_recovery_name("a/b:c*?.pdf"), "a_b_c__.pdf")
        self.assertEqual(sanitize_recovery_name("   "), "Recovered file")

    def test_format_bytes(self):
        self.assertEqual(format_bytes(512), "512 B")
        self.assertEqual(format_bytes(2048), "2.00 KiB")


class TestPythonCarverAndRecovery(unittest.TestCase):
    def test_demo_image_carve_and_non_overwriting_recover(self):
        with tempfile.TemporaryDirectory() as tmp:
            img_path = os.path.join(tmp, "demo.img")
            out_dir = os.path.join(tmp, "recovered")
            create_demo_disk_image(img_path)
            self.assertTrue(os.path.isfile(img_path))

            items, stats = scan_file_python(img_path, media=ScanMedia.ALL)
            kinds = [item.kind for item in items]
            self.assertEqual(kinds, ["png", "pdf", "wav", "docx", "sqlite"])
            self.assertEqual(stats.found_count, 5)
            self.assertEqual(items[0].validation, ValidationStatus.IMAGE_DECODED)

            # Recover first item twice -> second must get unique "(1)" suffix without overwriting
            first_out = recover_item(img_path, out_dir, items[0])
            second_out = recover_item(img_path, out_dir, items[0])
            self.assertNotEqual(first_out, second_out)
            self.assertTrue(os.path.isfile(first_out))
            self.assertTrue(os.path.isfile(second_out))
            with open(first_out, "rb") as fh:
                self.assertTrue(fh.read(8).startswith(b"\x89PNG\r\n\x1a\n"))

            # Verify recovered PNG is valid via Pillow if installed, and check PDF/WAV/DOCX/SQLite validity
            rec_dir = os.path.join(tmp, "all_recovered")
            for it in items:
                p = recover_item(img_path, rec_dir, it)
                if it.kind == "pdf":
                    with open(p, "rb") as fh:
                        pdf_data = fh.read()
                    self.assertIn(b"xref", pdf_data)
                    self.assertIn(b"startxref", pdf_data)
                    self.assertIn(b"Titus Recovery Software", pdf_data)
                elif it.kind == "wav":
                    import wave
                    with wave.open(p, "rb") as wf:
                        self.assertEqual(wf.getnchannels(), 1)
                        self.assertEqual(wf.getframerate(), 8000)
                        self.assertGreater(wf.getnframes(), 100)
                elif it.kind == "docx":
                    import zipfile
                    with zipfile.ZipFile(p, "r") as zf:
                        names = set(zf.namelist())
                        self.assertIn("[Content_Types].xml", names)
                        self.assertIn("_rels/.rels", names)
                        self.assertIn("word/document.xml", names)
                elif it.kind == "sqlite":
                    import sqlite3
                    conn = sqlite3.connect(p)
                    rows = conn.execute("SELECT note FROM recovered_notes").fetchall()
                    conn.close()
                    self.assertEqual(len(rows), 1)

            # Hex dump & sector read
            sector = read_sector_bytes(img_path, 0, 32)
            dump = format_hex_dump(sector, base_offset=0)
            self.assertIn("TITUS-DEMO-DISK-", dump)
            self.assertIn("IMAGE-V1", dump)
            self.assertTrue(dump.startswith("00000000"))

    def test_search_filter_and_sort(self):
        items = [
            FoundFile(index=1, offset=1024, size=5000, kind="jpg", validation=ValidationStatus.UNVERIFIED),
            FoundFile(index=2, offset=512, size=25000, kind="pdf", validation=ValidationStatus.STRUCTURE_CHECKED, original_name="report.pdf"),
            FoundFile(index=3, offset=4096, size=12000, kind="png", validation=ValidationStatus.IMAGE_DECODED),
        ]
        q_val = SearchQuery(validation_filter="VALIDATED", sort_by="size_desc")
        filtered = filter_and_sort_files(items, q_val)
        self.assertEqual([f.kind for f in filtered], ["pdf", "png"])

        q_text = SearchQuery(text="report")
        self.assertEqual([f.kind for f in filter_and_sort_files(items, q_text)], ["pdf"])

        items_with_dll = items + [
            FoundFile(index=4, offset=8192, size=150000, kind="dll"),
            FoundFile(index=5, offset=9000, size=512, kind="png"),
        ]
        q_useful = SearchQuery(hide_system_and_tiny=True, sort_by="offset")
        self.assertEqual([f.index for f in filter_and_sort_files(items_with_dll, q_useful)], [2, 1, 3])


class TestReclaimBridgeAndReports(unittest.TestCase):
    def test_parse_reclaim_json_events(self):
        ev_type, data = parse_reclaim_json_event(
            json.dumps({
                "event": "found",
                "offset": 4096,
                "size": 8192,
                "kind": "pdf",
                "validation": "MetadataChecked",
                "original_name": "deleted_notes.pdf",
                "resident_hex": "25504446",
                "ntfs": {"record_number": 42, "sequence_number": 3, "created": 1700000000},
                "extents": [[4096, 4096], [16384, 4096]],
            }),
            next_index=1,
            source_path="/dev/sdb1",
        )
        self.assertEqual(ev_type, "found")
        self.assertEqual(data.display_name, "deleted_notes.pdf")
        self.assertEqual(data.validation, ValidationStatus.METADATA_CHECKED)
        self.assertEqual(data.resident_data, b"%PDF")
        self.assertEqual(data.ntfs.record_number, 42)
        self.assertEqual(data.extents, [(4096, 4096), (16384, 4096)])

        p_type, p_val = parse_reclaim_json_event('{"event":"progress","bytes":1048576}', next_index=1)
        self.assertEqual((p_type, p_val), ("progress", 1048576))

    def test_engine_scan_and_export_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            img_path = os.path.join(tmp, "demo.img")
            create_demo_disk_image(img_path)
            engine = RecoveryEngine(auto_detect=False)
            items, stats = engine.scan(img_path)
            self.assertEqual(len(items), 5)

            rust_bin = find_reclaim_binary()
            if rust_bin:
                rust_engine = RecoveryEngine(reclaim_bin=rust_bin)
                rust_items, rust_stats = rust_engine.scan(img_path)
                self.assertGreaterEqual(len(rust_items), 4)
                self.assertIn("Reclaim Rust Engine", rust_stats.engine_name)
                rust_out_dir = os.path.join(tmp, "rust_recovered")
                recovered, failures = rust_engine.recover_items(img_path, rust_out_dir, rust_items)
                self.assertEqual(failures, [])
                self.assertEqual(len(recovered), len(rust_items))
                for p in recovered:
                    self.assertTrue(os.path.isfile(p))
                    self.assertGreater(os.path.getsize(p), 100)

            json_out = export_scan_report_json(os.path.join(tmp, "report.json"), img_path, items, stats)
            csv_out = export_scan_report_csv(os.path.join(tmp, "report.csv"), items)
            self.assertTrue(os.path.isfile(json_out))
            self.assertTrue(os.path.isfile(csv_out))


class TestChatbotService(unittest.TestCase):
    def test_offline_context_answers_and_actions(self):
        bot = RecoveryChatbotService(enable_remote_llm=False)
        found = FoundFile(index=1, offset=2048, size=10240, kind="png", validation=ValidationStatus.IMAGE_DECODED)
        ctx = RecoveryContext(
            source_path="/tmp/demo.img",
            dest_dir="/tmp/out",
            engine_name="Reclaim Rust Engine",
            found_files=[found],
            selected_file=found,
        )

        r1 = bot.ask("Show validated photos", ctx)
        action_ids = {a.action_id for a in r1.actions}
        self.assertIn("filter_category", action_ids)
        self.assertIn("filter_validation", action_ids)
        self.assertIn("select_validated", action_ids)

        r2 = bot.ask("Inspect selected file", ctx)
        self.assertIn("0x00000800", r2.text)
        self.assertIn("open_hex", {a.action_id for a in r2.actions})

        r3 = bot.ask("Explain SSD TRIM", ctx)
        self.assertIn("TRIM", r3.text)


try:
    import PyQt6.QtWidgets  # noqa: F401
    _HAS_PYQT6 = True
except ImportError:
    _HAS_PYQT6 = False


@unittest.skipUnless(_HAS_PYQT6, "PyQt6 not installed in base CI environment")
class TestHeadlessPyQtUI(unittest.TestCase):
    def test_main_window_has_all_bars_and_chatbot(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtWidgets import QApplication
        from recovery_app.ui.main_window import TitusRecoveryMainWindow

        app = QApplication.instance() or QApplication([])
        win = TitusRecoveryMainWindow(use_frameless_titlebar=False)
        self.assertEqual(win.windowTitle(), "Titus Recovery Software")
        self.assertIsNotNone(win.title_bar)
        self.assertIsNotNone(win.menu_bar)
        self.assertGreaterEqual(len(win.menu_bar.actions()), 6)
        self.assertIsNotNone(win.toolbar)
        self.assertIsNotNone(win.search_bar)
        self.assertIsNotNone(win.statusBar())
        self.assertIsNotNone(win.chatbot_panel)
        self.assertIsNotNone(win.results_table.verticalScrollBar())
        self.assertIsNotNone(win.results_table.horizontalScrollBar())
        self.assertIsNotNone(win.inspector.hex_view.verticalScrollBar())
        self.assertIsNotNone(win.chatbot_panel.scroll_area.verticalScrollBar())

        # Mount demo image and apply chatbot filter action
        with tempfile.TemporaryDirectory() as tmp:
            demo_path = os.path.join(tmp, "ui_demo.img")
            create_demo_disk_image(demo_path)
            win.mount_image_path(demo_path)
            self.assertEqual(win.source_path, demo_path)
            win._handle_chatbot_action("filter_category", {"category_index": 1})
            self.assertEqual(win.search_bar.category_combo.currentIndex(), 1)
            win._handle_chatbot_action("clear_filters", {})
            self.assertEqual(win.search_bar.category_combo.currentIndex(), 0)

        win.close()
        app.processEvents()


class TestPackagingAssets(unittest.TestCase):
    def test_windows_packaging_files_and_icons_exist(self):
        app_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "titus_recovery"))
        for fname in (
            "app_icon.ico",
            "app_icon.png",
            "Titus_Recovery_Software.spec",
            "Titus_Recovery_Software.iss",
            "build_recovery_release.bat",
            "run_recovery.py",
        ):
            fpath = os.path.join(app_dir, fname)
            self.assertTrue(os.path.isfile(fpath), f"Missing packaging file: {fname}")
            self.assertGreater(os.path.getsize(fpath), 0)

        with open(os.path.join(app_dir, "Titus_Recovery_Software.spec"), "r", encoding="utf-8") as fh:
            spec_text = fh.read()
        self.assertIn("Titus_Recovery_Software", spec_text)
        self.assertIn("app_icon.ico", spec_text)
        self.assertIn("uac_admin=True", spec_text)

        with open(os.path.join(app_dir, "Titus_Recovery_Software.iss"), "r", encoding="utf-8") as fh:
            iss_text = fh.read()
        self.assertIn("Titus_Recovery_Software_Setup", iss_text)
        self.assertIn("Titus_Recovery_Software.exe", iss_text)
        self.assertIn("PrivilegesRequired=admin", iss_text)

        from recovery_app.core.drive_discovery import is_admin
        self.assertIsInstance(is_admin(), bool)


class TestLayeredRecoveryFeatures(unittest.TestCase):
    def test_non_destructive_disk_imager_and_probe(self):
        from recovery_app.core.disk_imager import create_sector_image

        with tempfile.TemporaryDirectory() as tmp:
            src_img = os.path.join(tmp, "source.img")
            clone_img = os.path.join(tmp, "clone.img")
            create_demo_disk_image(src_img)
            rep = create_sector_image(src_img, clone_img, block_size=2048)
            self.assertEqual(rep.bytes_copied, os.path.getsize(src_img))
            self.assertEqual(rep.bad_sectors, [])
            self.assertGreater(rep.zero_ratio_percent, 0.0)

            eng = RecoveryEngine()
            probe = eng.probe_source(clone_img)
            self.assertEqual(probe["size"], os.path.getsize(clone_img))
            self.assertIn("filesystem", probe)

            items, _ = eng.scan(clone_img)
            grouped_out = os.path.join(tmp, "grouped")
            recovered, failures = eng.recover_items(clone_img, grouped_out, items, group_by_type=True)
            self.assertEqual(failures, [])
            self.assertTrue(any("Orphaned_Carved" in p for p in recovered))

    def test_virtual_raid_0_and_raid_5_degraded_reconstruction(self):
        from recovery_app.core.virtual_raid import RaidConfig, RaidLevel, VirtualRaidReader

        with tempfile.TemporaryDirectory() as tmp:
            # 3-disk RAID-5 with 64-byte stripes; disk1 is missing -> must reconstruct via XOR
            stripe = 64
            d0 = b"AAAA" * 16  # stripe 0 data (row 0, col 0 -> disk 0)
            d1 = b"BBBB" * 16  # stripe 1 data (row 0, col 1 -> disk 1)
            p0 = bytes(a ^ b for a, b in zip(d0, d1))  # parity on disk 2

            # Row 1: parity on disk 1, data2 on disk 2, data3 on disk 0
            d2 = b"CCCC" * 16
            d3 = b"DDDD" * 16
            p1 = bytes(a ^ b for a, b in zip(d2, d3))

            p_disk0 = os.path.join(tmp, "disk0.img")
            p_disk2 = os.path.join(tmp, "disk2.img")
            with open(p_disk0, "wb") as f0:
                f0.write(d0 + d3)
            with open(p_disk2, "wb") as f2:
                f2.write(p0 + d2)

            cfg = RaidConfig(
                level=RaidLevel.RAID5,
                members=[p_disk0, None, p_disk2],
                stripe_size=stripe,
            )
            with VirtualRaidReader(cfg) as reader:
                self.assertEqual(reader.total_size, stripe * 4)
                reconstructed = reader.read_at(0, stripe * 4)
                self.assertEqual(reconstructed, d0 + d1 + d2 + d3)

                assembled = os.path.join(tmp, "raid_virtual.img")
                reader.materialize_image(assembled)
                with open(assembled, "rb") as fh:
                    self.assertEqual(fh.read(), d0 + d1 + d2 + d3)


class TestExactFileRecovery(unittest.TestCase):
    def test_parse_recycle_bin_i_file_and_resolve_names(self):
        import struct

        win_path = "D:\\Docs\\MyThesis.docx\x00"
        encoded_path = win_path.encode("utf-16-le")
        i_payload = (
            struct.pack("<QQQ", 2, 123456, 133500000000000000)
            + struct.pack("<I", len(win_path))
            + encoded_path
        )
        self.assertEqual(parse_recycle_bin_i_file(i_payload), "MyThesis.docx")

        i_item = FoundFile(
            index=1,
            kind="bin",
            offset=4096,
            size=len(i_payload),
            validation=ValidationStatus.METADATA_CHECKED,
            original_name="$IABC123.docx",
            resident_data=i_payload,
        )
        r_item = FoundFile(
            index=2,
            kind="docx",
            offset=8192,
            size=45000,
            validation=ValidationStatus.METADATA_CHECKED,
            original_name="$RABC123.docx",
        )
        resolved = resolve_recycle_bin_names([i_item, r_item])
        self.assertEqual(resolved[1].original_name, "MyThesis.docx")
        self.assertEqual(resolved[1].display_name, "MyThesis.docx")

    def test_exact_first_sorting_prioritizes_fs_metadata(self):
        carved = FoundFile(
            index=1,
            kind="docx",
            offset=512,
            size=500000,
            validation=ValidationStatus.STRUCTURE_CHECKED,
            original_name=None,
        )
        exact_mft = FoundFile(
            index=2,
            kind="docx",
            offset=900000,
            size=18000,
            validation=ValidationStatus.METADATA_CHECKED,
            original_name="Contract_Final.docx",
        )
        self.assertEqual(carved.recovery_layer, "Raw Carved")
        self.assertEqual(exact_mft.recovery_layer, "FS Metadata")
        q = SearchQuery(sort_by="exact_first")
        self.assertEqual(q.sort_by, "exact_first")
        ordered = filter_and_sort_files([carved, exact_mft], q)
        self.assertEqual([f.index for f in ordered], [2, 1])

    def test_metadata_only_scan_fallback_and_rust_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            img_path = os.path.join(tmp, "demo.img")
            create_demo_disk_image(img_path)
            engine = RecoveryEngine(reclaim_bin=find_reclaim_binary())
            items, stats = engine.scan(
                img_path,
                media=ScanMedia.ALL,
                unused_only=True,
                metadata_only=True,
            )
            self.assertGreaterEqual(stats.total_bytes, 0)
            self.assertIsInstance(items, list)

    def test_exact_first_ranks_apps_and_docs_above_dll_noise_and_trimmed(self):
        dll_stub = FoundFile(
            index=1,
            kind="dll",
            offset=1024,
            size=25000,
            validation=ValidationStatus.METADATA_CHECKED,
            original_name="api-ms-win-core-file-l1-1-0.dll",
            integrity="intact",
        )
        trimmed_exe = FoundFile(
            index=2,
            kind="exe",
            offset=2048,
            size=4000000,
            validation=ValidationStatus.METADATA_CHECKED,
            original_name="WipedApp.exe",
            integrity="trimmed",
        )
        intact_exe = FoundFile(
            index=3,
            kind="exe",
            offset=4096,
            size=120000,
            validation=ValidationStatus.METADATA_CHECKED,
            original_name="WorkingTool.exe",
            folder_path="Users\\acer\\Downloads\\WorkingTool",
            integrity="intact",
        )
        ordered = filter_and_sort_files([dll_stub, trimmed_exe, intact_exe], SearchQuery(sort_by="exact_first"))
        self.assertEqual([f.index for f in ordered], [3, 1, 2])

        usable_q = SearchQuery(hide_system_and_tiny=True, hide_damaged=True)
        usable = filter_and_sort_files([dll_stub, trimmed_exe, intact_exe], usable_q)
        self.assertEqual([f.index for f in usable], [3])

    def test_preserve_folders_recovery_keeps_exe_and_sibling_dll_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            img_path = os.path.join(tmp, "source.bin")
            dest_dir = os.path.join(tmp, "recovered")
            exe_bytes = b"MZ" + b"\x00" * 58 + b"\x40\x00\x00\x00PE\x00\x00" + b"\x01\x00" + b"\x00" * 20
            dll_bytes = b"MZ" + b"\x00" * 58 + b"\x40\x00\x00\x00PE\x00\x00" + b"\x01\x00" + b"\x20\x00" + b"\x00" * 18
            with open(img_path, "wb") as fh:
                fh.write(exe_bytes + dll_bytes)

            items = [
                FoundFile(
                    index=1,
                    kind="exe",
                    offset=0,
                    size=len(exe_bytes),
                    validation=ValidationStatus.UNVERIFIED,
                    original_name="MyApp.exe",
                    folder_path="Users\\acer\\..\\Downloads\\MyApp",
                    resident_data=exe_bytes,
                    integrity="intact",
                ),
                FoundFile(
                    index=2,
                    kind="dll",
                    offset=len(exe_bytes),
                    size=len(dll_bytes),
                    validation=ValidationStatus.UNVERIFIED,
                    original_name="helper.dll",
                    folder_path="Users\\acer\\..\\Downloads\\MyApp",
                    resident_data=dll_bytes,
                    integrity="intact",
                ),
            ]
            engine = RecoveryEngine(auto_detect=False)
            rec, failures = engine.recover_items(
                img_path,
                dest_dir,
                items,
                preserve_folders=True,
            )
            self.assertEqual(failures, [])
            self.assertEqual(len(rec), 2)
            expected_dir = os.path.join(dest_dir, "Users", "acer", "Downloads", "MyApp")
            self.assertTrue(os.path.isfile(os.path.join(expected_dir, "MyApp.exe")))
            self.assertTrue(os.path.isfile(os.path.join(expected_dir, "helper.dll")))

    def test_parse_reclaim_json_event_with_folder_and_integrity(self):
        ev, item = parse_reclaim_json_event(
            json.dumps({
                "event": "found",
                "offset": 8192,
                "size": 102400,
                "kind": "docx",
                "validation": "MetadataChecked",
                "original_name": "Report.docx",
                "folder_path": "Users\\acer\\Documents",
                "integrity": "intact",
            }),
            next_index=1,
            source_path="\\\\.\\C:",
        )
        self.assertEqual(ev, "found")
        self.assertEqual(item.folder_path, "Users\\acer\\Documents")
        self.assertEqual(item.integrity, "intact")
        self.assertEqual(item.integrity_label, "Intact (Verified)")
        self.assertFalse(item.is_damaged)


if __name__ == "__main__":
    unittest.main()
