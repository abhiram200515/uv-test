# Customer Feedback Analyzer

Run the API and Streamlit interface in separate terminals from this folder.

Terminal 1 (analysis API):

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --reload
```

Terminal 2 (front end):

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

The API uses the Gemini credentials configured for this project. The app creates
`feedback.db` if it does not exist and migrates older databases to include the
Dining/Delivery service for saved reviews.