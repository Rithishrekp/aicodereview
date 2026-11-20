import re
from .base import BaseAnalyzer, AnalysisResult, Issue

class DartAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="dart", success=True)
        filename = "temp.dart"
        
        # 1. Dart analyze check
        try:
            cmd = ["dart", "analyze", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            if ret != 0:
                result.success = False
                # Parse stdout
                output = stdout + stderr
                for line in output.splitlines():
                    # Patterns:
                    #   error - Expected to find ';'. at temp.dart:3:5 - (expected_token)
                    # Or:
                    #   [error] Expected to find ';'. (temp.dart, line 3, col 5)
                    m1 = re.search(r'^\s*(error|warning|info)\s+-\s+(.*?)\s+at\s+temp\.dart:(\d+):(\d+)', line.strip())
                    m2 = re.search(r'\[(error|warning|info)\]\s*(.*?)\s*\(temp\.dart,\s*line\s+(\d+),\s*col\s+(\d+)\)', line.strip())
                    
                    m = m1 or m2
                    if m:
                        severity = m.group(1)
                        msg = m.group(2)
                        line_no = int(m.group(3))
                        col_no = int(m.group(4))
                        
                        issue = Issue(
                            line=line_no,
                            column=col_no,
                            message=msg,
                            tool="dart-analyze",
                            severity="error" if severity == "error" else "warning"
                        )
                        if severity == "error":
                            result.compiler_errors.append(issue)
                        else:
                            result.warnings.append(issue)
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="dart CLI tool not found in PATH. Cannot verify Dart syntax locally.", tool="dart", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"Dart verification check failed: {str(e)}", tool="dart", severity="info"))

        return result
