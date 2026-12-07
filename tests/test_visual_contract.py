"""Check that the redesigned document preserves every static browser control."""
from html.parser import HTMLParser
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / 'digital_twin'


class DocumentIdentifiers(HTMLParser):
    """Collect identifiers without executing browser code."""
    def __init__(self):
        super().__init__()
        self.identifiers = []

    def handle_starttag(self, tag, attributes):
        for name, value in attributes:
            if name == 'id':
                self.identifiers.append(value)


def test_document_control_identifiers():
    """Every explicitly referenced control must exist exactly once."""
    document = DocumentIdentifiers()
    document.feed((ROOT / 'index.html').read_text(encoding='utf-8'))
    script = (ROOT / 'main.js').read_text(encoding='utf-8')
    required = set(re.findall(r"\$\('([^']+)'\)", script))
    assert len(document.identifiers) == len(set(document.identifiers))
    assert required <= set(document.identifiers)
