from html.parser import HTMLParser
from .base import BaseAnalyzer, AnalysisResult, Issue

class HTMLValidator(HTMLParser):
    def __init__(self):
        super().__init__()
        self.errors = []
        self.tags = []
        # Standard self-closing tags in HTML
        self.self_closing_tags = {
            "img", "br", "hr", "input", "meta", "link", 
            "source", "embed", "col", "area", "base", 
            "param", "track", "wbr", "keygen"
        }

    def handle_starttag(self, tag, attrs):
        if tag not in self.self_closing_tags:
            self.tags.append((tag, self.getpos()))

    def handle_endtag(self, tag):
        if tag in self.self_closing_tags:
            return
        if not self.tags:
            self.errors.append(Issue(
                line=self.getpos()[0],
                column=self.getpos()[1],
                message=f"Unexpected closing tag </{tag}> with no matching opening tag.",
                tool="html-validator",
                severity="error"
            ))
            return
        last_tag, pos = self.tags.pop()
        if last_tag != tag:
            self.errors.append(Issue(
                line=self.getpos()[0],
                column=self.getpos()[1],
                message=f"Mismatched tag </{tag}>. Expected </{last_tag}> (opened at line {pos[0]}, col {pos[1]}).",
                tool="html-validator",
                severity="error"
            ))

    def check_unclosed(self):
        while self.tags:
            tag, pos = self.tags.pop()
            self.errors.append(Issue(
                line=pos[0],
                column=pos[1],
                message=f"Unclosed tag <{tag}>.",
                tool="html-validator",
                severity="error"
            ))

class HtmlAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="html", success=True)
        
        validator = HTMLValidator()
        try:
            validator.feed(code)
            validator.check_unclosed()
            
            if validator.errors:
                result.success = False
                result.syntax_errors = validator.errors
        except Exception as e:
            result.success = False
            result.syntax_errors.append(Issue(
                line=1,
                message=f"HTML parsing failed: {str(e)}",
                tool="html-validator",
                severity="error"
            ))
            
        return result
