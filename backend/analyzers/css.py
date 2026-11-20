import json
from .base import BaseAnalyzer, AnalysisResult, Issue

class CssAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="css", success=True)
        filename = "temp.css"
        
        # 1. Stylelint check
        try:
            cmd = ["stylelint", "--formatter", "json", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            if stdout.strip():
                data = json.loads(stdout)
                for file_entry in data:
                    for warning in file_entry.get("warnings", []):
                        severity = warning.get("severity") # error, warning
                        issue = Issue(
                            line=warning.get("line"),
                            column=warning.get("column"),
                            message=warning.get("text"),
                            tool="stylelint",
                            severity="error" if severity == "error" else "warning"
                        )
                        if severity == "error":
                            result.compiler_errors.append(issue)
                            result.success = False
                        else:
                            result.warnings.append(issue)
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="stylelint not found in PATH. Cannot verify CSS locally.", tool="stylelint", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"CSS syntax verification failed: {str(e)}", tool="stylelint", severity="info"))

        return result
