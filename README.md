# 🔎 CodeQuery

### Ask questions about any public GitHub repository — and get answers grounded in the actual code.

**CodeQuery** is a Retrieval-Augmented Generation (RAG) system that allows you to ask natural-language questions about a public GitHub repository and receive answers backed by the repository's actual source code.

Instead of relying on an LLM's memory, CodeQuery **clones, parses, and indexes the code**, retrieves the most relevant sections, and generates answers with **file and line-level citations**.

---

## ✨ Features

| Feature                          | Description                                                                |
| -------------------------------- | -------------------------------------------------------------------------- |
| 📦 **Repository Cloning**        | Clone and index any public GitHub repository using its URL                 |
| 🌳 **AST-Based Chunking**        | Precise AST-based chunking for Python source code                          |
| 🧠 **Semantic Search**           | Find relevant code based on meaning, not just keywords                     |
| 📍 **Source Citations**          | Every answer points to the relevant file and line range                    |
| 🛡️ **Hallucination Guardrails** | Refuses to answer when retrieval confidence is too low                     |
| 🏗️ **Broad-Question Routing**   | Uses a dedicated repository-level summary for architecture-level questions |
| 💬 **Chat Interface**            | Conversation history, source citations, and copyable code snippets         |

---

## 🧠 How It Works

```text
        ┌─────────────────────┐
        │   GitHub Repository │
        └──────────┬──────────┘
                   │
                   ▼
        ┌─────────────────────┐
        │  Clone & Parse Code │
        └──────────┬──────────┘
                   │
                   ▼
        ┌─────────────────────┐
        │ AST-Based Chunking  │
        └──────────┬──────────┘
                   │
                   ▼
        ┌─────────────────────┐
        │   Index the Code    │
        └──────────┬──────────┘
                   │
                   ▼
        ┌─────────────────────┐
        │    User Question    │
        └──────────┬──────────┘
                   │
                   ▼
        ┌─────────────────────┐
        │  Semantic Retrieval │
        └──────────┬──────────┘
                   │
                   ▼
        ┌─────────────────────┐
        │  Confidence Check   │
        └──────────┬──────────┘
                   │
                   ▼
        ┌─────────────────────┐
        │  Grounded Answer    │
        └──────────┬──────────┘
                   │
                   ▼
        ┌─────────────────────┐
        │ File + Line Citation│
        └─────────────────────┘
```

---

## 💬 Example Questions

Once a repository is indexed, you can ask:

> **Where is authentication handled?**

> **Give me an overview of this project.**

> **How does this repository process user requests?**

> **Which file contains the relevant implementation?**

The generated response is grounded in the repository and includes the relevant **file and line citations**.

---

## 🛡️ Grounded Answers

CodeQuery is designed to avoid unsupported answers.

When retrieval confidence is below the defined threshold, the system **refuses to answer rather than guessing**.

```text
                 User Question
                       │
                       ▼
              Semantic Retrieval
                       │
                 ┌─────┴─────┐
                 │           │
              Weak        Strong
             Match         Match
                 │           │
                 ▼           ▼
              Refuse      Generate
              Answer       Answer
                              │
                              ▼
                         Add Citations
```

---

## 🛠️ Tech Stack

**Backend**

* Python 3.10+
* FastAPI
* Gemini API

**Frontend**

* Node.js 18+
* Vite

**Other**

* Git
* AST-based Python code parsing
* Semantic search
* RAG

---

## 🚀 Getting Started

### Prerequisites

* Python 3.10+
* Node.js 18+
* Git
* A free Gemini API key

### Backend

```bash
cd backend
python -m venv venv
```

**Windows:**

```bash
venv\Scripts\activate
```

**macOS/Linux:**

```bash
source venv/bin/activate
```

Start the backend:

```bash
uvicorn main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

### Frontend

```bash
cd frontend
npm install
```

Create `.env` inside `frontend/`:

```env
VITE_API_URL=http://127.0.0.1:8000
```

Run the development server:

```bash
npm run dev
```

The frontend will be available at:

```text
http://localhost:5173
```

---

## 🧪 Evaluation

Run the evaluation script with:

```bash
cd backend/eval
python run_eval.py
```

---

<div align="center">

### 🔎 Understand Code. Ask Questions. Get Grounded Answers.

</div>



<img width="1640" height="860" alt="image" src="https://github.com/user-attachments/assets/9a3abe8d-7a24-4b58-8d8a-7de81970e60c" />
<img width="1647" height="856" alt="image" src="https://github.com/user-attachments/assets/ca0587ab-ee26-4d33-8935-d9c1abdfe10c" />
<img width="1638" height="863" alt="image" src="https://github.com/user-attachments/assets/e5b20a88-bb05-4c1f-87b8-d805c9e48a81" />
<img width="1647" height="841" alt="image" src="https://github.com/user-attachments/assets/7cc78bce-e31c-4aab-adde-97d7b114c6b2" />
<img width="1647" height="852" alt="image" src="https://github.com/user-attachments/assets/d8081422-5efd-4777-9758-acaeaeb4ae8f" />
<img width="1645" height="840" alt="image" src="https://github.com/user-attachments/assets/247e7e5a-1a83-4e69-a370-b1bf701ff538" />
<img width="1641" height="847" alt="image" src="https://github.com/user-attachments/assets/9e8606ea-f9b9-4726-957d-51d8e3cbefd4" />
<img width="1502" height="395" alt="image" src="https://github.com/user-attachments/assets/2b89c809-4f74-458b-9c21-ccba3a2e0fd0" />
