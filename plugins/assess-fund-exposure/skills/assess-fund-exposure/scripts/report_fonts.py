"""Register embeddable fonts for the three-part report and route uncovered characters to a fallback."""
from pathlib import Path
from xml.sax.saxutils import escape

_MAIN = [  # regular, bold, mono
    ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf",
     "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans-Bold.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "Arial Bold.ttf",
     "/System/Library/Fonts/Supplemental/Courier New.ttf"),
    ("C:/Windows/Fonts/arial.ttf", "arialbd.ttf", "C:/Windows/Fonts/cour.ttf"),
]
# TrueType-outline fonts with wide coverage. CFF-based OpenType (e.g. Noto CJK .ttc) cannot be embedded by ReportLab.
_WIDE = [
    ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0),
    ("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", 0),
    ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
    ("/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf", 0),
    ("C:/Windows/Fonts/msyh.ttc", 0),
]
# Adobe Asian fonts built into ReportLab; viewers supply the glyphs.
_CID = [("STSong-Light", lambda c: 0x3000 <= c <= 0x303F or 0x3400 <= c <= 0x9FFF or 0xF900 <= c <= 0xFAFF
         or 0xFF00 <= c <= 0xFFEF),
        ("HeiseiMin-W3", lambda c: 0x3040 <= c <= 0x30FF),
        ("HYSMyeongJo-Medium", lambda c: 0xAC00 <= c <= 0xD7AF or 0x1100 <= c <= 0x11FF)]


class Fonts:
    def __init__(self, text):
        from reportlab.lib.fonts import addMapping
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        from reportlab.pdfbase.ttfonts import TTFont

        self.regular, self.bold, self.mono = "Helvetica", "Helvetica-Bold", "Courier"
        self._covered = None
        for regular, bold, mono in _MAIN:
            bold_path = Path(regular).with_name(bold)
            if Path(regular).is_file() and bold_path.is_file():
                pdfmetrics.registerFont(TTFont("ReportSans", regular))
                pdfmetrics.registerFont(TTFont("ReportSans-Bold", str(bold_path)))
                self.regular, self.bold = "ReportSans", "ReportSans-Bold"
                if Path(mono).is_file():
                    pdfmetrics.registerFont(TTFont("ReportMono", mono))
                    self.mono = "ReportMono"
                main = pdfmetrics.getFont("ReportSans").face.charToGlyph.keys()
                both = pdfmetrics.getFont("ReportSans-Bold").face.charToGlyph.keys()
                self._covered = set(main) & set(both)
                break
        addMapping(self.regular, 0, 0, self.regular)
        addMapping(self.regular, 1, 0, self.bold)
        addMapping(self.regular, 0, 1, self.regular)
        addMapping(self.regular, 1, 1, self.bold)
        self.route = {}
        needed = sorted({ord(c) for c in text if not self.covers(ord(c))})
        wide = []
        for i, (path, index) in enumerate(_WIDE):
            if needed and Path(path).is_file():
                name = f"ReportWide{i}"
                try:
                    pdfmetrics.registerFont(TTFont(name, path, subfontIndex=index))
                except Exception:
                    continue
                wide.append((name, set(pdfmetrics.getFont(name).face.charToGlyph.keys())))
        missing = []
        for code in needed:
            name = next((n for n, cover in wide if code in cover), None)
            if name is None:
                name = next((n for n, test in _CID if test(code)), None)
                if name and name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(UnicodeCIDFont(name))
            if name is None:
                missing.append(chr(code))
            else:
                self.route[code] = name
        if missing:
            raise ValueError("No available font covers these report characters: " + " ".join(sorted(set(missing))[:20])
                             + ". Install a TrueType font such as DejaVu Sans or translate the passage with a label.")

    def covers(self, code):
        if code in (9, 10, 13):
            return True
        if self._covered is None:
            try:
                chr(code).encode("cp1252")
                return True
            except UnicodeEncodeError:
                return False
        return code in self._covered

    def markup(self, text):
        """Escape plain text and wrap uncovered runs in a fallback font tag."""
        out, run, run_font = [], [], None

        def flush():
            if run:
                chunk = escape("".join(run))
                out.append(f'<font name="{run_font}">{chunk}</font>' if run_font else chunk)
                run.clear()
        for ch in text:
            font = self.route.get(ord(ch))
            if font != run_font:
                flush()
                run_font = font
            run.append(ch)
        flush()
        return "".join(out)
