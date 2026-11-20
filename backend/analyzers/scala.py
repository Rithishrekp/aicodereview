import re
from .base import BaseAnalyzer, AnalysisResult, Issue

class ScalaAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="scala", success=True)
        filename = "temp.scala"
        
        # 1. Scalac compiler check
        try:
            cmd = ["scalac", "{file}", "-d", "{dir}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            if ret != 0:
                result.success = False
                for line in stderr.splitlines():
                    # Example: temp.scala:3: error: unresolved reference: x
                    m = re.search(r'temp\.scala:(\d+):\s*(error|warning):\s*(.*)', line)
                    if m:
                        line_no = int(m.group(1))
                        severity = m.group(2)
                        msg = m.group(3)
                        
                        issue = Issue(
                            line=line_no,
                            message=msg,
                            tool="scalac",
                            severity="error" if severity == "error" else "warning"
                        )
                        if severity == "error":
                            result.compiler_errors.append(issue)
                        else:
                            result.warnings.append(issue)
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="scalac compiler not found in PATH. Cannot verify Scala syntax locally.", tool="scalac", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"Scala compile check failed: {str(e)}", tool="scalac", severity="info"))

        return result
