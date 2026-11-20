import { useState, useEffect } from "react"

function App() {
  const [code, setCode] = useState("")
  const [review, setReview] = useState("")
  const [language, setLanguage] = useState("auto")
  const [staticAnalysis, setStaticAnalysis] = useState(null)
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(false)
  const [activeReviewId, setActiveReviewId] = useState(null)

  // Fetch review history on load
  useEffect(() => {
    fetchHistory()
  }, [])

  const fetchHistory = async () => {
    try {
      const response = await fetch("http://127.0.0.1:8000/history")
      if (response.ok) {
        const data = await response.json()
        setHistory(data)
      }
    } catch (error) {
      console.error("Error fetching history:", error)
    }
  }

  const reviewCode = async () => {
    if (!code.strip && !code.trim()) {
      alert("Please enter or upload some code first!")
      return
    }

    setLoading(true)
    setReview("")
    setStaticAnalysis(null)

    try {
      const response = await fetch(
        "http://127.0.0.1:8000/review",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            code: code,
            language: language
          })
        }
      )

      if (response.ok) {
        const data = await response.json()
        setReview(data.review)
        setStaticAnalysis(data.static_analysis)
        if (data.id) {
          setActiveReviewId(data.id)
        }
        // Refresh history sidebar
        fetchHistory()
      } else {
        const errData = await response.json()
        setReview(`Error: ${errData.detail || "Something went wrong"}`)
      }
    } catch (error) {
      console.error("Error reviewing code:", error)
      setReview(`Connection Error: ${error.message}`)
    } finally {
      setLoading(false)
    }
  }

  const loadReviewFromHistory = async (id) => {
    try {
      const response = await fetch(`http://127.0.0.1:8000/review/${id}`)
      if (response.ok) {
        const data = await response.json()
        setCode(data.code)
        setReview(data.review)
        setStaticAnalysis(data.static_analysis)
        setLanguage(data.language || "auto")
        setActiveReviewId(data.id)
      }
    } catch (error) {
      console.error("Error loading review:", error)
      alert("Failed to load review details.")
    }
  }

  const deleteReviewFromHistory = async (e, id) => {
    e.stopPropagation() // Prevent loading the review
    if (!confirm("Are you sure you want to delete this review from history?")) {
      return
    }

    try {
      const response = await fetch(`http://127.0.0.1:8000/review/${id}`, {
        method: "DELETE"
      })
      if (response.ok) {
        // Clear active review if it was deleted
        if (activeReviewId === id) {
          setCode("")
          setReview("")
          setStaticAnalysis(null)
          setLanguage("auto")
          setActiveReviewId(null)
        }
        fetchHistory()
      }
    } catch (error) {
      console.error("Error deleting review:", error)
      alert("Failed to delete review.")
    }
  }

  const handleFileUpload = (e) => {
    const file = e.target.files[0]
    if (!file) return

    const reader = new FileReader()
    reader.onload = (event) => {
      const text = event.target.result
      setCode(text)

      // Auto-detect language by file extension
      const ext = file.name.split(".").pop().toLowerCase()
      if (ext === "py") {
        setLanguage("python")
      } else if (ext === "js" || ext === "jsx") {
        setLanguage("javascript")
      } else if (ext === "java") {
        setLanguage("java")
      } else {
        setLanguage("auto")
      }
    }
    reader.readAsText(file)
  }

  const formatTimestamp = (isoString) => {
    try {
      const date = new Date(isoString)
      return date.toLocaleString()
    } catch (e) {
      return isoString
    }
  }

  return (
    <div style={{ display: "flex", minHeight: "100vh" }}>
      {/* Sidebar History */}
      <div style={{
        width: "280px",
        borderRight: "1px solid #ccc",
        padding: "20px",
        textAlign: "left",
        backgroundColor: "#f9f9f9",
        boxSizing: "border-box",
        overflowY: "auto"
      }}>
        <h3 style={{ marginTop: 0 }}>Review History</h3>
        {history.length === 0 ? (
          <p style={{ color: "#777", fontSize: "14px" }}>No history found. Try reviewing some code!</p>
        ) : (
          <ul style={{ listStyleType: "none", padding: 0, margin: 0 }}>
            {history.map((item) => (
              <li
                key={item.id}
                onClick={() => loadReviewFromHistory(item.id)}
                style={{
                  padding: "10px",
                  marginBottom: "8px",
                  border: "1px solid #ddd",
                  borderRadius: "4px",
                  cursor: "pointer",
                  backgroundColor: activeReviewId === item.id ? "#e0f7fa" : "#fff",
                  display: "flex",
                  justifyContent: "between",
                  flexDirection: "column",
                  fontSize: "13px"
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <strong>Review #{item.id}</strong>
                  <button
                    onClick={(e) => deleteReviewFromHistory(e, item.id)}
                    style={{
                      border: "none",
                      background: "transparent",
                      color: "red",
                      cursor: "pointer",
                      fontSize: "16px",
                      fontWeight: "bold",
                      padding: "0 5px"
                    }}
                    title="Delete review"
                  >
                    ×
                  </button>
                </div>
                <div style={{ color: "#555", marginTop: "3px" }}>
                  Lang: {item.language}
                </div>
                <div style={{ color: "#777", fontSize: "11px", marginTop: "3px" }}>
                  {formatTimestamp(item.timestamp)}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* Main Panel */}
      <div style={{ flex: 1, padding: "30px", textAlign: "left", boxSizing: "border-box" }}>
        <h1 style={{ marginTop: 0 }}>AI Code Reviewer</h1>

        {/* Toolbar */}
        <div style={{ marginBottom: "20px", display: "flex", gap: "15px", alignItems: "center" }}>
          <div>
            <label style={{ marginRight: "8px", fontWeight: "bold" }}>Language:</label>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              style={{ padding: "5px 10px", borderRadius: "4px", border: "1px solid #ccc" }}
            >
              <option value="auto">Auto-detect</option>
              <option value="python">Python</option>
              <option value="javascript">JavaScript</option>
              <option value="java">Java</option>
            </select>
          </div>

          <div>
            <label style={{ marginRight: "8px", fontWeight: "bold" }}>Upload File:</label>
            <input
              type="file"
              accept=".py,.js,.jsx,.java"
              onChange={handleFileUpload}
              style={{ fontSize: "14px" }}
            />
          </div>

          {activeReviewId && (
            <button
              onClick={() => {
                setCode("")
                setReview("")
                setStaticAnalysis(null)
                setLanguage("auto")
                setActiveReviewId(null)
              }}
              style={{
                marginLeft: "auto",
                padding: "5px 10px",
                backgroundColor: "#f0f0f0",
                border: "1px solid #ccc",
                borderRadius: "4px",
                cursor: "pointer"
              }}
            >
              Reset / New Review
            </button>
          )}
        </div>

        {/* Code Input */}
        <div>
          <textarea
            rows="15"
            style={{
              width: "100%",
              fontFamily: "monospace",
              fontSize: "14px",
              padding: "10px",
              borderRadius: "4px",
              border: "1px solid #ccc",
              boxSizing: "border-box"
            }}
            placeholder="Paste your source code here or upload a file..."
            value={code}
            onChange={(e) => setCode(e.target.value)}
          />
        </div>

        <div style={{ marginTop: "15px" }}>
          <button
            onClick={reviewCode}
            disabled={loading}
            style={{
              padding: "10px 20px",
              fontSize: "16px",
              backgroundColor: loading ? "#ccc" : "#007bff",
              color: "#fff",
              border: "none",
              borderRadius: "4px",
              cursor: loading ? "default" : "pointer"
            }}
          >
            {loading ? "Analyzing Code..." : "Review Code"}
          </button>
        </div>

        {/* Local Compiler/Linter Output */}
        {staticAnalysis && (
          <div style={{ marginTop: "20px" }}>
            <h3>Local Compiler/Linter Status</h3>
            {staticAnalysis.success ? (
              <div style={{
                padding: "10px 15px",
                backgroundColor: "#d4edda",
                color: "#155724",
                border: "1px solid #c3e6cb",
                borderRadius: "4px"
              }}>
                ✓ Local syntax check passed! (Language: {staticAnalysis.language})
              </div>
            ) : (
              <div style={{
                padding: "10px 15px",
                backgroundColor: "#f8d7da",
                color: "#721c24",
                border: "1px solid #f5c6cb",
                borderRadius: "4px"
              }}>
                <strong style={{ display: "block", marginBottom: "5px" }}>
                  ✗ Local syntax / compilation errors found: (Language: {staticAnalysis.language})
                </strong>
                <pre style={{ margin: 0, fontFamily: "monospace", fontSize: "13px", whiteSpace: "pre-wrap" }}>
                  {staticAnalysis.errors_text}
                </pre>
              </div>
            )}
          </div>
        )}

        {/* AI Review Output */}
        {review && (
          <div style={{ marginTop: "25px" }}>
            <h2>AI Review Result</h2>
            <div style={{
              backgroundColor: "#f8f9fa",
              border: "1px solid #e9ecef",
              borderRadius: "4px",
              padding: "15px 20px",
              overflowX: "auto"
            }}>
              <pre style={{
                margin: 0,
                fontFamily: "monospace",
                fontSize: "14px",
                whiteSpace: "pre-wrap"
              }}>{review}</pre>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export default App