import json
from .base import BaseAnalyzer, AnalysisResult, Issue

class JsonAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="json", success=True)
        
        try:
            json.loads(code.strip())
        except json.JSONDecodeError as e:
            result.success = False
            result.syntax_errors.append(Issue(
                line=e.lineno,
                column=e.colno,
                message=e.msg,
                tool="json-built-in",
                severity="error"
            ))
            
        return result
