from pydantic import BaseModel
from typing import List, Optional
import shutil
import subprocess
import tempfile
import os

class Issue(BaseModel):
    line: Optional[int] = None
    column: Optional[int] = None
    message: str
    tool: str
    severity: str = "error" # error, warning, info

class AnalysisResult(BaseModel):
    language: str
    success: bool
    compiler_available: bool = True
    syntax_errors: List[Issue] = []
    compiler_errors: List[Issue] = []
    security_issues: List[Issue] = []
    optimization_issues: List[Issue] = []
    warnings: List[Issue] = []

class BaseAnalyzer:
    def analyze(self, code: str) -> AnalysisResult:
        raise NotImplementedError("Subclasses must implement analyze()")

    def _run_tool(self, cmd: List[str], temp_file_name: str, code: str, run_in_temp_dir: bool = True) -> tuple[int, str, str]:
        """
        Runs an external CLI tool securely using a temp file.
        Returns (returncode, stdout, stderr).
        Raises FileNotFoundError if executable is not found in system PATH.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_file_path = os.path.join(tmpdir, temp_file_name)
            with open(temp_file_path, "w", encoding="utf-8") as f:
                f.write(code)
                
            actual_cmd = [
                arg.replace("{file}", temp_file_path).replace("{dir}", tmpdir) 
                for arg in cmd
            ]
            
            executable = actual_cmd[0]
            if not shutil.which(executable):
                raise FileNotFoundError(f"Executable '{executable}' not found in system PATH.")
                
            cwd = tmpdir if run_in_temp_dir else None
            result = subprocess.run(
                actual_cmd,
                capture_output=True,
                text=True,
                cwd=cwd,
                timeout=10,
                check=False
            )
            return result.returncode, result.stdout, result.stderr
