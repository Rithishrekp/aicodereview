import os
from typing import Optional

def detect_language(code: str, filename: Optional[str] = None) -> str:
    # 1. Detect by file extension first
    if filename:
        ext = os.path.splitext(filename)[1].lower()
        ext_map = {
            ".py": "python",
            ".java": "java",
            ".js": "javascript",
            ".jsx": "javascript",
            ".ts": "typescript",
            ".tsx": "typescript",
            ".cpp": "cpp",
            ".cc": "cpp",
            ".cxx": "cpp",
            ".hpp": "cpp",
            ".h": "c",
            ".c": "c",
            ".cs": "csharp",
            ".go": "go",
            ".rs": "rust",
            ".php": "php",
            ".rb": "ruby",
            ".kt": "kotlin",
            ".kts": "kotlin",
            ".swift": "swift",
            ".scala": "scala",
            ".sc": "scala",
            ".dart": "dart",
            ".r": "r",
            ".sh": "shell",
            ".bash": "shell",
            ".sql": "sql",
            ".yaml": "yaml",
            ".yml": "yaml",
            ".json": "json",
            ".html": "html",
            ".htm": "html",
            ".css": "css"
        }
        if ext in ext_map:
            return ext_map[ext]

    # 2. Heuristic checks based on code keywords and structure
    code_lower = code.lower()
    
    # JSON Check
    import json
    try:
        json.loads(code.strip())
        return "json"
    except ValueError:
        pass

    # HTML Check
    if "<html" in code_lower or "<!doctype html" in code_lower or ("<body" in code_lower and "</body" in code_lower):
        return "html"

    # CSS Check
    if "body {" in code_lower or "margin:" in code_lower and "padding:" in code_lower and ("{" in code and "}" in code):
        if not ("const " in code or "let " in code or "function " in code):
            return "css"

    # SQL Check
    if "select " in code_lower and "from " in code_lower or "create table" in code_lower or "insert into" in code_lower:
        return "sql"

    # Rust Check
    if "fn main(" in code_lower or "use std::" in code_lower or "pub struct " in code_lower:
        return "rust"

    # Go Check
    if "package main" in code_lower or "import (" in code_lower and "fmt" in code_lower:
        return "go"

    # C++ Check
    if "#include <iostream>" in code_lower or "std::cout" in code_lower or "using namespace std" in code_lower:
        return "cpp"

    # C Check
    if "#include <stdio.h>" in code_lower or "printf(" in code_lower:
        return "c"

    # C# Check
    if "using system;" in code_lower or "namespace " in code_lower and "class " in code_lower and "void main" in code_lower:
        return "csharp"

    # Java Check
    if "public class " in code_lower or "system.out.println" in code_lower or "import java." in code_lower:
        return "java"

    # Kotlin Check
    if "fun main(" in code_lower or "val " in code_lower and "var " in code_lower and "fun " in code_lower and not "const" in code_lower:
        return "kotlin"

    # Scala Check
    if "object " in code_lower and "extends app" in code_lower or "def main(args:" in code_lower:
        return "scala"

    # Swift Check
    if "import foundation" in code_lower or "let " in code_lower and "var " in code_lower and "print(" in code_lower and not "def " in code_lower:
        if "func " in code_lower and not "fn " in code_lower:
            return "swift"

    # Dart Check
    if "void main() {" in code_lower and "print(" in code_lower:
        return "dart"

    # PHP Check
    if "<?php" in code_lower or "echo " in code_lower and "$" in code_lower:
        return "php"

    # Ruby Check
    if "def " in code_lower and "end" in code_lower and not ":" in code_lower:
        return "ruby"

    # Shell Check
    if "#!/bin/bash" in code_lower or "#!/bin/sh" in code_lower or "echo " in code_lower and ("if [" in code_lower or "fi" in code_lower):
        return "shell"

    # YAML Check
    if ":" in code_lower and ("---" in code_lower or code.strip().startswith("- ")):
        return "yaml"

    # Python Check
    if "def " in code_lower or "import " in code_lower or "print(" in code_lower:
        return "python"

    # JavaScript / TypeScript Check
    if "const " in code_lower or "let " in code_lower or "function " in code_lower or "console.log" in code_lower:
        if "interface " in code_lower or "type " in code_lower or ":" in code_lower:
            return "typescript"
        return "javascript"

    # Fallback to python as the most common script type
    return "python"
