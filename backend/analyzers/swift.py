import re
from .base import BaseAnalyzer, AnalysisResult, Issue

class SwiftAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="swift", success=True)
        filename = "temp.swift"
        
        # 1. Swiftc compile syntax check
        try:
            cmd = ["swiftc", "-typecheck", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            if ret != 0:
                result.success = False
                for line in stderr.splitlines():
                    # Example: temp.swift:3:5: error: unresolved identifier 'x'
                    m = re.search(r'temp\.swift:(\d+):(\d+):\s*(error|warning):\s*(.*)', line)
                    if m:
                        line_no = int(m.group(1))
                        col_no = int(m.group(2))
                        severity = m.group(3)
                        msg = m.group(4)
                        
                        issue = Issue(
                            line=line_no,
                            column=col_no,
                            message=msg,
                            tool="swiftc",
                            severity="error" if severity == "error" else "warning"
                        )
                        if severity == "error":
                            result.compiler_errors.append(issue)
                        else:
                            result.warnings.append(issue)
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="swiftc not found in PATH. Cannot verify Swift syntax locally.", tool="swiftc", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"Swift compile check failed: {str(e)}", tool="swiftc", severity="info"))

        return result
