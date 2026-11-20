from typing import Dict, Type
from .base import BaseAnalyzer, AnalysisResult
from .python import PythonAnalyzer
from .java import JavaAnalyzer
from .javascript import JavaScriptAnalyzer
from .typescript import TypeScriptAnalyzer
from .cpp import CppAnalyzer
from .c import CAnalyzer
from .csharp import CSharpAnalyzer
from .go import GoAnalyzer
from .rust import RustAnalyzer
from .php import PhpAnalyzer
from .ruby import RubyAnalyzer
from .kotlin import KotlinAnalyzer
from .swift import SwiftAnalyzer
from .scala import ScalaAnalyzer
from .dart import DartAnalyzer
from .r import RAnalyzer
from .shell import ShellAnalyzer
from .sql import SqlAnalyzer
from .yaml import YamlAnalyzer
from .json_analyzer import JsonAnalyzer
from .html import HtmlAnalyzer
from .css import CssAnalyzer

class FallbackAnalyzer(BaseAnalyzer):
    def __init__(self, language: str):
        self.lang = language
        
    def analyze(self, code: str) -> AnalysisResult:
        # Fallback returns success=True with empty issue lists and compiler_available=False (AI-only review)
        return AnalysisResult(language=self.lang, success=True, compiler_available=False)

# Language to analyzer class map
ANALYZER_REGISTRY: Dict[str, Type[BaseAnalyzer]] = {
    "python": PythonAnalyzer,
    "java": JavaAnalyzer,
    "javascript": JavaScriptAnalyzer,
    "typescript": TypeScriptAnalyzer,
    "cpp": CppAnalyzer,
    "c": CAnalyzer,
    "csharp": CSharpAnalyzer,
    "go": GoAnalyzer,
    "rust": RustAnalyzer,
    "php": PhpAnalyzer,
    "ruby": RubyAnalyzer,
    "kotlin": KotlinAnalyzer,
    "swift": SwiftAnalyzer,
    "scala": ScalaAnalyzer,
    "dart": DartAnalyzer,
    "r": RAnalyzer,
    "shell": ShellAnalyzer,
    "sql": SqlAnalyzer,
    "yaml": YamlAnalyzer,
    "json": JsonAnalyzer,
    "html": HtmlAnalyzer,
    "css": CssAnalyzer
}

def get_analyzer(language: str) -> BaseAnalyzer:
    lang_key = language.lower().strip()
    # Handle aliases
    aliases = {
        "py": "python",
        "js": "javascript",
        "jsx": "javascript",
        "ts": "typescript",
        "tsx": "typescript",
        "rb": "ruby",
        "kt": "kotlin",
        "sh": "shell",
        "bash": "shell",
        "yml": "yaml"
    }
    resolved_lang = aliases.get(lang_key, lang_key)
    
    analyzer_class = ANALYZER_REGISTRY.get(resolved_lang)
    if analyzer_class:
        return analyzer_class()
    return FallbackAnalyzer(resolved_lang)
