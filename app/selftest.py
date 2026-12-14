"""`Triton.exe --selftest <folder>`: converts generated sample files through the
real engines and writes PASS/FAIL lines to <folder>/selftest.txt.

The exe is windowed (no stdout), and a PyInstaller bundle can miss data files
that only matter at runtime, so this is how a build is checked end to end.
"""

from __future__ import annotations

import datetime as dt
import sys
import time
import traceback
from pathlib import Path

TR = "Çalışkan öğrenciler İstanbul'da şişman ğ ı"


def _samples(d: Path) -> dict[str, Path]:
    from docx import Document
    import openpyxl
    from odf.opendocument import OpenDocumentText
    from odf.text import H, P
    from PIL import Image
    from pptx import Presentation

    png = d / "resim.png"
    Image.new("RGB", (120, 80), (31, 143, 107)).save(png)

    doc = Document()
    doc.add_heading("Rapor", 1)
    doc.add_paragraph(TR)
    doc.save(str(d / "rapor.docx"))

    wb = openpyxl.Workbook()
    wb.active.append(["Ad", "Tarih"])
    wb.active.append(["Şebnem", dt.date(2026, 1, 2)])
    wb.save(d / "tablo.xlsx")

    prs = Presentation()
    prs.slides.add_slide(prs.slide_layouts[0]).shapes.title.text = "Sunum " + TR
    prs.save(str(d / "sunum.pptx"))

    odt = OpenDocumentText()
    odt.text.addElement(H(outlinelevel=1, text="Özet"))
    odt.text.addElement(P(text=TR))
    odt.save(str(d / "ozet.odt"))

    (d / "not.txt").write_bytes(TR.encode("cp1254"))
    (d / "veri.csv").write_bytes("Ad;Tutar\nŞebnem;12,5\n".encode("cp1254"))
    return {p.name: p for p in d.iterdir() if p.is_file()}


def run(folder: str) -> int:
    from app.core.converter_registry import convert_file
    import pymupdf

    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    report = work / "selftest.txt"
    lines: list[str] = []
    failed = 0

    def record(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failed
        failed += 0 if ok else 1
        lines.append(f"{'PASS' if ok else 'FAIL'} {name} {detail}".rstrip())
        report.write_text("\n".join(lines), encoding="utf-8")

    try:
        files = _samples(work)
    except Exception:  # noqa: BLE001
        record("build samples", False, traceback.format_exc())
        return 1

    def pdf_text(p: Path) -> str:
        with pymupdf.open(p) as d:
            return "".join(page.get_text() for page in d)

    jobs = [
        ("rapor.docx", "pdf", "Çalışkan"), ("tablo.xlsx", "pdf", "Şebnem"), ("sunum.pptx", "pdf", "Sunum"),
        ("ozet.odt", "pdf", "Çalışkan"), ("not.txt", "pdf", "şişman"), ("veri.csv", "pdf", "Şebnem"),
        ("resim.png", "jpg", None), ("resim.png", "pdf", None),
    ]
    for src_name, ext, needle in jobs:
        out = work / f"{Path(src_name).stem}_{Path(src_name).suffix[1:]}.{ext}"
        try:
            convert_file(files[src_name], out)
            ok = out.exists() and out.stat().st_size > 0
            if ok and ext == "pdf" and needle:
                ok = needle in pdf_text(out)
            record(f"{src_name} -> {ext}", ok)
        except Exception:  # noqa: BLE001
            record(f"{src_name} -> {ext}", False, traceback.format_exc().splitlines()[-1])

    # PyMuPDF engines: PDF rendering and the PDF -> Word reader/writer
    try:
        pdf = work / "rapor_docx.pdf"
        convert_file(pdf, work / "rapor_pdf.docx")
        from docx import Document

        back = " ".join(p.text for p in Document(str(work / "rapor_pdf.docx")).paragraphs)
        record("pdf -> docx (PyMuPDF + python-docx)", "Çalışkan" in back, "" if "Çalışkan" in back else "text lost")
        convert_file(pdf, work / "rapor_pdf.png")
        record("pdf -> png (PyMuPDF)", (work / "rapor_pdf.png").stat().st_size > 0)
    except Exception:  # noqa: BLE001
        record("pdf -> docx / png", False, traceback.format_exc().splitlines()[-1])

    _check_video_download(record, work)

    _check_translations(record)

    if sys.platform == "win32":
        _check_shell_integration(record, work)

    lines.append(f"DONE failed={failed}")
    report.write_text("\n".join(lines), encoding="utf-8")
    return 1 if failed else 0


def _check_video_download(record, work: Path) -> None:
    """yt-dlp loads its site extractors lazily, so a bundle can ship without
    them and still start. Offline by default; set TRITON_SELFTEST_URL to a
    video link to also run a real download through Triton's FFmpeg."""
    import os

    try:
        from yt_dlp.extractor import gen_extractor_classes

        names = {ie.ie_key() for ie in gen_extractor_classes()}
        missing = [n for n in ("Youtube", "Instagram", "TikTok") if n not in names]
        record("yt-dlp extractors", not missing, f"missing: {missing}" if missing else f"({len(names)})")
    except Exception:  # noqa: BLE001
        record("yt-dlp extractors", False, traceback.format_exc().splitlines()[-1])

    url = os.environ.get("TRITON_SELFTEST_URL")
    if not url:
        return
    try:
        from app.core import video_download

        res = video_download.download(url, work / "video", video_download.QUALITIES[6][1])
        ok = bool(res.path and res.path.exists() and res.path.stat().st_size > 0)
        record("video download (yt-dlp + FFmpeg)", ok, res.path.name if res.path else "no file")
    except Exception:  # noqa: BLE001
        record("video download (yt-dlp + FFmpeg)", False, traceback.format_exc().splitlines()[-1])


def _check_translations(record) -> None:
    """Both languages carry the same keys, and every key still has a string.

    `t()` falls back to the key itself when a lookup misses, so a dropped entry
    ships as "btn_add_files" printed on a button rather than as a crash.
    """
    from app import i18n

    only_tr = sorted(set(i18n._TR) - set(i18n._EN))
    only_en = sorted(set(i18n._EN) - set(i18n._TR))
    record("translations match", not (only_tr or only_en), ", ".join(only_tr + only_en))

    echoed = sorted(k for table in (i18n._TR, i18n._EN) for k, v in table.items() if k == v)
    record("translations have text", not echoed, ", ".join(echoed))

    if not getattr(sys, "frozen", False):  # a bundle has no source tree to scan
        import re

        used: set[str] = set()
        for path in Path(__file__).resolve().parent.rglob("*.py"):
            if path.name == "i18n.py":
                continue
            source = path.read_text(encoding="utf-8")
            used |= set(re.findall(r"""\bt\(\s*["']([a-z0-9_]+)["']""", source))
            for stem in re.findall(r"""\btn\(\s*["']([a-z0-9_]+)["']""", source):
                used |= {f"{stem}_one", f"{stem}_other"}
        missing = sorted(k for k in used if k not in i18n._TR)
        record("every key used has a translation", not missing, ", ".join(missing))


def _check_shell_integration(record, work: Path) -> None:
    """The Explorer menu, the hotkey and the hand-off between processes.

    These lean on winreg, ctypes and comtypes, which a frozen build can easily
    leave out, so each one is exercised for real -- on a made-up extension and
    a throwaway socket, never on the user's own settings.
    """
    from app.shell import hotkeys, ipc, registry

    combo = "ctrl+alt+t"
    expected = (hotkeys.MOD_CONTROL | hotkeys.MOD_ALT | hotkeys.MOD_NOREPEAT, ord("T"))
    record("hotkey parsing", hotkeys.parse(combo) == expected and hotkeys.label(combo) == "Ctrl+Alt+T")

    ext = "tritonselftest"
    try:
        registry.write_verb(ext)
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry._verb_path(ext) + r"\command") as key:
            written = winreg.QueryValueEx(key, None)[0]
        # the command is written into the report too: it is what Explorer will run
        record("explorer menu registration", written == registry.launch_command("--quick", "%1"), written)
    except Exception:  # noqa: BLE001
        record("explorer menu registration", False, traceback.format_exc().splitlines()[-1])
    finally:
        registry.delete_verb(ext)

    try:
        received: list = []
        # its own endpoint file: a real agent may be running and must not be hijacked
        endpoint = work / "selftest.endpoint"
        server = ipc.Server(lambda action, payload: received.append((action, payload.get("paths"))), endpoint)
        try:
            delivered = ipc.send("open", endpoint=endpoint, paths=["C:/x.png"])
            for _ in range(40):
                if received:
                    break
                time.sleep(0.05)
        finally:
            server.close()
        record("hand-off between windows", delivered and received == [("open", ["C:/x.png"])])
    except Exception:  # noqa: BLE001
        record("hand-off between windows", False, traceback.format_exc().splitlines()[-1])

    try:
        from app.shell import explorer

        record("explorer selection reader", isinstance(explorer.selected_paths(), list))
    except Exception:  # noqa: BLE001
        record("explorer selection reader", False, traceback.format_exc().splitlines()[-1])

    try:
        from app.ui import quick_window  # noqa: F401

        record("quick window module", True)
    except Exception:  # noqa: BLE001
        record("quick window module", False, traceback.format_exc().splitlines()[-1])


if __name__ == "__main__":
    sys.exit(run(sys.argv[1]))
