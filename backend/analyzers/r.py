import re
from .base import BaseAnalyzer, AnalysisResult, Issue

class RAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="r", success=True)
        filename = "temp.R"
        
        # 1. R lintr check
        try:
            cmd = ["Rscript", "-e", "lintr::lint('{file}')"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            output = stdout + stderr
            for line in output.splitlines():
                # Example: temp.R:3:5: style: Only use double quotes.
                m = re.search(r'temp\.R:(\d+):(\d+):\s*(\w+):\s*(.*)', line)
                if m:
                    line_no = int(m.group(1))
                    col_no = int(m.group(2))
                    severity = m.group(3)
                    msg = m.group(4)
                    
                    issue = Issue(
                        line=line_no,
                        column=col_no,
                        message=msg,
                        tool="lintr",
                        severity="warning" if severity == "style" else "error"
                    )
                    if severity == "error":
                        result.compiler_errors.append(issue)
                    else:
                        result.warnings.append(issue)
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="Rscript/R not found in PATH. Cannot run lintr checks locally.", tool="r", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"R static analysis failed: {str(e)}", tool="r", severity="info"))

        return result
