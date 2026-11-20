import re
from .base import BaseAnalyzer, AnalysisResult, Issue

class PhpAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="php", success=True)
        filename = "temp.php"
        
        # 1. PHP syntax check: php -l
        try:
            cmd = ["php", "-l", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            if ret != 0:
                result.success = False
                # Parse output. Example:
                # Parse error: syntax error, unexpected '}' in temp.php on line 4
                combined_output = stdout + stderr
                for line in combined_output.splitlines():
                    if "Parse error" in line:
                        m = re.search(r'Parse error:\s*(.*?)\s+in\s+.*?\s+on\s+line\s+(\d+)', line)
                        if m:
                            msg = m.group(1)
                            line_no = int(m.group(2))
                            result.compiler_errors.append(Issue(
                                line=line_no,
                                message=msg,
                                tool="php-l",
                                severity="error"
                            ))
                        else:
                            result.compiler_errors.append(Issue(
                                line=1,
                                message=line,
                                tool="php-l",
                                severity="error"
                            ))
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="php CLI not found in PATH. Cannot verify PHP syntax locally.", tool="php", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"PHP syntax check failed: {str(e)}", tool="php", severity="info"))

        return result
