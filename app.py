import streamlit as st
import os
import re
import pandas as pd

from dotenv import load_dotenv
from google import genai
from PyPDF2 import PdfReader
from history import load_history, save_interview
from fpdf import FPDF


# ---------------------------------
# PDF FEEDBACK FUNCTION
# ---------------------------------

def create_feedback_pdf(feedback, language="English"):
    font_dir = os.path.join(os.path.dirname(__file__), "fonts")
    telugu_font = os.path.join(font_dir, "NotoSansTelugu-Regular.ttf")
    hindi_font = os.path.join(font_dir, "NotoSansDevanagari-Regular.ttf")

    pdf = FPDF()
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", size=18)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(
        w=pdf.epw, h=12, text="Interview Feedback Report",
        align="C", new_x="LMARGIN", new_y="NEXT"
    )
    pdf.ln(8)

    if language == "Telugu":
        selected_font, script, lang_code = telugu_font, "telu", "te"
    elif language == "Hindi":
        selected_font, script, lang_code = hindi_font, "deva", "hi"
    else:
        selected_font, script, lang_code = None, None, None

    if selected_font:
        if not os.path.isfile(selected_font):
            raise FileNotFoundError(f"Required font not found: {selected_font}")
        pdf.add_font("InterviewFont", style="", fname=selected_font)
        pdf.set_font("InterviewFont", size=11)
        pdf.set_text_shaping(
            use_shaping_engine=True,
            direction="ltr",
            script=script,
            language=lang_code
        )
    else:
        pdf.set_font("Helvetica", size=11)

    feedback = (feedback or "").replace("\t", "    ")

    for raw_line in feedback.splitlines():
        line = raw_line.strip()
        if not line:
            pdf.set_x(pdf.l_margin)
            pdf.ln(3)
            continue

        line = re.sub(r"\*\*(.*?)\*\*", r"\1", line)
        line = re.sub(r"\*(.*?)\*", r"\1", line)
        line = re.sub(r"__(.*?)__", r"\1", line)
        line = re.sub(r"`(.*?)`", r"\1", line)

        # Reset the cursor to the left margin for every line.
        # This prevents multi_cell from starting later lines at the right edge.
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            w=pdf.epw,
            h=7,
            text=line,
            align="L",
            new_x="LMARGIN",
            new_y="NEXT"
        )

    return bytes(pdf.output())


# ---------------------------------
# LOAD API KEY
# ---------------------------------

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None


# ---------------------------------
# PAGE CONFIGURATION
# ---------------------------------

st.set_page_config(
    page_title="Multilingual Interview Simulator",
    page_icon="🎯",
    layout="centered"
)

st.title("🎯 Multilingual Placement Interview Simulator")
st.write("Practice interviews and improve your placement skills with AI!")
st.divider()


# ---------------------------------
# INTERVIEW SETTINGS
# ---------------------------------

st.subheader("Let's Start Your Mock Interview")

job_roles = [
    "Software Developer", "Python Developer", "Java Developer",
    "C++ Developer", "Frontend Developer", "Backend Developer",
    "Full Stack Developer", "Web Developer", "Mobile App Developer",
    "Android Developer", "iOS Developer", "Data Analyst",
    "Data Scientist", "Machine Learning Engineer", "AI Engineer",
    "AI/ML Engineer", "Deep Learning Engineer", "Cloud Engineer",
    "DevOps Engineer", "Cybersecurity Analyst", "Network Engineer",
    "Database Administrator", "UI/UX Designer", "Software Tester",
    "QA Engineer", "Automation Tester", "Business Analyst",
    "Product Manager", "HR Recruiter", "Technical Support Engineer",
    "Embedded Systems Engineer", "Blockchain Developer",
    "Game Developer", "System Engineer"
]

role = st.selectbox("Select your Job Role", job_roles)
interview_type = st.selectbox(
    "Select Interview Type",
    ["Technical Interview", "HR Interview", "Behavioral Interview"]
)
language = st.selectbox("Select Interview Language", ["English", "Telugu", "Hindi"])
level = st.selectbox("Select Difficulty Level", ["Beginner", "Intermediate", "Advanced"])


# ---------------------------------
# SESSION STATE
# ---------------------------------

if "question" not in st.session_state:
    st.session_state.question = ""
if "feedback" not in st.session_state:
    st.session_state.feedback = ""
if "pdf_data" not in st.session_state:
    st.session_state.pdf_data = None
if "pdf_language" not in st.session_state:
    st.session_state.pdf_language = None


# ---------------------------------
# GENERATE INTERVIEW QUESTION
# ---------------------------------

if st.button("Generate Interview Question"):
    if not client:
        st.error("Gemini API key not found! Check your .env file.")
    else:
        with st.spinner("Generating your question..."):
            try:
                prompt = f"""
                Act as a professional placement interviewer.

                Job Role: {role}
                Interview Type: {interview_type}
                Language: {language}
                Difficulty: {level}

                If Technical Interview:
                Ask about programming, technical concepts and databases.

                If HR Interview:
                Ask about self introduction, strengths, weaknesses,
                career goals and teamwork.

                If Behavioral Interview:
                Ask about real-life situations, leadership,
                problem-solving and teamwork.

                Generate exactly ONE relevant interview question.

                STRICT LANGUAGE RULE:
                The selected language is {language}.
                Write the entire question ONLY in {language}.
                If the selected language is Hindi, use Hindi in Devanagari script.
                If the selected language is Telugu, use Telugu script.
                If the selected language is English, use English.
                Do NOT use Korean, Japanese, Chinese, or any other language.
                Do NOT translate the language name. Follow the selected language exactly.
                Give only the question, with no introduction or explanation.
                """
                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=prompt
                )
                st.session_state.question = response.text or ""
                st.session_state.feedback = ""
                st.session_state.pdf_data = None
                st.session_state.pdf_language = None
            except Exception as e:
                st.error(f"Question generation failed: {e}")


# ---------------------------------
# DISPLAY QUESTION AND ANSWER
# ---------------------------------

if st.session_state.question:
    st.divider()
    st.subheader("Your Interview Question")
    st.write(st.session_state.question)

    answer = st.text_area(
        "Type your answer here:",
        height=150,
        placeholder="Write your interview answer..."
    )

    # ---------------------------------
    # EVALUATE ANSWER
    # ---------------------------------

    if st.button("Evaluate My Answer"):
        if not answer.strip():
            st.warning("Please enter your answer first.")
        elif not client:
            st.error("Gemini API key not found!")
        else:
            with st.spinner("AI is evaluating your answer..."):
                try:
                    feedback_prompt = f"""
                    Act as a professional placement interview evaluator.

                    Job Role: {role}
                    Interview Type: {interview_type}
                    Difficulty: {level}
                    Language: {language}

                    Interview Question:
                    {st.session_state.question}

                    Candidate Answer:
                    {answer}

                    Evaluate according to the selected interview type.

                    For Technical Interview:
                    Evaluate technical correctness, concepts and explanation.

                    For HR Interview:
                    Evaluate communication, clarity, confidence and relevance.

                    For Behavioral Interview:
                    Evaluate problem-solving, teamwork and decision-making.

                    STRICT LANGUAGE RULE:
                    Write ALL feedback ONLY in {language}.
                    If Hindi is selected, use Hindi in Devanagari script.
                    If Telugu is selected, use Telugu script.
                    If English is selected, use English.
                    Do NOT use Korean, Japanese, Chinese, or any other language.
                    Keep programming keywords and code identifiers in their standard form.

                    IMPORTANT:
                    The FIRST line MUST follow this exact format:

                    Score: [number]/10

                    Give a score between 0 and 10.

                    Include:
                    1. Score out of 10
                    2. What was good?
                    3. What needs improvement?
                    4. Correct or improved sample answer
                    5. Interview preparation tip

                    Be helpful, clear and beginner-friendly.
                    """
                    result = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=feedback_prompt
                    )
                    feedback_text = result.text or ""

                    if not feedback_text.strip():
                        st.error("AI returned an empty response.")
                    else:
                        st.session_state.feedback = feedback_text
                        st.session_state.pdf_data = None
                        st.session_state.pdf_language = None

                        score_match = re.search(
                            r"Score\s*:\s*(\d+(?:\.\d+)?)\s*/\s*10",
                            feedback_text,
                            re.IGNORECASE
                        )
                        if score_match:
                            score = float(score_match.group(1))
                            if 0 <= score <= 10:
                                save_interview(role, language, score)
                                st.success("Your interview score has been saved!")
                            else:
                                st.warning("AI returned an invalid score.")
                        else:
                            st.warning(
                                "Score format not detected. History was not updated."
                            )
                except Exception as e:
                    st.error(f"Evaluation failed: {e}")

    # ---------------------------------
    # DISPLAY FEEDBACK
    # ---------------------------------

    if st.session_state.feedback:
        st.divider()
        st.subheader("📊 AI Feedback")
        st.markdown(st.session_state.feedback)

        try:
            if (
                st.session_state.pdf_data is None
                or st.session_state.pdf_language != language
            ):
                st.session_state.pdf_data = create_feedback_pdf(
                    st.session_state.feedback,
                    language
                )
                st.session_state.pdf_language = language

            st.download_button(
                label="📄 Download Feedback PDF",
                data=st.session_state.pdf_data,
                file_name="Interview_Feedback.pdf",
                mime="application/pdf",
                key="download_feedback_pdf"
            )
        except Exception as e:
            st.error(f"PDF generation failed: {e}")


# ---------------------------------
# RESUME ANALYSIS
# ---------------------------------

st.divider()
st.header("📄 AI Resume Analyzer")
st.write(
    "Upload your resume and get AI-powered feedback "
    "for your selected job role."
)

uploaded_file = st.file_uploader(
    "Upload Your Resume (PDF only)",
    type=["pdf"]
)

if uploaded_file is not None:
    st.success("Resume uploaded successfully!")

    if st.button("Analyze My Resume"):
        if not client:
            st.error("Gemini API key not found!")
        else:
            with st.spinner("AI is analyzing your resume..."):
                try:
                    pdf_reader = PdfReader(uploaded_file)
                    resume_text = ""
                    for page in pdf_reader.pages:
                        resume_text += page.extract_text() or ""

                    if not resume_text.strip():
                        st.warning(
                            "Could not extract text. Please upload a text-based PDF."
                        )
                    else:
                        resume_prompt = f"""
                        Act as a professional technical recruiter.

                        Analyze this candidate's resume for:
                        {role}

                        STRICT LANGUAGE RULE:
                        Write the complete resume analysis ONLY in {language}.
                        If Hindi is selected, use Hindi in Devanagari script.
                        If Telugu is selected, use Telugu script.
                        If English is selected, use English.
                        Do NOT use Korean, Japanese, Chinese, or any other language.
                        Keep technical skill names and programming terms in their standard form.

                        Resume Content:
                        {resume_text[:12000]}

                        Provide:

                        1. Resume Summary
                        2. Technical Skills Identified
                        3. Strengths
                        4. Missing Skills for the selected job role
                        5. Suggestions to improve the resume
                        6. Overall Resume Match Score out of 100

                        Be beginner-friendly and specific.
                        Do not invent skills or experience.
                        """
                        result = client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=resume_prompt
                        )
                        st.subheader("📊 Resume Analysis Report")
                        st.markdown(result.text or "No analysis returned.")
                except Exception as e:
                    st.error(f"Resume analysis failed: {e}")


# ---------------------------------
# INTERVIEW HISTORY DASHBOARD
# ---------------------------------

st.divider()
st.header("📊 My Interview Dashboard")

try:
    history = load_history()

    if history:
        total = len(history)
        average = sum(item["score"] for item in history) / total
        best = max(item["score"] for item in history)

        col1, col2, col3 = st.columns(3)
        col1.metric("Total Interviews", total)
        col2.metric("Average Score", f"{average:.1f}/10")
        col3.metric("Best Score", f"{best}/10")

        st.subheader("Previous Interview Results")
        for item in reversed(history):
            st.write(
                f"**{item['role']}** | "
                f"{item['language']} | "
                f"Score: {item['score']}/10"
            )

        st.divider()
        st.subheader("📈 Interview Score Improvement")

        chart_data = pd.DataFrame({
            "Interview": range(1, len(history) + 1),
            "Score": [item["score"] for item in history]
        })
        st.line_chart(chart_data, x="Interview", y="Score")
    else:
        st.info("No interview history yet. Complete an interview first!")

except Exception as e:
    st.error(f"Could not load interview history: {e}")
