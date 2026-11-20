import re
from .base import BaseAnalyzer, AnalysisResult, Issue

class YamlAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="yaml", success=True)
        filename = "temp.yaml"
        
        # 1. Yamllint check
        try:
            cmd = ["yamllint", "-f", "parsable", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            output = stdout + stderr
            for line in output.splitlines():
                # Example: temp.yaml:3:5: [error] missing starting space
                m = re.search(r'temp\.yaml:(\d+):(\d+):\s*\[(error|warning)\]\s*(.*)', line)
                if m:
                    line_no = int(m.group(1))
                    col_no = int(m.group(2))
                    severity = m.group(3)
                    msg = m.group(4)
                    
                    issue = Issue(
                        line=line_no,
                        column=col_no,
                        message=msg,
                        tool="yamllint",
                        severity=severity
                    )
                    if severity == "error":
                        result.compiler_errors.append(issue)
                        result.success = False
                    else:
                        result.warnings.append(issue)
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="yamllint not found in PATH. Cannot verify YAML syntax locally.", tool="yamllint", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"YAML verification check failed: {str(e)}", tool="yamllint", severity="info"))

        return result
