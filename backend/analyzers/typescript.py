import re
from .base import BaseAnalyzer, AnalysisResult, Issue

class TypeScriptAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="typescript", success=True)

        # 1. tsc check
        try:
            cmd = ["tsc", "--noEmit", "--target", "es2022", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, "temp.ts", code)
            
            if ret != 0:
                result.success = False
                # Combine stdout and stderr for tsc
                output = stdout + stderr
                for line in output.splitlines():
                    # Patterns: 
                    # temp.ts(3,10): error TS2304: Cannot find name 'x'.
                    # temp.ts:3:10 - error TS2304: Cannot find name 'x'.
                    m = re.search(r'temp\.ts(?:\((\d+),(\d+)\)|:(\d+):(\d+))\s*(?:-\s*)?error\s+(.*)', line)
                    if m:
                        line_no = int(m.group(1) or m.group(3))
                        col_no = int(m.group(2) or m.group(4))
                        msg = m.group(5)
                        
                        result.compiler_errors.append(Issue(
                            line=line_no,
                            column=col_no,
                            message=msg,
                            tool="tsc",
                            severity="error"
                        ))
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="tsc not found on system PATH. Cannot compile TypeScript locally.", tool="tsc", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"TypeScript checking failed: {str(e)}", tool="tsc", severity="info"))

        # 2. ESLint (Optional Placeholder)
        try:
            cmd = ["eslint", "-f", "json", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, "temp.ts", code)
            # Parse ESLint output (same as javascript)
        except FileNotFoundError:
            pass
        except Exception as e:
            result.warnings.append(Issue(message=f"ESLint failed: {str(e)}", tool="eslint", severity="info"))

        return result
