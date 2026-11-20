import re
from .base import BaseAnalyzer, AnalysisResult, Issue

class RubyAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="ruby", success=True)
        filename = "temp.rb"
        
        # 1. Ruby syntax check: ruby -c
        try:
            cmd = ["ruby", "-c", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            # Ruby compiles with syntax error printed on stderr
            if ret != 0:
                result.success = False
                for line in stderr.splitlines():
                    # Example: temp.rb:3: syntax error, unexpected end-of-input
                    m = re.search(r'temp\.rb:(\d+):\s*(.*)', line)
                    if m:
                        line_no = int(m.group(1))
                        msg = m.group(2)
                        result.compiler_errors.append(Issue(
                            line=line_no,
                            message=msg,
                            tool="ruby-c",
                            severity="error"
                        ))
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="ruby CLI not found in PATH. Cannot verify Ruby syntax locally.", tool="ruby", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"Ruby syntax check failed: {str(e)}", tool="ruby", severity="info"))

        return result
