import re
from .base import BaseAnalyzer, AnalysisResult, Issue

class KotlinAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="kotlin", success=True)
        filename = "temp.kt"
        
        # 1. Kotlinc compile check
        try:
            cmd = ["kotlinc", "{file}", "-d", "{dir}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            if ret != 0:
                result.success = False
                for line in stderr.splitlines():
                    # Example: temp.kt:3:5: error: unresolved reference: x
                    m = re.search(r'temp\.kt:(\d+):(\d+):\s*(error|warning):\s*(.*)', line)
                    if m:
                        line_no = int(m.group(1))
                        col_no = int(m.group(2))
                        severity = m.group(3)
                        msg = m.group(4)
                        
                        issue = Issue(
                            line=line_no,
                            column=col_no,
                            message=msg,
                            tool="kotlinc",
                            severity="error" if severity == "error" else "warning"
                        )
                        if severity == "error":
                            result.compiler_errors.append(issue)
                        else:
                            result.warnings.append(issue)
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="kotlinc compiler not found in PATH. Cannot verify Kotlin syntax locally.", tool="kotlin", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"Kotlin compile check failed: {str(e)}", tool="kotlin", severity="info"))

        return result
