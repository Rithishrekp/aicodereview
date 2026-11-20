import json
from .base import BaseAnalyzer, AnalysisResult, Issue

class SqlAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="sql", success=True)
        filename = "temp.sql"
        
        # 1. Sqlfluff check
        try:
            cmd = ["sqlfluff", "lint", "--format", "json", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            if stdout.strip():
                data = json.loads(stdout)
                for file_entry in data:
                    for check in file_entry.get("violations", []):
                        issue = Issue(
                            line=check.get("line_no"),
                            column=check.get("line_pos"),
                            message=f"{check.get('code')}: {check.get('description')}",
                            tool="sqlfluff",
                            severity="warning"
                        )
                        result.warnings.append(issue)
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="sqlfluff not found in PATH. Cannot analyze SQL locally.", tool="sqlfluff", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"SQL static analysis failed: {str(e)}", tool="sqlfluff", severity="info"))

        return result
