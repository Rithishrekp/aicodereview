import re
import os
from .base import BaseAnalyzer, AnalysisResult, Issue

class CSharpAnalyzer(BaseAnalyzer):
    def analyze(self, code: str) -> AnalysisResult:
        result = AnalysisResult(language="csharp", success=True)
        
        # To compile C# files using dotnet build, we need a temp workspace with a .csproj file.
        csproj_content = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Library</OutputType>
    <TargetFramework>net8.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <Nullable>enable</Nullable>
  </PropertyGroup>
</Project>
"""
        
        try:
            # We customize _run_tool by writing csproj to the temp directory before compiling
            # Since _run_tool gives us a clean temporary directory, we can write the csproj there.
            # But wait, BaseAnalyzer._run_tool handles temp dir creation and file writing.
            # To add the csproj, we can inherit or customize it. Let's do it manually using tempfile.
            import tempfile
            import subprocess
            import shutil
            
            with tempfile.TemporaryDirectory() as tmpdir:
                # Write .cs code
                cs_path = os.path.join(tmpdir, "Program.cs")
                with open(cs_path, "w", encoding="utf-8") as f:
                    f.write(code)
                    
                # Write .csproj
                csproj_path = os.path.join(tmpdir, "Project.csproj")
                with open(csproj_path, "w", encoding="utf-8") as f:
                    f.write(csproj_content)
                    
                # Check if dotnet is installed
                if not shutil.which("dotnet"):
                    raise FileNotFoundError("dotnet CLI not found in system PATH.")
                    
                # Run dotnet build
                res = subprocess.run(
                    ["dotnet", "build", csproj_path, "-c", "Debug"],
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=False
                )
                
                if res.returncode != 0:
                    result.success = False
                    # Parse build errors from stdout/stderr
                    # Pattern: Program.cs(12,24): error CS1002: ; expected
                    output = res.stdout + res.stderr
                    for line in output.splitlines():
                        m = re.search(r'Program\.cs\((\d+),(\d+)\):\s*(error|warning)\s+(\w+):\s*(.*)', line)
                        if m:
                            line_no = int(m.group(1))
                            col_no = int(m.group(2))
                            severity = m.group(3)
                            err_code = m.group(4)
                            msg = m.group(5)
                            
                            issue = Issue(
                                line=line_no,
                                column=col_no,
                                message=f"{err_code}: {msg}",
                                tool="dotnet-build",
                                severity=severity
                            )
                            if severity == "error":
                                result.compiler_errors.append(issue)
                            else:
                                result.warnings.append(issue)
                                
        except FileNotFoundError:
            result.compiler_available = False
            result.warnings.append(Issue(message="dotnet SDK is not installed or not in PATH. Cannot verify C# syntax locally.", tool="dotnet", severity="info"))
        except Exception as e:
            result.warnings.append(Issue(message=f"C# verification failed: {str(e)}", tool="dotnet", severity="info"))

        return result
