import { useState } from "react"

function App() {

  // Store code input
  const [code, setCode] = useState("")

  // Store AI review result
  const [review, setReview] = useState("")

  // API call function
  const reviewCode = async () => {

    try {

      const response = await fetch(
        "http://127.0.0.1:8000/review",
        {
          method: "POST",

          headers: {
            "Content-Type": "application/json"
          },

          body: JSON.stringify({
            code: code
          })
        }
      )

      const data = await response.json()

      setReview(data.review)

    } catch (error) {

      console.log(error)

      setReview(error.message)

   }
  }

  return (

    <div style={{ padding: "30px" }}>

      <h1>AI Code Reviewer</h1>

      <textarea
        rows="15"
        cols="80"
        placeholder="Paste your code here..."
        value={code}
        onChange={(e) => setCode(e.target.value)}
      />

      <br /><br />

      <button onClick={reviewCode}>
        Review Code
      </button>

      <br /><br />

      <h2>AI Review Result</h2>

      <pre>{review}</pre>

    </div>
  )
}

export default App