import { useState } from "react";
import "./App.css";

function App() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [fileName, setFileName] = useState("");

  const handleFileChange = (event) => {
    const file = event.target.files[0];

    if (!file) {
      setFileName("");
      return;
    }

    if (file.type !== "application/pdf") {
      setError("Please select a PDF file.");
      setFileName("");
      return;
    }

    setError("");
    setFileName(file.name);
  };

  const askQuestion = async () => {
    const cleanedQuestion = question.trim();

    if (!cleanedQuestion) {
      setError("Please enter a question.");
      setAnswer("");
      return;
    }

    setLoading(true);
    setError("");
    setAnswer("");

    try {
      const response = await fetch("http://localhost:8000/ask", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          question: cleanedQuestion,
        }),
      });

      if (!response.ok) {
        throw new Error(`Backend returned status ${response.status}`);
      }

      const data = await response.json();

      setAnswer(data.answer);
    } catch (err) {
      console.error(err);

      setError(
        "Unable to connect to the backend. Make sure FastAPI is running on port 8000."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="page">

      <div className="glass-card">

        {/* Header */}
        <div className="header">
          <h1>AskMyNotes</h1>

          <p>
            Upload your PDF notes and ask questions using AI ✨
          </p>
        </div>

        <div className="sections">

          {/* PDF Upload */}
          <section className="section-card">

            <label htmlFor="pdf-input">
              Upload PDF Notes
            </label>

            <input
              type="file"
              id="pdf-input"
              accept=".pdf,application/pdf"
              onChange={handleFileChange}
            />

            <div className="upload-status">
              {fileName
                ? `Selected: ${fileName}`
                : "No file uploaded yet."}
            </div>

          </section>

          {/* Question */}
          <section className="section-card">

            <label htmlFor="question">
              Ask Your Question
            </label>

            <textarea
              id="question"
              rows="4"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="What do my notes say about AI?"
            />

            <div className="question-footer">

              <div className="status">
                {loading && "Thinking..."}
              </div>

              <button
                onClick={askQuestion}
                disabled={loading}
              >
                {loading ? "Thinking..." : "Ask AI"}
              </button>

            </div>

          </section>

          {/* Answer */}
          <section className="section-card">

            <div className="answer-header">

              <label>AI Answer</label>

              <div className="pills">
                {answer && (
                  <span className="type-pill">
                    AI Response
                  </span>
                )}
              </div>

            </div>

            <div className="answer-box">

              {answer ? (
                <div className="answer-text">
                  {answer}
                </div>
              ) : (
                <div className="answer-placeholder">
                  Your answer will appear here...
                </div>
              )}

            </div>

            {error && (
              <div className="error">
                {error}
              </div>
            )}

          </section>

        </div>

      </div>

      <footer>
        AskMyNotes
      </footer>

    </main>
  );
}

export default App;