import json
from .base import BaseAnalyzer, AnalysisResult, Issue

class RustAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="rust", success=True)
        filename = "temp.rs"
        
        # 1. Compiler check using rustc with json error format
        try:
            # --error-format=json outputs diagnostics in a structured JSON format
            cmd = ["rustc", "--error-format=json", "--crate-type=lib", "--emit=metadata", "--out-dir={dir}", "{file}"]
            ret, stdout, stderr = self._run_tool(cmd, filename, code)
            
            if ret != 0:
                result.success = False
                
            # Parse compiler JSON outputs (diagnostics are printed to stderr)
            for line in stderr.splitlines():
                if not line.strip().startswith("{"):
                    continue
                try:
                    data = json.loads(line)
                    msg = data.get("message")
                    level = data.get("level") # "error", "warning", etc.
                    
                    # Spans identify the exact location
                    spans = data.get("spans", [])
                    line_no = spans[0].get("line_start") if spans else None
                    col_no = spans[0].get("column_start") if spans else None
                    
                    issue = Issue(
                        line=line_no,
                        column=col_no,
                        message=msg,
                        tool="rustc",
                        severity="error" if level == "error" else "warning"
                    )
                    
                    if level == "error":
                        result.compiler_errors.append(issue)
                    else:
                        result.warnings.append(issue)
                except ValueError:
                    pass
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="rustc compiler not found in PATH. Cannot verify Rust syntax locally.", tool="rustc", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"Rust syntax check failed: {str(e)}", tool="rustc", severity="info"))

        # 2. Cargo Clippy / Check (Optional Placeholder)
        # Note: clippy requires a valid Cargo.toml to run, so rustc syntax check is used for single-file validation.
        
        return result
