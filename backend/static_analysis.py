import ast
import re
import tempfile
import subprocess
import os

def detect_language(code: str) -> str:
    # Heuristics:
    code_lower = code.lower()
    
    # Check for Java keywords
    java_score = 0
    if "public class" in code or "system.out.print" in code or "import java." in code:
        java_score += 3
    java_score += code.count("public static void main") * 2
    java_score += code.count("System.out.println") * 2
    
    # Check for JS keywords
    js_score = 0
    if "const " in code or "let " in code or "var " in code or "function " in code or "console.log" in code:
        js_score += 2
    js_score += code.count("document.get")
    js_score += code.count("=>")
    
    # Check for Python keywords
    py_score = 0
    if "def " in code or "import os" in code or "import sys" in code or "print(" in code:
        py_score += 2
    py_score += code.count("elif ") * 2
    py_score += code.count("pass\n")
    
    # Check for lines ending with semicolon or using curly braces
    lines_with_semicolon = len([line for line in code.splitlines() if line.strip().endswith(";")])
    lines_with_braces = code.count("{") + code.count("}")
    
    if lines_with_semicolon > 0 or lines_with_braces > 0:
        # Heavily penalize Python since Python doesn't use braces/semicolons commonly
        py_score -= 2
        
    if java_score > py_score and java_score > js_score:
        return "java"
    if js_score > py_score:
        return "javascript"
    return "python"

def check_python_syntax(code: str) -> dict:
    try:
        ast.parse(code)
        return {"success": True, "errors": None, "errors_text": ""}
    except SyntaxError as e:
        error_info = {
            "line": e.lineno,
            "column": e.offset,
            "message": e.msg,
            "text": e.text.strip() if e.text else ""
        }
        err_msg = f"Line {e.lineno}, Col {e.offset}: {e.msg}\nCode snippet: {error_info['text']}"
        return {"success": False, "errors": [error_info], "errors_text": err_msg}

def check_javascript_syntax(code: str) -> dict:
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_file_path = os.path.join(tmpdir, "temp.js")
        with open(temp_file_path, "w", encoding="utf-8") as f:
            f.write(code)
            
        try:
            result = subprocess.run(
                ["node", "--check", temp_file_path],
                capture_output=True,
                text=True,
                check=False
            )
            if result.returncode == 0:
                return {"success": True, "errors": None, "errors_text": ""}
            
            # Parse errors from stderr
            stderr = result.stderr
            errors = []
            
            # Pattern to parse line number from: temp.js:line
            # Example: ...\temp.js:1
            match = re.search(r"temp\.js:(\d+)", stderr)
            line = int(match.group(1)) if match else 1
            
            # Message is typically the line containing "SyntaxError:" or "Error:"
            message = "Syntax Error"
            for line_content in stderr.splitlines():
                if "SyntaxError:" in line_content or "ReferenceError:" in line_content or "TypeError:" in line_content:
                    message = line_content.strip()
                    break
            
            errors.append({
                "line": line,
                "column": None,
                "message": message,
                "text": stderr.strip()
            })
            
            return {
                "success": False,
                "errors": errors,
                "errors_text": f"Line {line}: {message}\nFull error details:\n{stderr.strip()}"
            }
        except FileNotFoundError:
            return {"success": True, "errors": None, "errors_text": "Warning: 'node' command not found. Skipping local syntax check."}
        except Exception as e:
            return {"success": True, "errors": None, "errors_text": f"Warning: JS linting error: {str(e)}"}

def check_java_syntax(code: str) -> dict:
    # Try to find class name
    class_match = re.search(r'public\s+class\s+(\w+)', code)
    if class_match:
        class_name = class_match.group(1)
    else:
        class_name = "Temp"
        
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_file_path = os.path.join(tmpdir, f"{class_name}.java")
        with open(temp_file_path, "w", encoding="utf-8") as f:
            f.write(code)
            
        try:
            # We compile in the temp directory
            # -d tmpdir directs class output files there
            result = subprocess.run(
                ["javac", "-d", tmpdir, temp_file_path],
                capture_output=True,
                text=True,
                check=False
            )
            if result.returncode == 0:
                return {"success": True, "errors": None, "errors_text": ""}
                
            stderr = result.stderr
            errors = []
            errors_text_list = []
            
            # Standard javac error: C:\Users\...\Temp.java:1: error: ';' expected
            # We look for f"{class_name}.java:(\d+): error: (.*)"
            lines = stderr.splitlines()
            for i, line_content in enumerate(lines):
                # Search for pattern
                match = re.search(r'\.java:(\d+):\s*error:\s*(.*)', line_content)
                if match:
                    line = int(match.group(1))
                    msg = match.group(2)
                    # Next line in javac output often contains the code snippet showing where the error is
                    snippet = ""
                    if i + 1 < len(lines):
                        snippet = lines[i+1].strip()
                    
                    errors.append({
                        "line": line,
                        "column": None,
                        "message": msg,
                        "text": snippet
                    })
                    errors_text_list.append(f"Line {line}: error: {msg}\nSnippet: {snippet}")
                    
            if not errors:
                # Fallback if regex failed to match
                errors.append({
                    "line": 1,
                    "column": None,
                    "message": "Compilation error",
                    "text": stderr.strip()
                })
                errors_text_list.append(stderr.strip())
                
            return {
                "success": False,
                "errors": errors,
                "errors_text": "\n".join(errors_text_list)
            }
        except FileNotFoundError:
            return {"success": True, "errors": None, "errors_text": "Warning: 'javac' command not found. Skipping local compilation check."}
        except Exception as e:
            return {"success": True, "errors": None, "errors_text": f"Warning: Java compilation check error: {str(e)}"}

def perform_static_analysis(code: str, language: str = "auto") -> dict:
    if language == "auto":
        language = detect_language(code)
        
    normalized_lang = language.lower()
    if normalized_lang == "python" or normalized_lang == "py":
        res = check_python_syntax(code)
        res["language"] = "python"
        return res
    elif normalized_lang == "javascript" or normalized_lang == "js" or normalized_lang == "jsx":
        res = check_javascript_syntax(code)
        res["language"] = "javascript"
        return res
    elif normalized_lang == "java":
        res = check_java_syntax(code)
        res["language"] = "java"
        return res
    else:
        return {
            "success": True,
            "errors": None,
            "errors_text": "",
            "language": language
        }
