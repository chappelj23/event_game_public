import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

# -------------------------
# App Config
# -------------------------
st.set_page_config(page_title="Event Response Game", page_icon="🛡️", layout="centered")
TIME_BUDGET = 10
DB_PATH = Path("results.sqlite")  # persisted while the cloud app stays running

# -------------------------
# Scenarios (your 3 drafts)
# -------------------------
SCENARIOS = [
    {
        "id": "S1",
        "title": "Scenario 1 – Preparation",
        "text": (
            "It’s your first week on Platform Team Oh-No. Leadership has flagged that event response is inconsistent, "
            "and although outages aren’t frequent, the way they’ve been handled has caused frustration and confusion across "
            "the organization. Your team has agreed that something must change, but you’re still trying to figure out how to begin "
            "building a more reliable event response capability."
        ),
        "answers": [
            {
                "label": "You decide to start by reviewing organizational policies and requirements. (Time Cost: 1)",
                "response": (
                    "After spending time with the documents, your team now has a clearer understanding of what’s important to leadership, "
                    "as well as the compliance requirements expected after incidents. However, without input from stakeholders, you still "
                    "lack a sense of how these requirements play out in practice."
                ),
                "points": {"culture": 1, "preparation": 1, "det_resp": 0, "post_actions": 1, "time_cost": 1},
            },
            {
                "label": "You choose to meet directly with key personnel who participate in event response or are impacted by it. (Time Cost: 2)",
                "response": (
                    "The conversations go well, and stakeholders highlight valuable insights about what has gone wrong in past incidents. "
                    "Still, several people point out your lack of knowledge of organizational policies, and you miss opportunities to connect "
                    "their feedback back to documented requirements."
                ),
                "points": {"culture": 2, "preparation": 1, "det_resp": 0, "post_actions": 1, "time_cost": 2},
            },
            {
                "label": "You prepare by first reviewing organizational policies and then meeting with key personnel.  (Time Cost: 4)",
                "response": (
                    "Stakeholders are impressed that you came to the meeting already informed, and the discussion is more productive as a result. "
                    "Your team leaves with both a compliance-oriented understanding and practical, ground-level insights, creating a strong foundation to move forward."
                ),
                "points": {"culture": 3, "preparation": 2, "det_resp": 0, "post_actions": 2, "time_cost": 4},
            },
            {
                "label": "Your team already understands the basics, you start building an event response workflow. (Time Cost: 2)",
                "response": (
                    "The draft looks polished, but when you present it, stakeholders point out alignment issues and missing requirements. "
                    "The exercise gave you structure, but it will require significant rework to bring it in line with organizational needs."
                ),
                # You listed Time −3 in the points; we honor that for scoring.
                "points": {"culture": 0, "preparation": 2, "det_resp": 0, "post_actions": 1, "time_cost": 3},
            },
        ],
    },
    {
        "id": "S2",
        "title": "Scenario 2 – Messaging / Triage",
        "text": (
            "A message within platform-technical has come in reporting their application is unreachable. They’re asking if there is a platform issue "
            "or what would be the cause for the outage."
        ),
        "answers": [
            {
                "label": "Message that your team is looking into the issue and will provide an update shortly. (Time Cost: 1)",
                "response": (
                    "This goes well; your team is able to reach the site and report that back. But the application team’s new PM lets you know "
                    "that there is a problem with staging not on production and says sorry for the confusion. You work with them to fix the issue."
                ),
                "points": {"culture": 3, "preparation": 1, "det_resp": 1, "post_actions": 1, "time_cost": 1},
            },
            {
                "label": "Message in platform-technical that your team is looking into the possible outage. (Time Cost: 1)",
                "response": (
                    "Initially this goes well—you are able to tell it's a staging issue not any issue with production—but the message stating a possible outage "
                    "has stakeholders coming to you to confirm what happened, costing the team extra time."
                ),
                "points": {"culture": 2, "preparation": 1, "det_resp": 1, "post_actions": 1, "time_cost": 2},
            },
            {
                "label": "Verify the problem so you can give the correct status. Then message on your findings to platform-technical. (Time Cost: 2)",
                "response": (
                    "You are able to tell everything is up and report that to the application team, but it took some time to verify and the application team was "
                    "left in the dark. Next you find out it was a staging issue for the application. Sigh, application teams."
                ),
                "points": {"culture": 0, "preparation": 1, "det_resp": 1, "post_actions": 1, "time_cost": 2},
            },
        ],
    },
    {
        "id": "S3",
        "title": "Scenario 3 – Detection & Org-wide Messaging",
        "text": "An alert that was set up by your team has been fired. This alert reports that all commercial applications are currently down.",
        "answers": [
            {
                "label": (
                    "Your team is confident in the alert system that has reported the last five outages correctly. Message directly org-wide since applications "
                    "are unable to be reached and that must be reported in org-wide. (Time Cost: 1)"
                ),
                "response": (
                    "The alert system was correct and you get the message to org-wide quickly and the organization is impressed with your quick response. "
                    "But not verifying the outage before messaging could cause an issue in future responses."
                ),
                "points": {"culture": 1, "preparation": 1, "det_resp": 2, "post_actions": 0, "time_cost": 1},
            },
            {
                "label": "You see the alert but want to check before sending the message to platform-technical. (Time Cost: 2)",
                "response": (
                    "After checking the sites are down and you are able to report to platform-technical. But the organization lets you know next time information "
                    "like this needs to be reported in org-wide, since all applications were down."
                ),
                "points": {"culture": 0, "preparation": 1, "det_resp": 2, "post_actions": 0, "time_cost": 2},
            },
            {
                "label": "You see the alert but want to check before sending the message to org-wide. (Time Cost: 2)",
                "response": (
                    "After checking the sites are down and you are able to report to org-wide. The organization is impressed with your quick response and didn’t "
                    "notice the additional time to check the sites."
                ),
                "points": {"culture": 2, "preparation": 2, "det_resp": 2, "post_actions": 0, "time_cost": 2},
            },
        ],
    },
]
SCENARIOS_MAP = {s["id"]: s for s in SCENARIOS}

# -------------------------
# DB Helpers (SQLite)
# -------------------------
def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            team TEXT NOT NULL,
            culture INTEGER,
            preparation INTEGER,
            det_resp INTEGER,
            post_actions INTEGER,
            time_used INTEGER,
            penalty INTEGER,
            final_score INTEGER,
            selections_json TEXT
        )
        """
    )
    return conn

def save_submission(conn, team, totals, selections):
    culture, prep, det, post, time_used, penalty, final_score = totals
    conn.execute(
        """
        INSERT INTO submissions (ts, team, culture, preparation, det_resp, post_actions, time_used, penalty, final_score, selections_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.utcnow().isoformat(timespec="seconds") + "Z",
            team,
            culture,
            prep,
            det,
            post,
            time_used,
            penalty,
            final_score,
            json.dumps(selections),
        ),
    )
    conn.commit()

def load_submissions(conn):
    return pd.read_sql_query("SELECT * FROM submissions ORDER BY id DESC", conn)

# -------------------------
# Scoring
# -------------------------
def tally(selections):
    c = p = d = a = t = 0
    for sid, idx in selections.items():
        ans = SCENARIOS_MAP[sid]["answers"][idx]
        pts = ans["points"]
        c += pts["culture"]
        p += pts["preparation"]
        d += pts["det_resp"]
        a += pts["post_actions"]
        t += pts["time_cost"]
    penalty = max(0, t - TIME_BUDGET)
    final_score = c + p + d + a - penalty
    return c, p, d, a, t, penalty, final_score

# -------------------------
# Session State
# -------------------------
if "phase" not in st.session_state:
    st.session_state.phase = "intro"      # intro -> game -> summary
if "team" not in st.session_state:
    st.session_state.team = ""
if "q_index" not in st.session_state:
    st.session_state.q_index = 0
if "selections" not in st.session_state:
    st.session_state.selections = {}      # sid -> answer_idx
if "answered" not in st.session_state:
    st.session_state.answered = False

# -------------------------
# UI
# -------------------------
st.title("Event Response Game (Preview)")
st.caption("Dimensions: Culture, Preparation, Detection & Response, Post-Actions — with Time budget = 10 (overage becomes penalty)")

# Intro / Team
if st.session_state.phase == "intro":
    st.subheader("Enter Team Name")
    st.session_state.team = st.text_input("Team name (required)", value=st.session_state.team)
    if st.button("Begin Game", type="primary", use_container_width=True):
        if not st.session_state.team.strip():
            st.error("Please enter a team name.")
        else:
            st.session_state.phase = "game"
            st.session_state.q_index = 0
            st.session_state.selections = {}
            st.session_state.answered = False
            st.rerun()
    st.stop()

# Game (one scenario at a time)
if st.session_state.phase == "game":
    sid = SCENARIOS[st.session_state.q_index]["id"]
    scenario = SCENARIOS_MAP[sid]

    st.progress((st.session_state.q_index) / len(SCENARIOS))
    st.subheader(scenario["title"])
    st.write(scenario["text"])

    options = [a["label"] for a in scenario["answers"]]
    current_selection = st.session_state.selections.get(sid, None)
    disabled = st.session_state.answered

    selected_idx = st.radio(
        "Choose one answer:",
        options=list(range(len(options))),
        format_func=lambda i: options[i],
        index=current_selection if current_selection is not None else None,
        key=f"radio_{sid}",
        disabled=disabled,
    )

    if not st.session_state.answered:
        if st.button("Submit Answer", type="primary", use_container_width=True):
            if selected_idx is None:
                st.error("Please select an answer before submitting.")
            else:
                st.session_state.selections[sid] = selected_idx
                st.session_state.answered = True
                st.rerun()

    if st.session_state.answered:
        ans = scenario["answers"][st.session_state.selections[sid]]
        st.markdown("**Response**")
        st.write(ans["response"])
        with st.expander("Points for this choice", expanded=False):
            pts = ans["points"]
            st.write(
                f"- Culture: **+{pts['culture']}**  \n"
                f"- Preparation: **+{pts['preparation']}**  \n"
                f"- Detection & Response: **+{pts['det_resp']}**  \n"
                f"- Post-Actions: **+{pts['post_actions']}**  \n"
                f"- Time: **-{pts['time_cost']}**"
            )

        if st.button("Next", use_container_width=True):
            if st.session_state.q_index < len(SCENARIOS) - 1:
                st.session_state.q_index += 1
                st.session_state.answered = False
                st.rerun()
            else:
                st.session_state.phase = "summary"
                st.rerun()

    st.stop()

# Summary + Leaderboard
if st.session_state.phase == "summary":
    st.progress(1.0)
    st.subheader("Results Summary")

    totals = tally(st.session_state.selections)
    culture, prep, det, post, time_used, penalty, final_score = totals

    df = pd.DataFrame(
        {
            "Dimension": ["Culture", "Preparation", "Detection & Response", "Post-Actions", "Time Used", "Penalty", "Final Score"],
            "Score": [culture, prep, det, post, time_used, penalty, final_score],
        }
    )
    st.dataframe(df, hide_index=True, use_container_width=True)

    st.bar_chart(
        pd.DataFrame(
            {"Dimension": ["Culture", "Preparation", "Detection & Response", "Post-Actions"],
             "Score": [culture, prep, det, post]}
        ).set_index("Dimension")
    )

    if st.button("Submit Team Results to Leaderboard", type="primary", use_container_width=True):
        conn = get_conn()
        save_submission(conn, st.session_state.team.strip(), totals, st.session_state.selections)
        st.success("Submitted! Scroll down for the live leaderboard and aggregates.")

    st.divider()
    st.header("Live Results (All Teams)")

    conn = get_conn()
    submissions = load_submissions(conn)

    if submissions.empty:
        st.info("No submissions yet.")
    else:
        st.subheader("Leaderboard (All Submissions)")
        st.dataframe(
            submissions[
                ["ts","team","culture","preparation","det_resp","post_actions","time_used","penalty","final_score"]
            ],
            use_container_width=True
        )

        st.subheader("Aggregates")
        agg = submissions[["culture","preparation","det_resp","post_actions","time_used","penalty","final_score"]].agg(["mean","max","min"]).round(2)
        st.dataframe(agg, use_container_width=True)

        st.subheader("Per-Team Best Scores")
        best = submissions.sort_values("final_score", ascending=False).drop_duplicates(subset=["team"])
        st.dataframe(
            best[["team","final_score","culture","preparation","det_resp","post_actions","time_used","penalty","ts"]],
            use_container_width=True
        )

    if st.button("Play Again (New Run)"):
        st.session_state.phase = "intro"
        st.session_state.q_index = 0
        st.session_state.selections = {}
        st.session_state.answered = False
        st.rerun()
