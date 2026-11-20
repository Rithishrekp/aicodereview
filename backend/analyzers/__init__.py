from typing import Optional
from .detector import detect_language
from .registry import get_analyzer
from .base import Issue

def check_bracket_balance(code: str) -> list:
    """
    Checks if curly braces {}, parentheses (), and square brackets [] are balanced.
    Correctly ignores comments (single-line #, //, -- and multi-line /* ... */)
    and string literals (single, double, backtick, and Python triple quotes).
    """
    stack = []
    mapping = {')': '(', '}': '{', ']': '['}
    errors = []
    
    in_string = False
    string_char = None
    in_triple_string = False
    triple_char = None
    in_single_line_comment = False
    in_multi_line_comment = False
    
    lines = code.splitlines()
    for line_idx, line in enumerate(lines):
        line_num = line_idx + 1
        col_idx = 0
        in_single_line_comment = False
        
        while col_idx < len(line):
            # Check triple quotes first (Python)
            if not in_multi_line_comment and not in_single_line_comment:
                if in_triple_string:
                    if line[col_idx:col_idx+3] == triple_char:
                        in_triple_string = False
                        col_idx += 3
                        continue
                    if line[col_idx] == '\\': # skip escape char
                        col_idx += 2
                        continue
                    col_idx += 1
                    continue
                    
                if not in_string:
                    if line[col_idx:col_idx+3] in ['"""', "'''"]:
                        in_triple_string = True
                        triple_char = line[col_idx:col_idx+3]
                        col_idx += 3
                        continue

            # Check single/double/backtick strings
            if in_string:
                if line[col_idx] == '\\':
                    col_idx += 2
                    continue
                if line[col_idx] == string_char:
                    in_string = False
                col_idx += 1
                continue
                
            if in_multi_line_comment:
                if line[col_idx:col_idx+2] == '*/':
                    in_multi_line_comment = False
                    col_idx += 2
                    continue
                col_idx += 1
                continue
                
            if in_single_line_comment:
                break
                
            # Check for starting string or comments
            char = line[col_idx]
            
            if char in ['"', "'", '`']:
                in_string = True
                string_char = char
                col_idx += 1
                continue
                
            if line[col_idx:col_idx+2] == '//':
                in_single_line_comment = True
                break
            if line[col_idx:col_idx+2] == '/*':
                in_multi_line_comment = True
                col_idx += 2
                continue
            if line[col_idx:col_idx+2] == '--': # SQL comment
                in_single_line_comment = True
                break
            if char == '#': # Python/Shell comment
                in_single_line_comment = True
                break
                
            # Track brackets
            if char in ['(', '{', '[']:
                stack.append((char, line_num, col_idx + 1))
            elif char in [')', '}', ']']:
                if not stack:
                    errors.append({
                        "line": line_num,
                        "column": col_idx + 1,
                        "message": f"Unexpected closing bracket '{char}' with no matching opening bracket.",
                        "tool": "bracket-balancer"
                    })
                else:
                    open_char, o_line, o_col = stack.pop()
                    if mapping[char] != open_char:
                        errors.append({
                            "line": line_num,
                            "column": col_idx + 1,
                            "message": f"Mismatched closing bracket '{char}'. Expected closing for '{open_char}' (opened at line {o_line}, col {o_col}).",
                            "tool": "bracket-balancer"
                        })
            col_idx += 1
            
    # Unclosed brackets remaining in stack
    while stack:
        open_char, o_line, o_col = stack.pop()
        errors.append({
            "line": o_line,
            "column": o_col,
            "message": f"Unclosed opening bracket '{open_char}'.",
            "tool": "bracket-balancer"
        })
        
    if in_triple_string:
        errors.append({
            "line": len(lines) if lines else 1,
            "column": 1,
            "message": f"Unclosed triple-quoted string {triple_char}.",
            "tool": "bracket-balancer"
        })
    elif in_string:
        errors.append({
            "line": len(lines) if lines else 1,
            "column": 1,
            "message": f"Unclosed string literal starting with {string_char}.",
            "tool": "bracket-balancer"
        })
        
    return errors

def perform_static_analysis(code: str, language: str = "auto", filename: Optional[str] = None) -> dict:
    if language == "auto":
        resolved_lang = detect_language(code, filename)
    else:
        resolved_lang = language
        
    analyzer = get_analyzer(resolved_lang)
    result = analyzer.analyze(code)
    
    # Run universal bracket check to guarantee brace alignment and structural correctness
    bracket_errors = check_bracket_balance(code)
    if bracket_errors:
        result.success = False
        for err in bracket_errors:
            # Avoid duplicate warnings/errors
            exists = any(se.line == err["line"] and se.message == err["message"] for se in result.syntax_errors)
            if not exists:
                result.syntax_errors.append(Issue(
                    line=err["line"],
                    column=err["column"],
                    message=err["message"],
                    tool=err["tool"],
                    severity="error"
                ))
                
    return result.dict()
