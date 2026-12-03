"""Conservative English/Spanish consistency warnings; never a publication gate."""

import re
import yaml

from docforge.models.document import ValidationIssue
from docforge.diagrams.model import strip_diagram_blocks
from docforge.profiles import profile_for
from docforge.validate.ats import MONTH, SECTION_ALIASES
from docforge.validate.evidence import fold
from docforge.validate.prose import iter_lines, words
from docforge.validate.voice import RULES_PATH

# Reuse ATS vocabulary; only assign a language to unambiguous aliases/months.
SPANISH_HEADINGS = ('perfil', 'resumen', 'competencias', 'habilidades', 'experiencia', 'educacion',
                    'formacion', 'idiomas', 'certificaciones', 'proyectos')
SPANISH_MONTHS = set('enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre ene abr ago dic'.split())
ENGLISH_MONTHS = set('january february march april may june july august september october november december jan apr aug dec'.split())
DATE_MONTH = re.compile(rf'\b({MONTH})\s+(?:de\s+)?(?:19|20)\d{{2}}\b', re.I)


def language_stopwords() -> dict[str, set[str]]:
    # BaseLoader preserves "on" and "no" as words instead of YAML 1.1 booleans.
    rules = yaml.load(RULES_PATH.read_text(encoding='utf-8'), Loader=yaml.BaseLoader)
    return {code: {fold(word) for word in rules[code]['stopwords']} for code in ('es', 'en')}


def check_language(ir, report) -> None:
    if not profile_for(ir).checks.language:
        return
    declared = ir.frontmatter.language.lower()[:2]
    if declared not in ('es', 'en'):
        return
    lines = list(iter_lines(ir.markdown_content))
    # Headings, product names and addresses should not determine prose language.
    prose = ' '.join(line.text for line in lines if line.kind in ('text', 'bullet'))
    tokens = [fold(word) for word in words(prose)]
    stop = language_stopwords()
    unique = {code: stop[code] - stop['es' if code == 'en' else 'en'] for code in stop}
    counts = {code: sum(t in unique[code] for t in tokens) for code in stop}
    other = 'es' if declared == 'en' else 'en'
    if len(tokens) >= 50 and counts[other] >= 12 and counts[other] >= 3 * max(counts[declared], 1):
        report.issues.append(ValidationIssue(level='warning', rule='language_mismatch',
            message=f'Declared language is {declared}, but the prose appears to be {other}; review it'))
    aliases = {fold(alias) for group in SECTION_ALIASES.values() for alias in group}
    headings = set()
    for line in lines:
        label = fold(line.text)
        if line.kind == 'h2' and label in aliases:
            headings.add('es' if label.startswith(SPANISH_HEADINGS) else 'en')
    if len(headings) > 1:
        report.issues.append(ValidationIssue(level='warning', rule='language_headings',
            message='Standard section headings mix English and Spanish'))
    dates = set()
    for match in DATE_MONTH.finditer(strip_diagram_blocks(ir.markdown_content)):
        month = fold(match.group(1)).rstrip('.')
        if month in SPANISH_MONTHS:
            dates.add('es')
        elif month in ENGLISH_MONTHS:
            dates.add('en')
    if len(dates) > 1:
        report.issues.append(ValidationIssue(level='warning', rule='language_dates',
            message='Written employment dates mix English and Spanish month names'))
