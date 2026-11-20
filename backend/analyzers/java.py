import re
from .base import BaseAnalyzer, AnalysisResult, Issue

class JavaAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="java", success=True)
        
        # Try to find class name to match Java compiler rules
        class_match = re.search(r'public\s+class\s+(\w+)', code)
        class_name = class_match.group(1) if class_match else "Temp"
        filename = f"{class_name}.java"

        # 1. Javac Compile Check
        try:
            cmd = ["javac", "-d", "{dir}", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            if ret != 0:
                result.success = False
                # Parse compiler errors
                for line in stderr.splitlines():
                    # Pattern: Temp.java:3: error: ';' expected
                    m = re.search(r'\.java:(\d+):\s*(error|warning):\s*(.*)', line)
                    if m:
                        line_no = int(m.group(1))
                        severity = m.group(2)
                        msg = m.group(3)
                        
                        issue = Issue(line=line_no, message=msg, tool="javac", severity=severity)
                        if severity == "error":
                            result.compiler_errors.append(issue)
                        else:
                            result.warnings.append(issue)
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="javac not found on system PATH. Cannot compile Java code locally.", tool="javac", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"Java compilation check failed: {str(e)}", tool="javac", severity="info"))

        # 2. Checkstyle (Optional Placeholder)
        try:
            cmd = ["checkstyle", "-c", "/sun_checks.xml", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            # Parse checkstyle if needed...
        except FileNotFoundError:
            pass
        except Exception as e:
            result.warnings.append(Issue(message=f"Checkstyle failed: {str(e)}", tool="checkstyle", severity="info"))

        # 3. PMD (Optional Placeholder)
        try:
            cmd = ["pmd", "check", "-d", "{file}", "-R", "rulesets/java/quickstart.xml", "-f", "csv"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            # Parse PMD csv...
        except FileNotFoundError:
            pass
        except Exception as e:
            result.warnings.append(Issue(message=f"PMD failed: {str(e)}", tool="pmd", severity="info"))

        return result
