import re
import json
from .base import BaseAnalyzer, AnalysisResult, Issue

class JavaScriptAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="javascript", success=True)

        # 1. Node.js check syntax
        try:
            cmd = ["node", "--check", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, "temp.js", code)
            
            if ret != 0:
                result.success = False
                # Find line number
                match = re.search(r"temp\.js:(\d+)", stderr)
                line = int(match.group(1)) if match else None
                
                # Try to extract the SyntaxError line
                msg = "Syntax Error"
                for line_content in stderr.splitlines():
                    if "SyntaxError:" in line_content or "Error:" in line_content:
                        msg = line_content.strip()
                        break
                        
                result.syntax_errors.append(Issue(
                    line=line,
                    message=msg,
                    tool="node",
                    severity="error"
                ))
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="node not found on system PATH. Cannot verify JavaScript syntax locally.", tool="node", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"JavaScript syntax check failed: {str(e)}", tool="node", severity="info"))

        # 2. ESLint (Optional Placeholder)
        try:
            cmd = ["eslint", "-f", "json", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, "temp.js", code)
            if stdout.strip():
                data = json.loads(stdout)
                for file_entry in data:
                    for msg in file_entry.get("messages", []):
                        issue = Issue(
                            line=msg.get("line"),
                            column=msg.get("column"),
                            message=msg.get("message"),
                            tool="eslint",
                            severity="error" if msg.get("severity") == 2 else "warning"
                        )
                        if issue.severity == "error":
                            result.compiler_errors.append(issue)
                        else:
                            result.warnings.append(issue)
        except FileNotFoundError:
            pass
        except Exception as e:
            result.warnings.append(Issue(message=f"ESLint failed: {str(e)}", tool="eslint", severity="info"))

        return result
