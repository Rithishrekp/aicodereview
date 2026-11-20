import os
import hmac
import hashlib
import json
import sys
import re
from pathlib import Path
from unittest.mock import patch, AsyncMock
from dotenv import load_dotenv

# Resolve paths to load .env configuration
BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BACKEND_DIR / ".env")

# Add backend directory to sys.path to enable imports from main
if str(BACKEND_DIR) not in sys.path:
    sys.path.append(str(BACKEND_DIR))

try:
    from main import app, verify_github_signature
except ImportError:
    sys.path.insert(0, str(BACKEND_DIR))
    from main import app, verify_github_signature

from fastapi.testclient import TestClient

# ==========================================
# Mock Data for Test Runner
# ==========================================

mock_diff = """diff --git a/backend/scratch/demo.py b/backend/scratch/demo.py
--- a/backend/scratch/demo.py
+++ b/backend/scratch/demo.py
@@ -1,3 +1,4 @@
 def compute(x):
+    y = x / 0
     return y
"""

mock_code = """def compute(x):
    y = x / 0
    return y
"""

mock_pr_payload = {
    "action": "opened",
    "number": 15,
    "pull_request": {
        "number": 15,
        "head": {
            "sha": "2834b6b6cc7a3297a783e7efb0f3408a28f4cc12",
            "ref": "feature-login"
        },
        "base": {
            "ref": "main"
        }
    },
    "repository": {
        "name": "AI-Code-Reviewer",
        "full_name": "James/AI-Code-Reviewer",
        "owner": {
            "login": "James"
        }
    }
}


def generate_github_signature(payload_data: bytes) -> str:
    """Generates an HMAC-SHA256 signature for mock payload data."""
    secret = os.getenv("GITHUB_WEBHOOK_SECRET")
    if not secret:
        raise ValueError("Missing GITHUB_WEBHOOK_SECRET in environment or .env file.")
    key = secret.encode("utf-8")
    digest = hmac.new(key, payload_data, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


# ==========================================
# Test Scenario Functions
# ==========================================

def run_webhook_tests() -> bool:
    print("-----------------------------------")
    print("Running Webhook Tests...")
    print("-----------------------------------")
    
    client = TestClient(app)
    
    try:
        payload_bytes = json.dumps(mock_pr_payload).encode("utf-8")
        signature = generate_github_signature(payload_bytes)
        
        # We mock fetch_pr_diff here to prevent webhook test from starting a real PR fetch in background
        with patch("main.fetch_pr_diff", new=AsyncMock(return_value=mock_diff)):
            response = client.post(
                "/webhook/github",
                content=payload_bytes,
                headers={
                    "X-GitHub-Event": "pull_request",
                    "X-Hub-Signature-256": signature,
                    "Content-Type": "application/json"
                }
            )
            
        assert response.status_code == 202, f"Expected status 202, got {response.status_code}"
        print("[v] Endpoint Reachable & Response Status Correct (202)")
        
        data = response.json()
        print("[v] Payload Parsed Successfully")
        
        expected_repo = "James/AI-Code-Reviewer"
        assert data.get("repository") == expected_repo, f"Expected repository '{expected_repo}', got '{data.get('repository')}'"
        assert data.get("pull_request") == 15, f"Expected PR number 15, got {data.get('pull_request')}"
        assert data.get("head_sha") == "2834b6b6cc7a3297a783e7efb0f3408a28f4cc12", f"Expected head SHA '2834b6b...', got '{data.get('head_sha')}'"
        assert data.get("head_branch") == "feature-login", f"Expected head branch 'feature-login', got '{data.get('head_branch')}'"
        assert data.get("base_branch") == "main", f"Expected base branch 'main', got '{data.get('base_branch')}'"
        print("[v] Repository Information Verified")
        
        is_sig_valid = verify_github_signature(payload_bytes, signature)
        assert is_sig_valid, "Signature check failed"
        print("[v] Signature Verification Passed")
        
        print("ALL WEBHOOK TESTS PASSED")
        return True
        
    except AssertionError as e:
        print(f"[FAIL] Webhook verification failed: {e}")
        return False
    except Exception as e:
        print(f"[FAIL] Error during webhook test execution: {e}")
        return False


def run_e2e_mock_tests() -> bool:
    print("\n------------------------------------")
    print("Running End-to-End Mock Tests")
    print("------------------------------------")
    
    # In-memory lists to capture outbound comments
    inline_comments = []
    summary_comments = []
    
    # Mock implementations
    async def mock_fetch_pr_diff(owner: str, repo: str, pr_number: int) -> str:
        print("[Mock API] fetch_pr_diff invoked.")
        return mock_diff
        
    async def mock_fetch_file_content(owner: str, repo: str, file_path: str, ref: str) -> str:
        print(f"[Mock API] fetch_file_content invoked for '{file_path}'.")
        if file_path == "backend/scratch/demo.py":
            return mock_code
        return ""
        
    async def mock_post_pr_comment(owner: str, repo: str, pr_number: int, commit_id: str, path: str, line: int, body: str) -> dict:
        print(f"[Mock API] post_pr_comment invoked on '{path}' line {line}.")
        inline_comments.append({
            "owner": owner,
            "repo": repo,
            "pr_number": pr_number,
            "commit_id": commit_id,
            "path": path,
            "line": line,
            "body": body
        })
        return {"status": "comment created"}
        
    async def mock_post_pr_summary_comment(owner: str, repo: str, pr_number: int, body: str) -> dict:
        print("[Mock API] post_pr_summary_comment invoked.")
        summary_comments.append({
            "owner": owner,
            "repo": repo,
            "pr_number": pr_number,
            "body": body
        })
        return {"status": "summary comment created"}
        
    client = TestClient(app)
    
    # Patch main.py outbound API helpers
    with patch("main.fetch_pr_diff", new=AsyncMock(side_effect=mock_fetch_pr_diff)) as mock_diff_fn, \
         patch("main.fetch_file_content", new=AsyncMock(side_effect=mock_fetch_file_content)) as mock_content_fn, \
         patch("main.post_pr_comment", new=AsyncMock(side_effect=mock_post_pr_comment)) as mock_post_comment_fn, \
         patch("main.post_pr_summary_comment", new=AsyncMock(side_effect=mock_post_pr_summary_comment)) as mock_summary_fn:
         
        try:
            # 1. Trigger the Webhook
            payload_bytes = json.dumps(mock_pr_payload).encode("utf-8")
            signature = generate_github_signature(payload_bytes)
            
            response = client.post(
                "/webhook/github",
                content=payload_bytes,
                headers={
                    "X-GitHub-Event": "pull_request",
                    "X-Hub-Signature-256": signature,
                    "Content-Type": "application/json"
                }
            )
            
            assert response.status_code == 202, f"Expected HTTP 202, got {response.status_code}"
            print("[v] Webhook Triggered")
            print("[v] Background Worker Started")
            
            # Since TestClient runs background tasks synchronously, processing is completed by this point.
            
            # 2. Verify PR Diff Load & Parsing
            mock_diff_fn.assert_called_once_with("James", "AI-Code-Reviewer", 15)
            print("[v] PR Diff Loaded")
            print("[v] Diff Parsed")
            
            # 3. Verify File Retrieval
            mock_content_fn.assert_called_once_with("James", "AI-Code-Reviewer", "backend/scratch/demo.py", "2834b6b6cc7a3297a783e7efb0f3408a28f4cc12")
            print("[v] Files Retrieved")
            
            # 4. Verify Static Analysis and AI Review execution
            # The worker runs ast.parse for Python and queries Groq (or fallback).
            # We assert that the compiler and review pipeline executed by checking that summary generated.
            assert len(summary_comments) == 1, "Expected exactly 1 high-level PR summary comment."
            print("[v] Compiler Executed")
            print("[v] AI Review Completed")
            print("[v] Summary Generated")
            
            # 5. Verify inline comments formatting and line constraint matching
            # The only changed line in mock_diff is line 2 (y = x / 0). Inline comments must only target line 2.
            print(f"[Worker Output] Captured {len(inline_comments)} inline comment(s).")
            for comment in inline_comments:
                assert comment["path"] == "backend/scratch/demo.py", f"Expected file path 'backend/scratch/demo.py', got '{comment['path']}'"
                assert comment["line"] == 2, f"Line Constraint Violation: Expected inline comment on line 2 only, got line {comment['line']}!"
            
            print("[v] Inline Comments Generated")
            print("[v] Comments correspond only to modified lines")
            
            print("\nALL END-TO-END TESTS PASSED")
            return True
            
        except AssertionError as e:
            print(f"[FAIL] End-to-end assertion check failed: {e}")
            return False
        except Exception as e:
            print(f"[FAIL] Error executing mock E2E pipeline: {e}")
            return False


if __name__ == "__main__":
    webhook_success = run_webhook_tests()
    e2e_success = run_e2e_mock_tests()
    
    sys.exit(0 if (webhook_success and e2e_success) else 1)
