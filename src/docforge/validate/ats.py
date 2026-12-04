"""Local, deterministic ATS checks. No documents are sent to external services.

These checks establish extractability and flag common parsing hazards, not a
vendor-specific ATS score. Thresholds and supported conventions are documented
in docs/packs/curriculum/ats-checklist.md.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

import pypdf
from docx import Document
from docx.oxml.ns import qn
from docx.text.run import Run
from lxml import html
from pypdf.generic import ArrayObject, ContentStream, DictionaryObject, IndirectObject

from docforge.models.document import DocumentIR, ValidationIssue, ValidationReport
from docforge.profiles import profile_for
from docforge.project import find_project_root
from docforge.renderers.base import DraftError, markdown_to_html, parse_draft_markdown
from docforge.sources import document_markdown

MAX_FILE_BYTES = 2_000_000
MIN_ORDERED_COVERAGE = 0.98
CONTACT_PREFIX_WORDS = 120
ZERO_WIDTH = {"\u034f", "\u115f", "\u1160", "\u3164", "\uffa0"} | {
    chr(value) for value in range(0xFE00, 0xFE10)
}

# Exact aliases keep section classification predictable in both languages.
SECTION_ALIASES = {
    "summary": {"profile", "professional profile", "summary", "professional summary",
                "perfil", "perfil profesional", "resumen", "resumen profesional"},
    "skills": {"skills", "technical skills", "core competencies", "competencies",
               "competencias", "competencias clave", "habilidades", "habilidades técnicas"},
    "experience": {"experience", "professional experience", "work experience", "employment history",
                   "experiencia", "experiencia profesional", "experiencia laboral"},
    "education": {"education", "education & languages", "education and languages",
                  "educación", "formación", "formación académica", "formación e idiomas"},
    "languages": {"languages", "idiomas"},
    "certifications": {"certifications", "certificates", "certificaciones"},
    "projects": {"projects", "selected projects", "proyectos"},
}
CAREER_GROUPS = {"earlier career", "previous experience", "experiencia anterior"}
MONTH = (r"(?:january|february|march|april|may|june|july|august|september|october|november|december|"
         r"jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|enero|febrero|marzo|abril|mayo|junio|"
         r"julio|agosto|septiembre|octubre|noviembre|diciembre|ene|abr|ago|dic)\.?")
DATE = re.compile(
    rf"\b(?:{MONTH}\s+(?:de\s+)?(?:19|20)\d{{2}}|(?:19|20)\d{{2}}[-/](?:0[1-9]|1[0-2])|"
    r"(?:0?[1-9]|1[0-2])/(?:19|20)\d{2}|(?:19|20)\d{2}|present|current|actualidad|presente|actual)\b",
    re.IGNORECASE,
)
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.IGNORECASE)
PHONE = re.compile(r"(?<!\w)\+?\d[\d ().-]{6,}\d(?!\w)")
LINKEDIN = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[^\s|•<>]+", re.IGNORECASE)
URL = re.compile(r"(?:https?://|(?:www\.)?(?:linkedin|github)\.com/)[^\s<>]+", re.IGNORECASE)


def _issue(report, rule, message, level="error", **details):
    report.issues.append(ValidationIssue(
        level=level, rule=f"ats_{rule}", message=message, details=details or None,
    ))
    if level == "error":
        report.is_valid = False


def _tokens(text):
    # Ligatures and typographic punctuation differ between the two renderers. pdftotext also
    # drops the hyphen of a compound broken across lines, so compounds count as one word.
    text = re.sub(r"(?<=\w)[-\u00ad\u2010\u2011](?:\n\s*)?(?=\w)", "", text)
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())


def _compact(text):
    """Contact value without scheme, whitespace or hyphens, to recognize it when wrapped."""
    return re.sub(r"https?://|[\s\-\u00ad]", "", text.casefold())


def _plain(node):
    """Keep inline word boundaries and separate blocks, excluding HTML comments."""
    pieces = [node.text or ""]
    for child in node:
        if isinstance(child.tag, str):
            block = child.tag in {"p", "div", "section", "li", "br", "td", "th", "tr",
                                  "h1", "h2", "h3", "h4", "h5", "h6", "pre"}
            pieces.extend([" " if block else "", _plain(child), " " if block else ""])
        pieces.append(child.tail or "")
    return "".join(pieces)


def _root(ir):
    root = find_project_root(ir.source_file.parent) if ir.source_file else None
    return html.fragment_fromstring(
        markdown_to_html(
            document_markdown(ir, root),
            diagram_style=ir.frontmatter.diagram_style,
            icon_theme=ir.frontmatter.icon_theme,
        ),
        create_parent="div",
    )


def _expected_text(ir, root):
    fm = ir.frontmatter
    profile = profile_for(ir)
    header = [fm.title, fm.subtitle or ""]
    contact = fm.contact or {}
    header.extend(str(contact[k]) for k in profile.ats_contact_keys if contact.get(k))
    if profile.recipient:
        header.extend([getattr(fm, "target_company", "") or "", getattr(fm, "target_role", "") or ""])
    return "\n".join(header + [_plain(root)])


def _ordered_coverage(expected, extracted):
    source, output = _tokens(expected), _tokens(extracted)
    if not source:
        return 0.0
    matched = sum(m.size for m in SequenceMatcher(None, source, output, autojunk=False).get_matching_blocks())
    return matched / len(source)


def _content(node):
    return any((element.tag == qn("w:t") and bool(element.text))
               or element.tag in {qn("w:drawing"), qn("w:pict")}
               for element in node.iter())


def _on(element):
    return element is not None and element.get(qn("w:val"), "true").lower() not in {"false", "0", "off"}


def _style_chain(style):
    seen = set()
    while style is not None and style.style_id not in seen:
        seen.add(style.style_id)
        yield style
        style = style.base_style


def _numbering(paragraph):
    properties = [paragraph._p.pPr] + [s.element.pPr for s in _style_chain(paragraph.style)]
    for prop in properties:
        if prop is not None and prop.numPr is not None and prop.numPr.numId is not None:
            num_id = prop.numPr.numId.val
            if num_id == 0:
                return False
            numbering = paragraph.part.numbering_part.element
            nums = numbering.xpath(f'w:num[@w:numId="{num_id}"]')
            if not nums:
                return False
            abstract_id = nums[0].abstractNumId.val
            return bool(numbering.xpath(f'w:abstractNum[@w:abstractNumId="{abstract_id}"]/w:lvl/w:numFmt'))
    return False


def _walk_pdf(value, seen=None):
    """Visit the reachable PDF graph, including actions in annotations/name trees."""
    seen = seen if seen is not None else set()
    if isinstance(value, IndirectObject):
        key = (value.idnum, value.generation)
        if key in seen:
            return
        seen.add(key)
        value = value.get_object()
    if isinstance(value, DictionaryObject):
        yield value
        for item in value.values():
            yield from _walk_pdf(item, seen)
    elif isinstance(value, (list, ArrayObject)):
        for item in value:
            yield from _walk_pdf(item, seen)


def _pdf_stream_hidden(stream, reader, resources, seen=None, state=(0, 1.0, False, 12.0)):
    """Inspect text rendering state, also inside Form XObjects."""
    seen = seen if seen is not None else set()
    resources = resources.get_object() if isinstance(resources, IndirectObject) else resources
    mode, alpha, white, size = state
    stack = []
    for args, operator in ContentStream(stream, reader).operations:
        if operator == b"q":
            stack.append((mode, alpha, white, size))
        elif operator == b"Q" and stack:
            mode, alpha, white, size = stack.pop()
        elif operator == b"Tr":
            mode = int(args[0])
        elif operator == b"Tf":
            size = abs(float(args[1]))
        elif operator == b"rg":
            white = all(float(v) >= 0.99 for v in args)
        elif operator == b"g":
            white = float(args[0]) >= 0.99
        elif operator == b"k":
            white = all(float(v) <= 0.01 for v in args)
        elif operator == b"gs":
            states = resources.get("/ExtGState", {})
            states = states.get_object() if isinstance(states, IndirectObject) else states
            graphic_state = states.get(args[0])
            if graphic_state is not None:
                alpha = float(graphic_state.get_object().get("/ca", alpha))
        elif operator in {b"Tj", b"TJ", b"'", b'"'}:
            if mode in {3, 7} or alpha <= 0.01 or white or size <= 1:
                return True
        elif operator == b"Do":
            objects = resources.get("/XObject", {})
            objects = objects.get_object() if isinstance(objects, IndirectObject) else objects
            form = objects.get(args[0])
            if form is not None:
                form = form.get_object()
                if form.get("/Subtype") == "/Form" and id(form) not in seen:
                    seen.add(id(form))
                    if _pdf_stream_hidden(form, reader, form.get("/Resources", resources), seen,
                                          (mode, alpha, white, size)):
                        return True
    return False


class ATSValidator:
    """Checks CVs and letters; generic documents are explicitly excluded."""

    def validate_package(self, draft_path: Path, output_dir: Path | None = None) -> ValidationReport:
        report = ValidationReport(target_path=draft_path, is_valid=True)
        try:
            root = find_project_root(draft_path.parent)
            ir = parse_draft_markdown(draft_path, root=root)
        except (OSError, ValueError) as error:
            _issue(report, "draft", f"Cannot read draft: {error}")
            return report
        directory = output_dir or draft_path.parent
        self.check(ir, directory / f"{draft_path.stem}.pdf", directory / f"{draft_path.stem}.docx", report)
        return report

    def check(self, ir: DocumentIR, pdf_path: Path, docx_path: Path, report: ValidationReport) -> None:
        profile = profile_for(ir)
        if not profile.checks.ats:
            return
        try:
            root = _root(ir)
        except DraftError as error:
            # A draft that cannot be rendered is already reported by the diagram
            # checks; this pass must not die with a traceback.
            if not any(issue.message == str(error) for issue in report.issues):
                _issue(report, "diagram_syntax", str(error))
            return
        expected = _expected_text(ir, root)
        self._text_safety(expected, report, "draft")
        self._html_hidden(root, report)
        if profile.ats_sections_and_jobs:
            self._sections_and_jobs(root, report)
        for path, extractor in ((pdf_path, self._pdf), (docx_path, self._docx)):
            if not path.is_file():
                _issue(report, "missing_artifact", f"{path.name} is missing; build both formats first")
                continue
            if not path.name.isascii() or re.search(r"\s", path.name):
                _issue(report, "filename", f"{path.suffix} file name must be ASCII without spaces")
            if path.stat().st_size > MAX_FILE_BYTES:
                _issue(report, "file_size", f"{path.suffix} exceeds the conservative 2 MB limit")
                continue
            try:
                extracted = extractor(path, root, report)
            except Exception as error:
                _issue(report, "integrity", f"Cannot inspect {path.suffix}: {error}")
                continue
            if extracted is None:
                continue
            self._text_safety(extracted, report, path.suffix)
            coverage = _ordered_coverage(expected, extracted)
            if coverage < MIN_ORDERED_COVERAGE:
                _issue(report, "reading_order", f"{path.suffix}: only {coverage:.1%} of draft words "
                       "were extracted in order (minimum 98%)", coverage=coverage)
            self._contacts(ir, extracted, path.suffix, report)

    def _text_safety(self, text, report, source):
        if any(unicodedata.category(char) == "Cf" or char in ZERO_WIDTH for char in text):
            _issue(report, "zero_width", f"{source}: invisible format or zero-width characters detected")
        # Mixed Latin/Greek/Cyrillic words are a spoofing signal; accented Latin is valid.
        for word in re.findall(r"[^\W\d_]+", text):
            scripts = {unicodedata.name(char, "").split(" ")[0] for char in word}
            stylized = any(unicodedata.name(char, "").startswith(("MATHEMATICAL", "FULLWIDTH")) for char in word)
            if ("LATIN" in scripts and scripts & {"CYRILLIC", "GREEK"}) or stylized:
                _issue(report, "homoglyph", f"{source}: mixed-script or stylized word may contain homoglyphs")
                break
        words = _tokens(text)
        repeated_phrase = re.search(r"\b(\w+(?: \w+){0,5}) (?:\1 ){5,}\1\b", " ".join(words))
        counts = Counter(w for w in words if len(w) >= 4)
        if repeated_phrase or any(count >= 15 and count / max(len(words), 1) > 0.12 for count in counts.values()):
            _issue(report, "keyword_stuffing", f"{source}: excessive word or phrase repetition detected")

    def _html_hidden(self, root, report):
        for node in root.iter():
            if not isinstance(node.tag, str):
                continue
            style = re.sub(r"\s+", "", node.get("style", "").lower())
            if node.get("href", "").startswith(("http://", "https://")) and not node.get("href").isascii():
                _issue(report, "url_ascii", "Draft contains a non-ASCII link target; verify autofill", "warning")
            if (_plain(node).strip() and ("hidden" in node.attrib or node.tag in {"script", "style"}
                    or re.search(r"display:none|visibility:(?:hidden|collapse)|color:transparent|"
                                 r"opacity:0(?:[;!]|$)|font-size:0(?:px|pt|em|;|$)", style))):
                _issue(report, "hidden_text", "Draft contains hidden HTML content")
                break

    def _contacts(self, ir, text, source, report):
        # Keep the original characters for email/URL regexes and allow wrapped URLs.
        prefix = " ".join(text.split()[:CONTACT_PREFIX_WORDS])
        contact = ir.frontmatter.contact or {}
        for key, pattern in (("email", EMAIL), ("phone", PHONE), ("linkedin", LINKEDIN)):
            declared = str(contact.get(key) or "")
            matches = pattern.findall(prefix)
            valid = bool(matches)
            if key == "phone":
                matches = [m for m in matches if 7 <= len(re.sub(r"\D", "", m)) <= 15]
                valid = bool(matches)
                if declared:
                    digits = re.sub(r"\D", "", declared)
                    valid = any(re.sub(r"\D", "", m) == digits for m in matches)
            elif declared:
                valid = any(m.casefold().rstrip(".,;") == declared.casefold().removeprefix("https://").removeprefix("http://").rstrip(".,;")
                            or m.casefold().rstrip(".,;") == declared.casefold().rstrip(".,;") for m in matches)
                if not valid and _compact(declared) in _compact(prefix):
                    # pdftotext drops the hyphen where a URL breaks; other parsers may split it.
                    valid = True
                    _issue(report, "contact_wrapped", f"{source}: {key} is split across lines; "
                           "keep it on one line so parsers read it whole", "warning")
            if not valid:
                # Declared data that cannot be read is a defect; not everyone has every field.
                expected_in_cv = key in profile_for(ir).required_contacts
                level = "error" if declared or expected_in_cv else "warning"
                _issue(report, "contact", f"{source}: {key} must be detectable in the first 120 words", level)
        urls = URL.findall(text) + [str(contact[k]) for k in ("linkedin", "github") if contact.get(k)]
        if any(not url.isascii() for url in urls):
            _issue(report, "url_ascii", f"{source}: non-ASCII URL; verify autofill or use a percent-encoded URL", "warning")

    def _pdf(self, path, root, report):
        reader = pypdf.PdfReader(path)
        if reader.is_encrypted:
            _issue(report, "pdf_encrypted", "PDF must not be encrypted")
            return None
        report.page_counts["pdf"] = len(reader.pages)
        catalog = reader.trailer["/Root"]
        mark_info = catalog.get("/MarkInfo", {})
        mark_info = mark_info.get_object() if isinstance(mark_info, IndirectObject) else mark_info
        marked = mark_info.get("/Marked")
        tree = catalog.get("/StructTreeRoot")
        if not getattr(marked, "value", marked) or tree is None or not tree.get_object().get("/K"):
            _issue(report, "pdf_tags", "PDF must have a marked structure tree; rebuild with pdf_tags=True")
        for obj in _walk_pdf(catalog):
            if "/JS" in obj or "/JavaScript" in obj or obj.get("/S") == "/JavaScript":
                _issue(report, "pdf_javascript", "PDF contains JavaScript")
                break
        for page in reader.pages:
            resources = page.get("/Resources", {})
            for obj in _walk_pdf(resources):
                if obj.get("/Type") != "/Font":
                    continue
                # Type0 wrapper supplies Unicode, descendant supplies the embedded font.
                if obj.get("/Subtype") in {"/CIDFontType0", "/CIDFontType2"}:
                    continue
                descendants = obj.get("/DescendantFonts")
                font = descendants[0].get_object() if descendants else obj
                descriptor = font.get("/FontDescriptor")
                descriptor = descriptor.get_object() if descriptor is not None else {}
                embedded = any(descriptor.get(key) is not None for key in ("/FontFile", "/FontFile2", "/FontFile3"))
                cmap = obj.get("/ToUnicode")
                if not embedded or cmap is None or not cmap.get_object().get_data().strip():
                    _issue(report, "pdf_fonts", "PDF fonts must be embedded and have a Unicode map")
            if page.get_contents() is not None and _pdf_stream_hidden(page.get_contents(), reader, resources):
                _issue(report, "hidden_text", "PDF contains invisible, white or extremely small text")
        executable = shutil.which("pdftotext")
        if executable is None:
            _issue(report, "pdftotext", "pdftotext is required for ATS verification; install Poppler")
            return None
        try:
            result = subprocess.run([executable, "-enc", "UTF-8", str(path), "-"],
                                    capture_output=True, text=True, timeout=30, check=True)
        except (OSError, subprocess.SubprocessError):
            _issue(report, "pdftotext", "pdftotext could not extract PDF text")
            return None
        pages = result.stdout.split("\f")
        if not result.stdout.strip() or any(not page.strip() for page in pages[:len(reader.pages)]):
            _issue(report, "pdf_text_layer", "PDF has a page without extractable text (possibly scanned)")
        return result.stdout

    def _docx(self, path, root, report):
        doc = Document(path)
        for table in doc.element.xpath(".//w:tbl"):
            if _content(table):
                _issue(report, "docx_table", "DOCX contains content in a table")
                break
        # Inspect related stories without creating empty header/footer parts.
        stories = [doc.element]
        for part in doc.part.package.parts:
            if re.fullmatch(r"/word/(?:header|footer)\d+\.xml", str(part.partname)):
                stories.append(part.element)
                if _content(part.element):
                    _issue(report, "docx_header_footer", "DOCX contains content in a header or footer")
        for story in stories:
            if any(_content(node) for node in story.xpath(".//w:txbxContent")):
                _issue(report, "docx_textbox", "DOCX contains content in a text box")
            if any(_on(node) for node in story.xpath(".//w:rPr/w:vanish | .//w:rPr/w:webHidden | .//w:rPr/w:specVanish")):
                _issue(report, "hidden_text", "DOCX contains hidden text")
        for paragraph in doc.paragraphs:
            for element in paragraph._p.iter(qn("w:r")):
                run = Run(element, paragraph)
                if not run.text:
                    continue
                fonts = [run.font] + [s.font for s in _style_chain(run.style)] + [s.font for s in _style_chain(paragraph.style)]
                hidden = next((font.hidden for font in fonts if font.hidden is not None), False)
                color = next((font.color.rgb for font in fonts if font.color.rgb is not None), None)
                size = next((font.size.pt for font in fonts if font.size is not None), None)
                if hidden or str(color) == "FFFFFF" or (size is not None and size <= 1):
                    _issue(report, "hidden_text", "DOCX contains hidden, white or extremely small text")
                    break
        headings = [node for node in root.iter() if node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"}]
        for heading in headings:
            matches = [p for p in doc.paragraphs if _tokens(p.text) == _tokens(_plain(heading))]
            if not any(any(s.name.startswith("Heading ") for s in _style_chain(p.style)) for p in matches):
                _issue(report, "docx_headings", "DOCX headings must use real Word heading styles")
                break
        list_count = len(root.xpath(".//li"))
        if sum(bool(_numbering(p)) for p in doc.paragraphs) < list_count:
            _issue(report, "docx_lists", "DOCX lists must use real Word numbering definitions")
        for p in doc.paragraphs:
            if re.match(r"^\s*(?:[•●▪]|[-*]\s|\d+[.)]\s)", p.text) and not _numbering(p):
                _issue(report, "docx_lists", "DOCX contains manually typed list markers")
                break
        # python-docx paragraph text includes hyperlinks in the installed version.
        return "\n".join(p.text for p in doc.paragraphs)

    def _sections_and_jobs(self, root, report):
        sections = root.xpath(".//h2")
        recognized = set()
        experience = []
        current = None
        blocks = root.xpath(".//h2 | .//h3 | .//h4 | .//p[not(ancestor::li)] | "
                            ".//ul[not(ancestor::li)] | .//ol[not(ancestor::li)]")
        for node in blocks:
            if node.tag == "h2":
                label = _plain(node).strip().casefold()
                current = next((key for key, aliases in SECTION_ALIASES.items() if label in aliases), None)
                if current is None:
                    _issue(report, "section_name", f"Non-standard section heading '{_plain(node).strip()}'; verify ATS mapping", "warning")
                else:
                    recognized.add(current)
            elif current == "experience":
                experience.append(node)
        if not sections or "experience" not in recognized:
            _issue(report, "sections", "No standard experience section found (English/Spanish aliases supported)", "warning")
        elif not experience:
            _issue(report, "job_fields", "Experience section has no positions")
        jobs, current_job = [], []
        for node in experience:
            if node.tag in {"h3", "h4"}:
                if current_job:
                    jobs.append(current_job)
                current_job = [] if _plain(node).strip().casefold() in CAREER_GROUPS else [node]
            elif current_job:
                current_job.append(node)
            elif node.tag in {"ul", "ol"}:
                jobs.extend([[item] for item in node if item.tag == "li"])
            elif _plain(node).strip():
                jobs.append([node])
        if current_job:
            jobs.append(current_job)
        layouts, precisions = set(), set()
        for index, job in enumerate(jobs, 1):
            # A role's dates belong in its heading/intro, never in responsibility bullets.
            intro = " ".join(_plain(node) for node in job if node.tag not in {"ul", "ol"})
            dates = list(DATE.finditer(intro))
            fields = re.split(r"\s*\|\s*|\s+[–—-]\s+|\s+(?:at|en)\s+", _plain(job[0]).strip())
            fields = [field for field in fields if field.strip() and not DATE.fullmatch(field.strip())]
            if len(fields) < 2 or not any(re.search(r"\d", date.group()) for date in dates):
                _issue(report, "job_fields", f"Position {index} needs a company, job title and dates")
            numeric_dates = re.findall(r"\b(?:\d{1,2}/(?:19|20)\d{2}|(?:19|20)\d{2}[-/]\d{1,2})\b", intro)
            if any(not DATE.fullmatch(date) for date in numeric_dates):
                _issue(report, "date_format", f"Position {index} contains an invalid numeric employment date")
            for date in dates:
                value = date.group().casefold()
                if re.fullmatch(r"(?:19|20)\d{2}", value):
                    precisions.add("year")
                elif re.search(r"\d", value):
                    precisions.add("month")
                    layouts.add("iso" if re.match(r"\d{4}[-/]", value) else
                                "numeric" if re.match(r"\d", value) else "named")
        if len(layouts) > 1:
            _issue(report, "date_format", "Employment dates use inconsistent month/year formats")
        if len(precisions) > 1:
            _issue(report, "date_precision", "Employment history mixes year-only and month/year dates; verify autofill", "warning")
