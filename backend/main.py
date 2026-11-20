from fastapi import FastAPI, HTTPException, Request, Response, BackgroundTasks
from pydantic import BaseModel
from typing import Optional
from groq import Groq
from fastapi.middleware.cors import CORSMiddleware
import os
import hmac
import hashlib
import re
from dotenv import load_dotenv

# Import our custom modules
from backend.analyzers import perform_static_analysis
from backend.database import init_db, save_review, get_all_reviews, get_review_by_id, delete_review_by_id
from backend.github_utils import fetch_pr_diff, parse_git_diff, fetch_file_content, post_pr_comment, post_pr_summary_comment

load_dotenv()

# Initialize Groq client
client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

app = FastAPI()

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
def startup_event():
    init_db()

# Request model
class CodeRequest(BaseModel):
    code: str
    language: str = "auto"
    filename: Optional[str] = None
    repo_name: Optional[str] = None
    pr_number: Optional[int] = None
    commit_sha: Optional[str] = None

# API endpoints
def merge_review_findings(ai_review: str, static_analysis: dict) -> str:
    """
    Combines compiler/linter/static analysis findings with Groq AI review output.
    Ensures no findings are lost and reports represent the exact union.
    """
    # 1. Parse static analysis findings
    local_syntax = []
    for cat in ["syntax_errors", "compiler_errors"]:
        for issue in static_analysis.get(cat, []):
            line_str = f"Line {issue['line']}" if issue.get('line') else "Unknown line"
            col_str = f", Col {issue['column']}" if issue.get('column') else ""
            local_syntax.append(
                f"* Issue: Syntax error/warning detected by {issue['tool'].upper()} at {line_str}{col_str}\n"
                f"  Reason: {issue['message']}\n"
                f"  Confidence: High Confidence"
            )
            
    local_security = []
    for issue in static_analysis.get("security_issues", []):
        line_str = f"Line {issue['line']}" if issue.get('line') else "Unknown line"
        local_security.append(
            f"* Issue: Security issue detected by {issue['tool'].upper()} at {line_str}\n"
            f"  Reason: {issue['message']}\n"
            f"  Confidence: High Confidence"
        )
        
    local_opt = []
    for issue in static_analysis.get("optimization_issues", []):
        line_str = f"Line {issue['line']}" if issue.get('line') else "Unknown line"
        local_opt.append(
            f"* Issue: Optimization issue detected by {issue['tool'].upper()} at {line_str}\n"
            f"  Reason: {issue['message']}\n"
            f"  Confidence: High Confidence"
        )
        
    local_warnings = []
    for issue in static_analysis.get("warnings", []):
        line_str = f"Line {issue['line']}" if issue.get('line') else "Unknown line"
        if "not found in" in issue['message'] or "not installed" in issue['message']:
            local_warnings.append(f"- [SYSTEM WARNING] {issue['message']}")
        else:
            local_syntax.append(
                f"* Issue: Linter warning detected by {issue['tool'].upper()} at {line_str}\n"
                f"  Reason: {issue['message']}\n"
                f"  Confidence: High Confidence"
            )

    # 2. Split AI review into sections
    sections = {}
    current_section = None
    headers = [
        "Syntax Errors:",
        "Bugs:",
        "Security Issues:",
        "Optimization Issues:",
        "Potential Concerns:",
        "Suggestions:"
    ]
    
    for line in ai_review.splitlines():
        matched_header = None
        for h in headers:
            h_clean = h.rstrip(":").lower()
            line_clean = line.strip().rstrip(":").lower()
            if line_clean == h_clean or line.strip().lower().startswith(h.lower()):
                matched_header = h
                break
                
        if matched_header:
            current_section = matched_header
            sections[current_section] = []
        elif current_section:
            sections[current_section].append(line)
        else:
            if "intro" not in sections:
                sections["intro"] = []
            sections["intro"].append(line)

    def is_empty_or_no_issue(content_lines):
        content = "\n".join(content_lines).strip().lower()
        return (
            not content 
            or content == "none" 
            or content == "no issue" 
            or content == "no issues" 
            or "no issues found" in content 
            or "no syntax errors" in content 
            or "no bugs" in content 
            or "no security vulnerabilities" in content
            or "no potential concerns" in content
            or "no suggestions" in content
        )

    # 3. Merge findings category by category
    # Syntax Section
    if local_syntax:
        if is_empty_or_no_issue(sections.get("Syntax Errors:", [])):
            sections["Syntax Errors:"] = local_syntax
        else:
            ai_lines = [l for l in sections.get("Syntax Errors:", []) if not is_empty_or_no_issue([l])]
            sections["Syntax Errors:"] = local_syntax + [""] + ai_lines
            
    # Security Section
    if local_security:
        if is_empty_or_no_issue(sections.get("Security Issues:", [])):
            sections["Security Issues:"] = local_security
        else:
            ai_lines = [l for l in sections.get("Security Issues:", []) if not is_empty_or_no_issue([l])]
            sections["Security Issues:"] = local_security + [""] + ai_lines
            
    # Optimization Section
    if local_opt:
        if is_empty_or_no_issue(sections.get("Optimization Issues:", [])):
            sections["Optimization Issues:"] = local_opt
        else:
            ai_lines = [l for l in sections.get("Optimization Issues:", []) if not is_empty_or_no_issue([l])]
            sections["Optimization Issues:"] = local_opt + [""] + ai_lines

    # 4. Reconstruct report
    reconstructed = []
    
    if local_warnings:
        reconstructed.append("System Warnings:")
        reconstructed.extend(local_warnings)
        reconstructed.append("")

    if "intro" in sections:
        intro_filtered = [l for l in sections["intro"] if l.strip()]
        if intro_filtered:
            reconstructed.extend(intro_filtered)
            reconstructed.append("")
        
    for h in headers:
        reconstructed.append(h)
        lines_content = sections.get(h, [])
        if is_empty_or_no_issue(lines_content):
            reconstructed.append("None")
        else:
            reconstructed.extend(lines_content)
        reconstructed.append("")
        
    return "\n".join(reconstructed)

def extract_quick_summary(reconstructed_review: str, static_analysis: dict) -> str:
    """
    Parses compiler issues and AI review bullet points, generating a concise,
    bulleted list of major findings. Prepend this to the detailed review.
    """
    sections = {}
    current_section = None
    headers = [
        "Syntax Errors:",
        "Bugs:",
        "Security Issues:",
        "Optimization Issues:",
        "Potential Concerns:",
        "Suggestions:"
    ]
    
    for line in reconstructed_review.splitlines():
        matched_header = None
        for h in headers:
            h_clean = h.rstrip(":").lower()
            line_clean = line.strip().rstrip(":").lower()
            if line_clean == h_clean or line.strip().lower().startswith(h.lower()):
                matched_header = h
                break
        if matched_header:
            current_section = matched_header
            sections[current_section] = []
        elif current_section:
            sections[current_section].append(line)
            
    confirmed_items = []
    
    # Extract only from confirmed categories (High/Medium Confidence)
    confirmed_categories = ["Syntax Errors:", "Bugs:", "Security Issues:", "Optimization Issues:"]
    for cat in confirmed_categories:
        lines = sections.get(cat, [])
        for line in lines:
            cleaned = line.strip()
            # Match: * Issue: <description>
            m = re.match(r"^[-*+]\s*(\*\*)?Issue(\*\*)?:\s*(.*)", cleaned, re.IGNORECASE)
            if m:
                desc = m.group(3).strip()
                if desc and desc.lower() not in ["none", "no issues found", "no syntax errors"]:
                    confirmed_items.append(desc)
                    
    # Deduplicate preserving order
    unique_items = []
    seen = set()
    for item in confirmed_items:
        short_item = item.split(".")[0].strip()
        if len(short_item) > 120:
            short_item = short_item[:117] + "..."
        if short_item.lower() not in seen:
            seen.add(short_item.lower())
            unique_items.append(short_item)
            
    summary_text = "Quick Summary:\n\n"
    if unique_items:
        for item in unique_items:
            summary_text += f"* {item}\n"
    else:
        summary_text += "* No confirmed issues detected.\n"
        
        # If no confirmed issues exist, optionally show Potential Concerns and Suggestions
        potential_items = []
        suggestion_items = []
        
        potential_lines = sections.get("Potential Concerns:", [])
        for line in potential_lines:
            cleaned = line.strip()
            m = re.match(r"^[-*+]\s*(\*\*)?Issue(\*\*)?:\s*(.*)", cleaned, re.IGNORECASE)
            if m:
                desc = m.group(3).strip()
                if desc and desc.lower() not in ["none"]:
                    potential_items.append(desc)
            elif cleaned.startswith(('-', '*', '+')):
                item = cleaned.lstrip('-*+ ').strip()
                if item and not any(kw in item.lower() for kw in ["no issue", "none", "no potential concerns"]):
                    potential_items.append(item)
                    
        suggestion_lines = sections.get("Suggestions:", [])
        for line in suggestion_lines:
            cleaned = line.strip()
            m = re.match(r"^[-*+]\s*(\*\*)?(Suggestion|Issue)(\*\*)?:\s*(.*)", cleaned, re.IGNORECASE)
            if m:
                desc = m.group(4).strip()
                if desc and desc.lower() not in ["none"]:
                    suggestion_items.append(desc)
            elif cleaned.startswith(('-', '*', '+')):
                item = cleaned.lstrip('-*+ ').strip()
                if item and not any(kw in item.lower() for kw in ["no issue", "none", "no suggestions"]):
                    suggestion_items.append(item)
                    
        if potential_items:
            summary_text += "\nPotential Concerns:\n"
            seen_p = set()
            for item in potential_items:
                short_item = item.split(".")[0].strip()
                if len(short_item) > 120:
                    short_item = short_item[:117] + "..."
                if short_item.lower() not in seen_p:
                    seen_p.add(short_item.lower())
                    summary_text += f"* {short_item}\n"
                    
        if suggestion_items:
            summary_text += "\nSuggestions:\n"
            seen_s = set()
            for item in suggestion_items:
                short_item = item.split(".")[0].strip()
                if len(short_item) > 120:
                    short_item = short_item[:117] + "..."
                if short_item.lower() not in seen_s:
                    seen_s.add(short_item.lower())
                    summary_text += f"* {short_item}\n"
                    
    return f"{summary_text}\n---\n\nDetailed Review:\n{reconstructed_review}"

@app.post("/review")
def review_code(data: CodeRequest):
    # Perform local pluggable static analysis
    static_analysis = perform_static_analysis(
        code=data.code, 
        language=data.language, 
        filename=data.filename
    )
    detected_lang = static_analysis["language"]
    compiler_available = static_analysis.get("compiler_available", True)

    # Format findings list into textual representation for Groq
    findings_text = ""
    for category in ["syntax_errors", "compiler_errors", "security_issues", "optimization_issues", "warnings"]:
        issues = static_analysis.get(category, [])
        if issues:
            findings_text += f"\n- {category.upper()}:\n"
            for issue in issues:
                line_str = f"Line {issue['line']}" if issue.get('line') else "Unknown Line"
                col_str = f", Col {issue['column']}" if issue.get('column') else ""
                findings_text += f"  * {line_str}{col_str} ({issue['tool']}): {issue['message']}\n"

    # Build prompt for Groq
    prompt = f"""You are a professional software engineer, compiler auditor, and security reviewer.
Your primary objective is finding actual defects and concerns in code with high precision and correctness. Never assume code is correct.
Analyze the following source code and provide comprehensive review feedback.

Programming Language: {detected_lang}

CRITICAL RULES:
1. PRIORITIZE PRECISION OVER QUANTITY. It is much better to report fewer, highly accurate findings than many speculative or uncertain findings.
2. DO NOT invent issues based on assumptions or speculations. Never assume variables might be None, empty, or invalid unless there is direct evidence in the code.
3. Every single finding must use the following exact structure:
   * Issue: [Describe the issue in 1 sentence]
     Reason: [Explain why it occurs in 1 concise sentence]
     Confidence: [High Confidence | Medium Confidence | Low Confidence]
4. Classify confidence levels strictly using these definitions:
   - High Confidence: Compiler/linter/static analyzer verified findings, or deterministic language rule violations.
   - Medium Confidence: Strong AI evidence from the code.
   - Low Confidence: Assumptions, speculation, missing context, possible edge cases.
5. Location of findings:
   - All Low Confidence findings MUST be placed under "Potential Concerns". Do NOT place them under "Syntax Errors", "Bugs", "Security Issues", or "Optimization Issues".
   - Place confirmed findings (High/Medium Confidence) under the appropriate categories: "Syntax Errors", "Bugs", "Security Issues", or "Optimization Issues".
   - Place style improvements, conventions, or best practices under "Suggestions".

Return your report in this exact format:

Syntax Errors:
[List Syntax Error findings here using the required format, or "None" if there are none]

Bugs:
[List Bug findings here using the required format, or "None" if there are none]

Security Issues:
[List Security Issue findings here using the required format, or "None" if there are none]

Optimization Issues:
[List Optimization Issue findings here using the required format, or "None" if there are none]

Potential Concerns:
[List Potential Concern findings here (Low Confidence) using the required format, or "None" if there are none]

Suggestions:
[List Suggestion findings here using the required format, or "None" if there are none]
"""

    if compiler_available:
        prompt += f"""
Note: A local compiler/linter is available. We have run it on the code, and here are the findings:
{findings_text or "No issues found by local compiler."}

Please explain these compiler/linter findings using the required format (classify them as High Confidence), add any missing context, and also inspect the code for other bugs, security threats, or optimizations that the compiler might have missed.
"""
    else:
        prompt += f"""
Note: The local compiler/linter for {detected_lang} is NOT available in this environment.
You must manually and carefully check the code yourself for structural syntax errors, such as:
- Unclosed curly braces, parentheses, brackets, or quotes.
- Missing semicolons, colons, or proper indentation.
- Incomplete declarations, definitions, or statements.
"""

    prompt += f"""
Code:
{data.code}
"""

    try:
        # Send request to Groq AI
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )
        ai_review_raw = response.choices[0].message.content
        # Merge local static analysis findings with AI review outputs
        ai_review_merged = merge_review_findings(ai_review_raw, static_analysis)
        ai_review = extract_quick_summary(ai_review_merged, static_analysis)
    except Exception as e:
        fallback_sections = {
            "Syntax Errors:": [],
            "Bugs:": [],
            "Security Issues:": [],
            "Optimization Issues:": [],
            "Potential Concerns:": [],
            "Suggestions:": []
        }
        
        for issue in static_analysis.get("syntax_errors", []) + static_analysis.get("compiler_errors", []):
            line_str = f"Line {issue['line']}" if issue.get('line') else "Unknown Line"
            col_str = f", Col {issue['column']}" if issue.get('column') else ""
            fallback_sections["Syntax Errors:"].append(
                f"* Issue: Syntax error/warning detected by {issue['tool'].upper()} at {line_str}{col_str}\n"
                f"  Reason: {issue['message']}\n"
                f"  Confidence: High Confidence"
            )
            
        for issue in static_analysis.get("security_issues", []):
            line_str = f"Line {issue['line']}" if issue.get('line') else "Unknown Line"
            fallback_sections["Security Issues:"].append(
                f"* Issue: Security issue detected by {issue['tool'].upper()} at {line_str}\n"
                f"  Reason: {issue['message']}\n"
                f"  Confidence: High Confidence"
            )
            
        for issue in static_analysis.get("optimization_issues", []):
            line_str = f"Line {issue['line']}" if issue.get('line') else "Unknown Line"
            fallback_sections["Optimization Issues:"].append(
                f"* Issue: Optimization issue detected by {issue['tool'].upper()} at {line_str}\n"
                f"  Reason: {issue['message']}\n"
                f"  Confidence: High Confidence"
            )
            
        for issue in static_analysis.get("warnings", []):
            line_str = f"Line {issue['line']}" if issue.get('line') else "Unknown Line"
            if "not found in" in issue['message'] or "not installed" in issue['message']:
                fallback_sections["Suggestions:"].append(
                    f"* Issue: System Warning\n"
                    f"  Reason: {issue['message']}\n"
                    f"  Confidence: High Confidence"
                )
            else:
                fallback_sections["Syntax Errors:"].append(
                    f"* Issue: Linter warning detected by {issue['tool'].upper()} at {line_str}\n"
                    f"  Reason: {issue['message']}\n"
                    f"  Confidence: High Confidence"
                )

        fallback_reconstructed = []
        for h in ["Syntax Errors:", "Bugs:", "Security Issues:", "Optimization Issues:", "Potential Concerns:", "Suggestions:"]:
            fallback_reconstructed.append(h)
            lines_content = fallback_sections.get(h, [])
            if not lines_content:
                fallback_reconstructed.append("None")
            else:
                fallback_reconstructed.extend(lines_content)
            fallback_reconstructed.append("")
            
        ai_review_raw = f"Error during AI analysis: {str(e)}\n\n" + "\n".join(fallback_reconstructed)
        ai_review_merged = ai_review_raw
        ai_review = extract_quick_summary(ai_review_merged, static_analysis)

    # Save to SQLite database
    try:
        review_id = save_review(
            language=detected_lang,
            code=data.code,
            review=ai_review,
            static_analysis=static_analysis,
            repo_name=data.repo_name,
            pr_number=data.pr_number,
            commit_sha=data.commit_sha
        )
    except Exception as e:
        print(f"Failed to save review: {e}")
        review_id = None

    return {
        "id": review_id,
        "language": detected_lang,
        "static_analysis": static_analysis,
        "review": ai_review
    }

@app.get("/history")
def get_history():
    try:
        history = get_all_reviews()
        return history
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/review/{review_id}")
def get_review(review_id: int):
    review = get_review_by_id(review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return review

@app.delete("/review/{review_id}")
def delete_review(review_id: int):
    success = delete_review_by_id(review_id)
    if not success:
        raise HTTPException(status_code=404, detail="Review not found")
    return {"message": "Review deleted successfully"}

def verify_github_signature(raw_body: bytes, signature_header: Optional[str]) -> bool:
    """
    Verifies that the signature in the header matches the HMAC-SHA256 signature of the raw body
    calculated with GITHUB_WEBHOOK_SECRET.
    """
    if not signature_header:
        return False
        
    secret = os.getenv("GITHUB_WEBHOOK_SECRET")
    if not secret:
        print("[Webhook] Webhook secret GITHUB_WEBHOOK_SECRET is not configured.")
        return False
        
    if not signature_header.startswith("sha256="):
        return False
        
    signature_hash = signature_header[7:]
    key = secret.encode("utf-8")
    expected_hash = hmac.new(key, raw_body, hashlib.sha256).hexdigest()
    
    return hmac.compare_digest(expected_hash, signature_hash)

async def process_pull_request_review(
    repo_owner: str,
    repo_name: str,
    pr_number: int,
    head_sha: str,
    head_branch: str,
    base_branch: str
):
    """
    Background task that will coordinate downloading the PR diff, analyzing the 
    modified files, and writing inline reviews back to GitHub.
    """
    print(f"[Worker] Starting background review processing for {repo_owner}/{repo_name} PR #{pr_number}...")
    
    try:
        # Fetch the Pull Request diff
        diff_text = await fetch_pr_diff(repo_owner, repo_name, pr_number)
        print(f"[Worker] Successfully downloaded PR diff. Length: {len(diff_text)} chars.")
    except Exception as e:
        print(f"[Worker] Failed to fetch PR diff: {e}")
        return
        
    try:
        # Parse the unified git diff to determine modified files & lines
        changed_lines_map = parse_git_diff(diff_text)
        print(f"[Worker] Successfully parsed PR diff. Files changed mapping: {changed_lines_map}")
    except Exception as e:
        print(f"[Worker] Failed to parse PR diff: {e}")
        return
        
    # Track posted comments to avoid duplication
    posted_comments = set()
    
    # Regex pattern to parse individual findings from the AI review markdown text
    finding_pattern = re.compile(
        r"^\s*[-*+]\s*(?:\*\*)?Issue(?:\*\*)?:\s*(.*?)\n\s*Reason:\s*(.*?)\n\s*Confidence:\s*(.*?)(?=\n\s*[-*+]\s*(?:\*\*)?Issue(?:\*\*)?:|\n\n|\Z)",
        re.MULTILINE | re.DOTALL | re.IGNORECASE
    )

    # Download and review each modified file
    for file_path, changed_lines in changed_lines_map.items():
        print(f"[Worker] Fetching contents of '{file_path}' at commit '{head_sha}'...")
        try:
            file_content = await fetch_file_content(repo_owner, repo_name, file_path, head_sha)
            print(f"[Worker] Successfully downloaded '{file_path}' ({len(file_content)} chars).")
        except Exception as e:
            print(f"[Worker] Failed to download '{file_path}': {e}")
            continue
            
        print(f"[Worker] Analyzing file '{file_path}'...")
        try:
            # Package request payload to reuse the current review endpoint logic
            filename = os.path.basename(file_path)
            request_data = CodeRequest(
                code=file_content,
                language="auto",
                filename=filename,
                repo_name=f"{repo_owner}/{repo_name}",
                pr_number=pr_number,
                commit_sha=head_sha
            )
            
            # Execute existing compiler/linter analysis and AI reviewer logic
            review_result = review_code(request_data)
            print(f"[Worker] Successfully analyzed '{file_path}'. Review ID: {review_result.get('id')}")
            
            # A. Process static analysis compiler findings
            static_analysis = review_result.get("static_analysis", {})
            for category in ["syntax_errors", "compiler_errors", "security_issues", "optimization_issues", "warnings"]:
                for issue in static_analysis.get(category, []):
                    line = issue.get("line")
                    if line and line in changed_lines:
                        body = (
                            f"### 🔴 Compiler/Linter Finding ({category.replace('_', ' ').title()})\n"
                            f"**Tool**: `{issue.get('tool', 'analyzer')}`\n"
                            f"**Issue**: {issue.get('message')}\n\n"
                            f"_Auto-detected by the AI Code Reviewer pipeline._"
                        )
                        comment_key = (file_path, line, body)
                        if comment_key not in posted_comments:
                            try:
                                await post_pr_comment(repo_owner, repo_name, pr_number, head_sha, file_path, line, body)
                                posted_comments.add(comment_key)
                                print(f"[Worker] Posted inline compiler comment on '{file_path}' line {line}.")
                            except Exception as e:
                                print(f"[Worker] Error posting compiler comment on '{file_path}' line {line}: {e}")
                                
            # B. Process AI findings
            ai_review_text = review_result.get("review", "")
            for match in finding_pattern.finditer(ai_review_text):
                issue_desc = match.group(1).strip()
                reason_desc = match.group(2).strip()
                confidence = match.group(3).strip()
                
                finding_text = f"{issue_desc} {reason_desc}"
                line_match = re.search(r"\bline[s]?\s*[:]?\s*(\d+)", finding_text, re.IGNORECASE)
                if line_match:
                    line_num = int(line_match.group(1))
                    if line_num in changed_lines:
                        body = (
                            f"### 🤖 AI Code Review Finding\n"
                            f"**Issue**: {issue_desc}\n"
                            f"**Reason**: {reason_desc}\n"
                            f"**Confidence**: `{confidence}`\n\n"
                            f"_Generated by Groq AI._"
                        )
                        comment_key = (file_path, line_num, body)
                        if comment_key not in posted_comments:
                            try:
                                await post_pr_comment(repo_owner, repo_name, pr_number, head_sha, file_path, line_num, body)
                                posted_comments.add(comment_key)
                                print(f"[Worker] Posted inline AI comment on '{file_path}' line {line_num}.")
                            except Exception as e:
                                print(f"[Worker] Error posting AI comment on '{file_path}' line {line_num}: {e}")
                                
        except Exception as e:
            print(f"[Worker] Failed to analyze '{file_path}': {e}")
            continue

    # C. Post high-level summary comment on the Pull Request
    summary_body = (
        f"## 🛠️ AI Code Review Summary\n\n"
        f"I have reviewed the Pull Request #{pr_number} at commit `{head_sha[:8]}`.\n\n"
        f"### 📂 Files Reviewed:\n"
    )
    for reviewed_file in changed_lines_map.keys():
        summary_body += f"- `{reviewed_file}`\n"
        
    summary_body += "\nInline review comments have been posted for specific file changes. You can view the full history and run manual analysis in the web app dashboard."
    
    try:
        await post_pr_summary_comment(repo_owner, repo_name, pr_number, summary_body)
        print("[Worker] Posted top-level Pull Request review summary comment.")
    except Exception as e:
        print(f"[Worker] Error posting top-level PR summary comment: {e}")
        
    print(f"[Worker] Completed background review processing for PR #{pr_number}.")

@app.post("/webhook/github")
async def github_webhook(request: Request, response: Response, background_tasks: BackgroundTasks):
    # Read raw request body and HTTP headers
    raw_body = await request.body()
    github_event = request.headers.get("X-GitHub-Event")
    github_signature = request.headers.get("X-Hub-Signature-256")
    
    # Verify signature
    if not verify_github_signature(raw_body, github_signature):
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    # Log the required headers
    print(f"[Webhook] X-GitHub-Event: {github_event}")
    print(f"[Webhook] X-Hub-Signature-256: {github_signature}")
    
    # Filter event types
    if github_event != "pull_request":
        print(f"[Webhook] Ignoring non-PR event: {github_event}")
        return {"message": "Ignored event"}
        
    # Parse the JSON payload
    try:
        payload = await request.json()
    except Exception as e:
        print(f"[Webhook] Error parsing JSON payload: {e}")
        raise HTTPException(status_code=400, detail="Invalid JSON payload")
        
    # Filter PR action types
    action = payload.get("action")
    if action not in ["opened", "synchronize", "reopened"]:
        print(f"[Webhook] Ignoring unsupported PR action: {action}")
        return {"message": "Ignored action"}
        
    # Extract and validate required webhook payload fields
    try:
        repo_owner = payload["repository"]["owner"]["login"]
        repo_name = payload["repository"]["name"]
        pr_number = payload["number"]
        head_sha = payload["pull_request"]["head"]["sha"]
        head_branch = payload["pull_request"]["head"]["ref"]
        base_branch = payload["pull_request"]["base"]["ref"]
    except KeyError as e:
        print(f"[Webhook] Missing key in payload: {e}")
        raise HTTPException(status_code=400, detail=f"Missing required webhook field: {e}")
        
    if not (repo_owner and repo_name and pr_number and head_sha and head_branch and base_branch):
        raise HTTPException(status_code=400, detail="One or more required payload fields are empty")
        
    # Log values clearly
    print(f"[Webhook] Repository Owner: {repo_owner}")
    print(f"[Webhook] Repository Name: {repo_name}")
    print(f"[Webhook] PR Number: {pr_number}")
    print(f"[Webhook] Head SHA: {head_sha}")
    print(f"[Webhook] Head Branch: {head_branch}")
    print(f"[Webhook] Base Branch: {base_branch}")
    
    # Queue the background processing task
    background_tasks.add_task(
        process_pull_request_review,
        repo_owner=repo_owner,
        repo_name=repo_name,
        pr_number=pr_number,
        head_sha=head_sha,
        head_branch=head_branch,
        base_branch=base_branch
    )
    
    # Set status code to 202 Accepted
    response.status_code = 202
    return {
        "message": "Webhook accepted, processing review in background",
        "repository": f"{repo_owner}/{repo_name}",
        "pull_request": pr_number,
        "head_sha": head_sha,
        "head_branch": head_branch,
        "base_branch": base_branch
    }