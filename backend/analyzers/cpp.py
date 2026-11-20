import re
from .base import BaseAnalyzer, AnalysisResult, Issue

class CppAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="cpp", success=True)
        filename = "temp.cpp"
        
        # 1. Compiler syntax check (g++ or clang++)
        compiler_found = False
        for compiler in ["g++", "clang++"]:
            try:
                cmd = [compiler, "-fsyntax-only", "-std=c++20", "{file}"]
                ret, stdout, stderr = self._run_tool(cmd, filename, code)
                compiler_found = True
                
                if ret != 0:
                    result.success = False
                    for line in stderr.splitlines():
                        m = re.search(r'temp\.cpp:(\d+):(\d+):\s*(error|warning):\s*(.*)', line)
                        if m:
                            line_no = int(m.group(1))
                            col_no = int(m.group(2))
                            severity = m.group(3)
                            msg = m.group(4)
                            
                            issue = Issue(line=line_no, column=col_no, message=msg, tool=compiler, severity=severity)
                            if severity == "error":
                                result.compiler_errors.append(issue)
                            else:
                                result.warnings.append(issue)
                break # Exit after trying the first available compiler
            except FileNotFoundError:
                continue
            except Exception as e:
                result.warnings.append(Issue(message=f"{compiler} syntax check failed: {str(e)}", tool=compiler, severity="info"))
                break

        if not compiler_found:
            result.compiler_available = False
            result.warnings.append(Issue(message="Neither g++ nor clang++ was found in system PATH. Cannot compile C++ locally.", tool="compiler", severity="info"))

        # 2. Cppcheck (Optional Static Analyzer)
        try:
            cmd = ["cppcheck", "--enable=all", "--quiet", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            # Cppcheck outputs warnings to stderr by default
            for line in stderr.splitlines():
                # Pattern: [temp.cpp:3]: (error) message
                m = re.search(r'\[temp\.cpp:(\d+)\]:\s*\((error|warning|style|performance|portability)\)\s*(.*)', line)
                if m:
                    line_no = int(m.group(1))
                    severity = m.group(2)
                    msg = m.group(3)
                    
                    issue = Issue(line=line_no, message=msg, tool="cppcheck", severity="warning" if severity != "error" else "error")
                    if severity == "error":
                        result.compiler_errors.append(issue)
                    elif severity in ["style", "performance", "portability"]:
                        result.optimization_issues.append(issue)
                    else:
                        result.warnings.append(issue)
        except FileNotFoundError:
            pass
        except Exception as e:
            result.warnings.append(Issue(message=f"Cppcheck failed: {str(e)}", tool="cppcheck", severity="info"))

        return result
