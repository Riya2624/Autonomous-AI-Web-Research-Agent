import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st
from app.services import research
from app.storage import list_history
from app.reports import create_pdf, create_docx
from app.rag import ResearchKnowledgeBase, ingest_text_file

st.set_page_config(page_title="Autonomous Research Agent", page_icon="🔎", layout="wide")
st.title("🔎 Autonomous AI Research Agent")
st.caption("LangGraph • Groq • SerpAPI • RAG • Source-aware research")

with st.sidebar:
    st.header("Research settings")
    use_cache = st.checkbox("Use 24-hour research cache", value=True)
    st.info("Add GROQ_API_KEY and SERPAPI_API_KEY to your .env file before running.")
    st.divider()
    st.subheader("Research history")
    for item in list_history(10):
        with st.expander(f"{item.get('query','Untitled')[:55]}"):
            st.caption(item.get("created_at", ""))

tab_research, tab_knowledge = st.tabs(["Research", "Document Knowledge Base"])

with tab_research:
    query = st.text_area("What would you like to research?", height=100,
                         placeholder="Example: Compare current open-source agentic AI frameworks for enterprise use.")
    if st.button("Start autonomous research", type="primary", disabled=not query.strip()):
        with st.spinner("Planning, searching, extracting, verifying, and writing..."):
            try:
                result = research(query, use_cache=use_cache)
                st.session_state["last_result"] = result
            except Exception as exc:
                st.error(f"Research failed: {exc}")

    result = st.session_state.get("last_result")
    if result:
        st.success(f"Research complete • ID: {result.get('id', 'cached')}")
        if result.get("cached"):
            st.caption("Loaded from the local 24-hour cache.")
        with st.expander("Research plan", expanded=False):
            st.json(result.get("plan", {}))
        with st.expander("Research analysis and verification", expanded=False):
            st.json(result.get("analysis", {}))
        st.markdown(result.get("report", ""))
        col1, col2 = st.columns(2)
        col1.download_button("Download PDF", create_pdf(result.get("report", "")),
                             file_name="research_report.pdf", mime="application/pdf")
        col2.download_button("Download DOCX", create_docx(result.get("report", "")),
                             file_name="research_report.docx",
                             mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        with st.expander(f"Sources ({len(result.get('sources', []))})"):
            for index, source in enumerate(result.get("sources", []), 1):
                st.markdown(f"**[S{index}] {source.get('title', 'Untitled')}**")
                st.write(source.get("url", ""))
                st.caption((source.get("content") or source.get("snippet") or "")[:500])
        if result.get("errors"):
            with st.expander("Non-fatal warnings"):
                for error in result["errors"]:
                    st.warning(error)

with tab_knowledge:
    st.subheader("Upload documents to your local research knowledge base")
    uploaded = st.file_uploader("Upload PDF, DOCX, TXT, or Markdown", type=["pdf", "docx", "txt", "md"])
    if uploaded and st.button("Index document"):
        upload_dir = Path("data/uploads")
        upload_dir.mkdir(parents=True, exist_ok=True)
        destination = upload_dir / uploaded.name
        destination.write_bytes(uploaded.getbuffer())
        try:
            parsed = ingest_text_file(destination)
            count = ResearchKnowledgeBase().add_documents(parsed["chunks"])
            st.success(f"Indexed {count} chunks from {uploaded.name}.")
        except Exception as exc:
            st.error(f"Indexing failed: {exc}")
    question = st.text_input("Ask a question about your uploaded documents")
    if st.button("Search knowledge base", disabled=not question.strip()):
        try:
            results = ResearchKnowledgeBase().search(question)
            if not results:
                st.info("No indexed documents found. Upload a document first.")
            for result in results:
                st.markdown(f"**{result['metadata'].get('filename', 'Document')}**")
                st.write(result["text"])
                st.caption(f"Cosine distance: {result.get('distance', 0):.4f}")
        except Exception as exc:
            st.error(f"Knowledge search failed: {exc}")
