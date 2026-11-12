"""
Streamlit UI Reference for MoodTune.
Your frontend partner can run this directly with:
    streamlit run streamlit_app_example.py
"""

import streamlit as st
from utils.moodtune_client import MoodTuneClient

# Page configuration
st.set_page_config(
    page_title="MoodTune — Music for Your Soul",
    page_icon="🎵",
    layout="centered",
)

# Initialize client (uses Direct Mode by default, or set direct_mode=False for API mode)
@st.cache_resource
def get_client():
    return MoodTuneClient(direct_mode=True)

client = get_client()

# App Header
st.title("🎵 MoodTune")
st.caption("Tell us how you're feeling. We'll find a lesser-known song that truly matches your mood.")

# Initialize session state variables
if "session_id" not in st.session_state:
    st.session_state.session_id = None
if "song" not in st.session_state:
    st.session_state.song = None
if "playback" not in st.session_state:
    st.session_state.playback = None
if "emotion" not in st.session_state:
    st.session_state.emotion = None
if "themes" not in st.session_state:
    st.session_state.themes = []
if "feedback_submitted" not in st.session_state:
    st.session_state.feedback_submitted = False
if "feedback_result" not in st.session_state:
    st.session_state.feedback_result = None

# Step 1: User Mood Input
user_mood = st.text_area(
    "How are you feeling right now?",
    placeholder="e.g., I've been feeling overwhelmed and a bit lonely lately, like nothing is clicking...",
    height=100,
)

if st.button("Find My Match 🎧", type="primary", use_container_width=True):
    if not user_mood.strip():
        st.warning("Please type a few words about how you're feeling first!")
    else:
        with st.spinner("Analyzing your mood and discovering uncommon songs..."):
            try:
                res = client.recommend(user_mood)
                st.session_state.session_id = res["session_id"]
                st.session_state.song = res["song"]
                st.session_state.playback = res["playback"]
                st.session_state.emotion = res["detected_emotion"]
                st.session_state.themes = res.get("themes", [])
                st.session_state.feedback_submitted = False
                st.session_state.feedback_result = None
            except Exception as e:
                st.error(f"Error fetching recommendation: {e}")

# Step 2: Song Playback & Details
if st.session_state.song and st.session_state.playback:
    st.divider()

    col1, col2 = st.columns([2, 1])
    with col1:
        st.subheader(f"🎶 {st.session_state.song['title']}")
        st.write(f"**Artist:** {st.session_state.song['artist']}")
    with col2:
        st.metric("Detected Mood", st.session_state.emotion.capitalize())

    if st.session_state.themes:
        st.write("**Themes:** " + ", ".join(f"`{t}`" for t in st.session_state.themes))

    playback = st.session_state.playback
    source = playback.get("source")

    # In-App Music Playback
    st.markdown("### 🔊 Listen Now")
    if source == "audius":
        st.audio(playback["url"])
        if playback.get("credit"):
            st.caption(f"Audio streamed via Audius • Artist credit: {playback['credit']}")
    elif source == "youtube":
        st.video(playback["url"])
        if playback.get("credit"):
            st.caption(f"Video via YouTube • Channel: {playback['credit']}")
    elif source == "link":
        st.info("Direct audio stream not available for this obscure track.")
        st.link_button("Open Song Page ↗", playback["url"])
    else:
        st.info("No playable stream found for this candidate.")

    # Skip to next song button
    col_skip, _ = st.columns([1, 1])
    with col_skip:
        if st.button("Try Another Song ⏭️"):
            with st.spinner("Finding next alternative..."):
                try:
                    next_res = client.next_song(st.session_state.session_id)
                    st.session_state.song = next_res["song"]
                    st.session_state.playback = next_res["playback"]
                    st.rerun()
                except Exception as e:
                    st.warning(f"Could not load next song: {e}")

    # Step 3: "Feeling Better?" Follow-Up Check-in
    st.divider()
    st.subheader("💬 Checking In: Did this help?")
    st.write("Take a moment to listen. How are you feeling now?")

    better_choice = st.radio(
        "Are you feeling any better?",
        ["Yes, I feel lighter / calmer 🙂", "About the same 😐", "No, still feeling heavy 😔"],
        index=0,
    )
    feeling_better_bool = "Yes" in better_choice

    fit_rating = st.slider("How well did this song match your vibe? (1 = Poor, 5 = Perfect)", 1, 5, 4)

    post_reflection = st.text_input(
        "Optional: Describe your mood now in a few words",
        placeholder="e.g., A bit more relaxed and understood",
    )

    if st.button("Submit Feedback & Check My Shift", type="secondary"):
        with st.spinner("Evaluating your emotional shift..."):
            try:
                feedback_res = client.send_feedback(
                    session_id=st.session_state.session_id,
                    feeling_better=feeling_better_bool,
                    rating=fit_rating,
                    post_reflection=post_reflection,
                )
                st.session_state.feedback_submitted = True
                st.session_state.feedback_result = feedback_res
            except Exception as e:
                st.error(f"Error submitting feedback: {e}")

    # Display Feedback Outcome
    if st.session_state.feedback_submitted and st.session_state.feedback_result:
        res = st.session_state.feedback_result
        st.success(res["summary_message"])
        st.info(f"**Next Step:** {res['suggested_action']}")
        if res.get("post_emotion"):
            st.write(
                f"**Emotional Transition:** `{res['initial_emotion']}` ➔ `{res['post_emotion']}` "
                f"(Valence Shift: {'+' if res['valence_delta'] > 0 else ''}{res['valence_delta']})"
            )

