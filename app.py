from collections import Counter
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from database import init_db, load_history, save_results

try:
    import importlib

    st = importlib.import_module("streamlit")
except ModuleNotFoundError as error:
    if error.name != "streamlit":
        raise
    raise SystemExit(
        "Streamlit is required to run this app. Install it with "
        "'python -m pip install streamlit'."
    ) from error


API_URL = "http://127.0.0.1:8000/analyze"

init_db()

st.set_page_config(page_title="Customer Feedback Analyzer", page_icon="📊")
st.title("Customer Feedback Analyzer")
st.subheader("Abhiram Restaurant")
st.write("Paste customer reviews below, one review per line.")

service_type = st.radio(
    "Feedback type",
    options=["Dining", "Delivery"],
    horizontal=True,
)
st.write(f"Selected: **{service_type}**")

reviews_text = st.text_area("Reviews", height=200)

if st.button("Analyze", type="primary"):
    reviews = [line.strip() for line in reviews_text.splitlines() if line.strip()]

    if not reviews:
        st.warning("Please paste at least one review.")
    else:
        results = []
        progress = st.progress(0, text="Analyzing reviews...")

        for index, review in enumerate(reviews, start=1):
            try:
                request = Request(
                    API_URL,
                    data=json.dumps(
                        {"text": review, "service": service_type.lower()}
                    ).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(request, timeout=60) as response:
                    analysis = json.loads(response.read().decode("utf-8"))

                if not isinstance(analysis, dict) or not {
                    "label",
                    "score",
                    "themes",
                }.issubset(analysis):
                    raise ValueError("The API response is missing analysis fields.")
                if (
                    not isinstance(analysis["themes"], list)
                    or not analysis["themes"]
                    or not all(
                        isinstance(theme, str) and theme.strip()
                        for theme in analysis["themes"]
                    )
                ):
                    raise ValueError("The API response contains invalid themes.")

                results.append(
                    {
                        "review": review,
                        "service": service_type,
                        "label": analysis["label"],
                        "score": analysis["score"],
                        "themes": analysis["themes"],
                        "error": "",
                    }
                )
            except HTTPError as error:
                body = error.read().decode("utf-8", errors="replace")
                try:
                    error_payload = json.loads(body)
                except json.JSONDecodeError:
                    error_payload = {}
                detail = (
                    error_payload.get("detail")
                    if isinstance(error_payload, dict)
                    else None
                )
                error_message = str(detail or body or f"HTTP {error.code}")
                st.error(f"Review {index}: {error_message}")
                results.append(
                    {
                        "review": review,
                        "service": service_type,
                        "label": "error",
                        "score": 0,
                        "themes": [],
                        "error": f"HTTP {error.code}: {error_message}",
                    }
                )
            except TimeoutError as error:
                error_message = "Analysis request timed out. Please try again."
                st.error(f"Review {index}: {error_message}")
                results.append(
                    {
                        "review": review,
                        "service": service_type,
                        "label": "error",
                        "score": 0,
                        "themes": [],
                        "error": f"{error_message} {error}",
                    }
                )
            except URLError as error:
                if isinstance(error.reason, TimeoutError):
                    error_message = (
                        "The analysis API request timed out. Please try again."
                    )
                else:
                    error_message = (
                        "The analysis API is not running at 127.0.0.1:8000. "
                        "Start it in a second terminal with: "
                        ".venv\\Scripts\\python.exe -m uvicorn api:app --reload"
                    )
                st.error(
                    f"Review {index}: {error_message}"
                )
                results.append(
                    {
                        "review": review,
                        "service": service_type,
                        "label": "error",
                        "score": 0,
                        "themes": [],
                        "error": f"{error_message} ({error})",
                    }
                )
            except ValueError as error:
                st.error(f"Review {index}: Invalid analysis response: {error}")
                results.append(
                    {
                        "review": review,
                        "service": service_type,
                        "label": "error",
                        "score": 0,
                        "themes": [],
                        "error": str(error),
                    }
                )

            progress.progress(index / len(reviews), text=f"Analyzed {index} of {len(reviews)}")

        st.session_state.results = results

if "results" in st.session_state:
    results = st.session_state.results
    st.subheader("Results")
    st.dataframe(
        [
            {**result, "themes": ", ".join(result["themes"])}
            for result in results
        ],
        width="stretch",
        hide_index=True,
    )

    successful_results = [result for result in results if result["label"] != "error"]
    failed_count = len(results) - len(successful_results)

    st.subheader("Summary")
    (
        review_column,
        average_column,
        positive_column,
        errors_column,
        theme_column,
    ) = st.columns(5)
    review_column.metric("Reviews", len(results))
    errors_column.metric("Errors", failed_count)

    if successful_results:
        scores = [result["score"] for result in successful_results]
        positive_reviews = [
            result for result in successful_results if result["label"] == "positive"
        ]
        themes = [
            theme
            for result in successful_results
            for theme in result["themes"]
        ]

        average_column.metric("Average score", round(sum(scores) / len(scores), 1))
        positive_column.metric(
            "% Positive",
            f"{round(len(positive_reviews) / len(successful_results) * 100)}%",
        )
        theme_counts = Counter(themes)
        theme_column.metric("Most common theme", theme_counts.most_common(1)[0][0])
        st.caption(
            "Theme counts: "
            + " · ".join(
                f"{theme}: {count}"
                for theme, count in theme_counts.most_common()
            )
        )
    else:
        average_column.metric("Average score", "N/A")
        positive_column.metric("% Positive", "N/A")
        theme_column.metric("Most common theme", "N/A")

    if st.button("💾 Save to database"):
        if successful_results:
            save_results(successful_results)
            st.success(f"Saved {len(successful_results)} reviews to the database.")
        else:
            st.info("There are no successful reviews to save.")

with st.expander("📊 Saved history (all reviews in the database)", expanded=True):
    history = load_history()
    if history:
        st.dataframe(
            [
                {
                    "Review": row[0],
                    "Label": row[1],
                    "Score": row[2],
                    "Themes": ", ".join(json.loads(row[3])),
                    "Service": row[4],
                }
                for row in history
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.write("Nothing saved yet. Analyze some reviews and click Save.")
 