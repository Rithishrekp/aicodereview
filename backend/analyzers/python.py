import ast
import re
import json
from typing import List
from .base import BaseAnalyzer, AnalysisResult, Issue

class PythonAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="python", success=True)
        
        # 1. AST Parse (Core Check)
        try:
            ast.parse(code)
        except SyntaxError as e:
            result.success = False
            result.syntax_errors.append(Issue(
                line=e.lineno,
                column=e.offset,
                message=e.msg,
                tool="ast",
                severity="error"
            ))
            # If basic syntax check fails, return immediately as other tools will fail to parse
            return result

        # 2. Pylint (Optional)
        try:
            # Run pylint with custom msg template
            cmd = ["pylint", "--msg-template={line}:{column}:{category}:{msg}", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, "temp.py", code)
            
            # Categories: fatal, error, warning, convention, refactor
            for line in stdout.splitlines():
                m = re.match(r"^(\d+):(\d+):(\w+):(.*)", line.strip())
                if m:
                    line_no = int(m.group(1))
                    col_no = int(m.group(2))
                    category = m.group(3)
                    msg = m.group(4)
                    
                    issue = Issue(line=line_no, column=col_no, message=msg, tool="pylint", severity=category)
                    if category in ["fatal", "error"]:
                        result.compiler_errors.append(issue)
                    elif category in ["warning"]:
                        result.warnings.append(issue)
                    else: # convention, refactor
                        result.optimization_issues.append(issue)
        except FileNotFoundError:
            # Graceful degradation if pylint is not installed
            pass
        except Exception as e:
            result.warnings.append(Issue(message=f"Pylint failed: {str(e)}", tool="pylint", severity="info"))

        # 3. Bandit (Optional Security Linter)
        try:
            cmd = ["bandit", "-f", "json", "-q", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, "temp.py", code)
            if stdout.strip():
                data = json.loads(stdout)
                for item in data.get("results", []):
                    issue = Issue(
                        line=item.get("line_number"),
                        column=item.get("col_offset"),
                        message=item.get("issue_text"),
                        tool="bandit",
                        severity="warning" if item.get("issue_severity") == "MEDIUM" else "error" if item.get("issue_severity") == "HIGH" else "info"
                    )
                    result.security_issues.append(issue)
        except FileNotFoundError:
            pass
        except Exception as e:
            result.warnings.append(Issue(message=f"Bandit failed: {str(e)}", tool="bandit", severity="info"))

        return result
