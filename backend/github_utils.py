import base64
import os
import re
from pathlib import Path
from typing import Dict, Set, Any
import httpx
from dotenv import load_dotenv

# Resolve paths to backend/.env to load configuration
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(dotenv_path=BASE_DIR / ".env")

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_API_URL = "https://api.github.com"


# ==========================================
# 1. Unified Git Diff Parser
# ==========================================

def parse_git_diff(diff_text: str) -> Dict[str, Set[int]]:
    """
    Parses a standard Git unified diff string and extracts the line numbers of
    added or modified lines in the new versions of the files.
    
    Args:
        diff_text: The raw Git diff string (e.g., from `git diff` or a PR diff).
        
    Returns:
        A dictionary mapping file paths (as strings) to sets of 1-indexed line
        numbers (as integers) representing the lines that were added or modified.
    """
    files_changed: Dict[str, Set[int]] = {}
    current_file: str = None
    new_line_index: int = 0
    
    # Check for empty or invalid diffs
    if not diff_text or not isinstance(diff_text, str):
        return files_changed
        
    for line in diff_text.splitlines():
        # Detect target file header
        if line.startswith("+++ b/"):
            current_file = line[6:]
            if current_file != "dev/null" and current_file not in files_changed:
                files_changed[current_file] = set()
            continue
        elif line.startswith("+++ "):
            current_file = line[4:]
            if current_file != "dev/null" and current_file not in files_changed:
                files_changed[current_file] = set()
            continue
            
        # If the file is being deleted (+++ /dev/null), we ignore its hunks.
        if current_file == "dev/null":
            continue
            
        # Parse hunk header: @@ -start_old,count_old +start_new,count_new @@
        if line.startswith("@@"):
            match = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if match:
                new_line_index = int(match.group(1))
            continue
            
        # Process content lines inside hunks
        if current_file and current_file in files_changed:
            if line.startswith("+") and not line.startswith("+++"):
                files_changed[current_file].add(new_line_index)
                new_line_index += 1
            elif line.startswith("-") and not line.startswith("---"):
                continue
            elif line.startswith(" ") or line == "":
                new_line_index += 1
            elif line.startswith("\\"):
                continue
                
    return {k: v for k, v in files_changed.items() if v}


# ==========================================
# 2. GitHub REST API Integration & Clients
# ==========================================

def _get_headers(accept_header: str = "application/vnd.github+json") -> Dict[str, str]:
    """Generates headers needed to request resource from the GitHub API."""
    headers = {
        "Accept": accept_header,
        "User-Agent": "FastAPI-AI-Code-Reviewer",
        "X-GitHub-Api-Version": "2022-11-28"
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return headers


def _handle_http_error(response: httpx.Response, action_description: str):
    """Processes failed HTTP responses and raises descriptive errors."""
    status = response.status_code
    
    # Rate limit check
    rate_remaining = response.headers.get("X-RateLimit-Remaining")
    if status in (403, 429) and rate_remaining == "0":
        rate_reset = response.headers.get("X-RateLimit-Reset")
        raise RuntimeError(
            f"GitHub API rate limit exceeded while {action_description}. "
            f"Rate limit resets at epoch timestamp: {rate_reset}."
        )
        
    if status == 401:
        raise ValueError(f"Unauthorized (401) while {action_description}. Please check if GITHUB_TOKEN is valid.")
    elif status == 403:
        raise PermissionError(f"Forbidden (403) while {action_description}. Ensure your GITHUB_TOKEN has appropriate scopes.")
    elif status == 404:
        raise FileNotFoundError(f"Resource Not Found (404) while {action_description}. Check owner, repository, pull request, ref, or file path.")
    elif status >= 500:
        raise RuntimeError(f"GitHub Internal Server Error ({status}) while {action_description}. Try again later.")
    else:
        raise RuntimeError(f"Failed to {action_description}. Status: {status}, Response: {response.text}")


async def fetch_pr_diff(owner: str, repo: str, pr_number: int) -> str:
    """
    Downloads the Pull Request diff from the GitHub API.
    
    Args:
        owner: The GitHub repository owner.
        repo: The GitHub repository name.
        pr_number: The Pull Request number.
        
    Returns:
        The raw Git unified diff text.
    """
    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/pulls/{pr_number}"
    headers = _get_headers(accept_header="application/vnd.github.v3.diff")
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers, timeout=15.0)
            if response.status_code != 200:
                _handle_http_error(response, f"fetching diff for PR #{pr_number}")
            return response.text
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Network error while fetching PR #{pr_number} diff: {exc}")


async def fetch_file_content(owner: str, repo: str, file_path: str, ref: str) -> str:
    """
    Downloads the raw contents of a file at a specific commit or branch from GitHub.
    Does not clone the repository. Decodes Base64 content returned by the API.
    
    Args:
        owner: The GitHub repository owner.
        repo: The GitHub repository name.
        file_path: The path to the file in the repository.
        ref: The branch, tag, or commit SHA.
        
    Returns:
        The file contents as a decoded string.
    """
    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/contents/{file_path}"
    headers = _get_headers()
    params = {"ref": ref}
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers, params=params, timeout=15.0)
            if response.status_code != 200:
                _handle_http_error(response, f"fetching content of file '{file_path}' at ref '{ref}'")
            
            data = response.json()
            if not isinstance(data, dict) or "content" not in data:
                raise ValueError(f"Invalid content response structure returned for file '{file_path}'.")
            
            content_b64 = data["content"]
            # Decode the base64 payload. Strip newlines to avoid corruption.
            decoded_bytes = base64.b64decode(content_b64.encode("utf-8"))
            return decoded_bytes.decode("utf-8")
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Network error while fetching file content for '{file_path}': {exc}")


async def post_pr_comment(
    owner: str,
    repo: str,
    pr_number: int,
    commit_id: str,
    path: str,
    line: int,
    body: str
) -> dict:
    """
    Posts an inline review comment to a Pull Request.
    
    Args:
        owner: The GitHub repository owner.
        repo: The GitHub repository name.
        pr_number: The Pull Request number.
        commit_id: The SHA of the commit being reviewed.
        path: The relative path to the file.
        line: The line number in the new version of the file.
        body: The markdown review comment text.
        
    Returns:
        The JSON response dict from GitHub API.
    """
    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/pulls/{pr_number}/comments"
    headers = _get_headers()
    payload = {
        "body": body,
        "commit_id": commit_id,
        "path": path,
        "line": line,
        "side": "RIGHT"
    }
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=headers, json=payload, timeout=15.0)
            if response.status_code not in (200, 201):
                _handle_http_error(response, f"posting inline review comment to PR #{pr_number}")
            return response.json()
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Network error while posting comment to PR #{pr_number}: {exc}")


async def post_pr_summary_comment(owner: str, repo: str, pr_number: int, body: str) -> dict:
    """
    Posts a top-level summary comment on a Pull Request.
    
    Args:
        owner: The GitHub repository owner.
        repo: The GitHub repository name.
        pr_number: The Pull Request number.
        body: The markdown comment body text.
        
    Returns:
        The JSON response dict from GitHub API.
    """
    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/issues/{pr_number}/comments"
    headers = _get_headers()
    payload = {"body": body}
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=headers, json=payload, timeout=15.0)
            if response.status_code not in (200, 201):
                _handle_http_error(response, f"posting top-level PR summary comment to PR #{pr_number}")
            return response.json()
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Network error while posting top-level comment to PR #{pr_number}: {exc}")


# ==========================================
# 3. Demonstration & Sample Usage
# ==========================================

if __name__ == "__main__":
    import asyncio
    
    # 3.1. Local parser check
    diff_sample = """diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -1,3 +1,4 @@
 def hello():
+    print("Hello from testing!")
     return True
"""
    print("--- Running Local Git Diff Parser Check ---")
    local_res = parse_git_diff(diff_sample)
    print("Parsed result:", local_res)
    
    # 3.2. Asynchronous API demo
    async def sample_usage():
        print("\n--- Running GitHub API Integration Demo ---")
        
        # Test targets (adjust values as needed for live runs)
        test_owner = "Rithishrekp"
        test_repo = "aicodereview"
        test_pr = 1
        test_sha = "main"
        test_path = "README.md"
        
        if not GITHUB_TOKEN:
            print("Warning: GITHUB_TOKEN environment variable is not defined in .env.")
            
        try:
            # A. Fetching a PR Diff
            print(f"\nA. Fetching PR diff for {test_owner}/{test_repo} PR #{test_pr}...")
            diff = await fetch_pr_diff(test_owner, test_repo, test_pr)
            print(f"Success! Fetched {len(diff)} characters of unified diff data.")
            print(f"First 150 characters:\n{diff[:150]}...")
            
            # B. Fetching File Contents
            print(f"\nB. Fetching contents of '{test_path}' at ref '{test_sha}'...")
            content = await fetch_file_content(test_owner, test_repo, test_path, test_sha)
            print(f"Success! Fetched {len(content)} characters of file contents.")
            print(f"First 150 characters:\n{content[:150]}...")
            
            # C. Posting a sample PR Review Comment (simulated/safe description)
            print(f"\nC. Prepared to post sample comment. (Comment posting commented out for safety).")
            # To test live comment posting:
            # print("Posting comment...")
            # comment_res = await post_pr_comment(
            #     owner=test_owner,
            #     repo=test_repo,
            #     pr_number=test_pr,
            #     commit_id=test_sha,
            #     path=test_path,
            #     line=1,
            #     body="**AI Code Review Test:** Hello from local pipeline validator!"
            # )
            # print("Post Comment Response:", comment_res)
            
        except Exception as e:
            print(f"\nAPI execution error / demo failed as expected for dummy values: {e}")
            print("Note: Provide valid owner, repo, token, and pull request number to complete successfully.")

    # Run the demo loop
    asyncio.run(sample_usage())
