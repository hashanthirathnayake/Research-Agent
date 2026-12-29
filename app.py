import time

import streamlit as st

from research import DEPTHS, ResearchError, search_web, write_report

st.set_page_config(page_title="Inkwell Research", page_icon="🔎", layout="centered")

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600&family=Figtree:wght@400;600&display=swap');
.stApp, .stApp p, .stApp li, .stApp input, .stApp button p {font-family:'Figtree',sans-serif;}
.stApp h1, .stApp h2, .stApp h3 {font-family:'Fraunces',serif; letter-spacing:-.01em;}
.hero {background:#17203A; border-radius:20px; padding:2.4rem 2rem; margin-bottom:1.5rem;}
.hero h1 {color:#fff; font-size:clamp(2rem,6vw,3.1rem); line-height:1.1; padding:0 0 .8rem;}
.hero p {color:#C9D3F0; margin:0; max-width:34rem;}
.hero span {display:block; width:5rem; height:.45rem; background:#FFD84D; margin-bottom:1.2rem;}
[data-testid="stForm"] {background:#fff; border:1px solid #D5DDF0; border-radius:16px;}
</style>
<div class="hero"><span></span><h1>Ask a question worth researching</h1>
<p>Get a clear report with numbered sources you can check yourself.</p></div>""",
            unsafe_allow_html=True)


def server_key() -> str:
    try:
        return st.secrets.get("GEMINI_API_KEY", "")
    except FileNotFoundError:
        return ""


# Identical requests within an hour reuse the answer, which saves free quota.
@st.cache_data(ttl=3600, max_entries=100, show_spinner=False)
def cached_search(topic: str, per_query: int):
    return search_web(topic, per_query)


@st.cache_data(ttl=3600, max_entries=100, show_spinner=False)
def cached_report(topic: str, sources: list, words: int, _api_key: str):
    return write_report(topic, sources, words, _api_key)


state = st.session_state
state.setdefault("history", [])
state.setdefault("last_run", 0.0)

with st.sidebar:
    st.header("Settings")
    own_key = st.text_input("Your Gemini API key (optional)", type="password",
                            help="Free from Google AI Studio. Used only for your session.")
    st.header("Your reports")
    if not state.history:
        st.caption("Reports from this visit appear here.")
    for i, item in enumerate(state.history):
        if st.button(item["topic"][:40], key=f"history{i}", width="stretch"):
            state.current = item


def use_example():
    if state.example:
        state.topic = state.example


st.pills("Try an example", ["Future of solid-state batteries", "AI in rural healthcare",
                            "Is a four-day work week effective?"],
         key="example", on_change=use_example)

with st.form("research"):
    topic = st.text_input("Research topic", key="topic", max_chars=200,
                          placeholder="e.g. How are cities adapting to extreme heat?")
    depth = st.radio("Report length", list(DEPTHS), index=1, horizontal=True)
    submitted = st.form_submit_button("Write my report", type="primary", width="stretch")

if submitted:
    topic = " ".join(topic.split())
    api_key = own_key.strip() or server_key()
    wait = int(30 - (time.time() - state.last_run))
    if len(topic) < 3:
        st.warning("Type a topic first.")
    elif not api_key:
        st.error("No API key found. Paste one in the sidebar.")
    elif wait > 0:
        st.info(f"Please wait {wait} seconds before the next report.")
    else:
        state.last_run = time.time()
        try:
            with st.status("Searching the web…", expanded=True) as status:
                settings = DEPTHS[depth]
                sources = cached_search(topic, settings["results"])
                st.write(f"Found {len(sources)} sources.")
                status.update(label="Writing your report…")
                report, model = cached_report(topic, sources, settings["words"], api_key)
                status.update(label="Report ready", state="complete", expanded=False)
            state.current = {"topic": topic, "report": report, "sources": sources, "model": model}
            state.history = [state.current] + state.history[:9]
            st.rerun()
        except ResearchError as error:
            status.update(label="Research stopped", state="error")
            st.error(str(error))

if current := state.get("current"):
    listing = "\n".join(
        f"{n}. [{s['title'].replace('[', '(').replace(']', ')')}](<{s['url']}>)"
        for n, s in enumerate(current["sources"], 1))
    report_tab, source_tab = st.tabs(["Report", f"Sources ({len(current['sources'])})"])
    with report_tab:
        st.caption(f"Written by {current['model']}. AI can be wrong, so check important facts.")
        with st.container(border=True):
            st.markdown(current["report"])
        st.download_button("Download report", f"{current['report']}\n\n## Sources\n{listing}",
                           file_name="research-report.md", mime="text/markdown", type="primary")
    with source_tab:
        st.markdown(listing)
