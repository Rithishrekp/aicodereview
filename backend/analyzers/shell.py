import json
from .base import BaseAnalyzer, AnalysisResult, Issue

class ShellAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="shell", success=True)
        filename = "temp.sh"
        
        # 1. ShellCheck syntax/lint check
        try:
            cmd = ["shellcheck", "-f", "json", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            if stdout.strip():
                data = json.loads(stdout)
                for item in data:
                    level = item.get("level") # error, warning, info, style
                    issue = Issue(
                        line=item.get("line"),
                        column=item.get("column"),
                        message=f"SC{item.get('code')}: {item.get('message')}",
                        tool="shellcheck",
                        severity="error" if level == "error" else "warning"
                    )
                    
                    if level == "error":
                        result.compiler_errors.append(issue)
                    elif level == "style":
                        result.optimization_issues.append(issue)
                    else:
                        result.warnings.append(issue)
                        
                    if level == "error":
                        result.success = False
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="shellcheck not found in PATH. Cannot analyze shell scripts locally.", tool="shellcheck", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"ShellCheck analysis failed: {str(e)}", tool="shellcheck", severity="info"))

        return result
