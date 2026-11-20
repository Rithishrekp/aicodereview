import re
from .base import BaseAnalyzer, AnalysisResult, Issue

class GoAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="go", success=True)
        filename = "temp.go"
        
        # 1. Compiler syntax check using "go tool compile" (fast, compiles single file)
        try:
            cmd = ["go", "tool", "compile", "-o", "NUL", "{file}"] # NUL for Windows
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            if ret != 0:
                result.success = False
                for line in stderr.splitlines():
                    # Pattern: temp.go:4:2: syntax error: unexpected semicolon, expecting expression
                    m = re.search(r'temp\.go:(\d+):(\d+):\s*(.*)', line)
                    if m:
                        line_no = int(m.group(1))
                        col_no = int(m.group(2))
                        msg = m.group(3)
                        
                        result.compiler_errors.append(Issue(
                            line=line_no,
                            column=col_no,
                            message=msg,
                            tool="go-compile",
                            severity="error"
                        ))
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="go compiler not found in PATH. Cannot verify Go syntax locally.", tool="go", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"Go syntax check failed: {str(e)}", tool="go", severity="info"))

        # 2. Go Vet (Optional)
        try:
            cmd = ["go", "vet", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            if ret != 0:
                for line in stderr.splitlines():
                    # Pattern: temp.go:4:2: message
                    m = re.search(r'temp\.go:(\d+):(\d+):\s*(.*)', line)
                    if m:
                        line_no = int(m.group(1))
                        col_no = int(m.group(2))
                        msg = m.group(3)
                        
                        result.warnings.append(Issue(
                            line=line_no,
                            column=col_no,
                            message=msg,
                            tool="go-vet",
                            severity="warning"
                        ))
        except FileNotFoundError:
            pass
        except Exception as e:
            result.warnings.append(Issue(message=f"Go vet failed: {str(e)}", tool="go", severity="info"))

        return result
