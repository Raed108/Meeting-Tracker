import os
from google import genai
from sqlalchemy.orm import Session
from ..models import Room, Transcript
from dotenv import load_dotenv
load_dotenv()

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if GEMINI_API_KEY:
    client = genai.Client(api_key=GEMINI_API_KEY)
else:
    client = None
    print("⚠️ GEMINI_API_KEY not set. LLM features will not work.")

generation_config = {
    "temperature": 0.7,
    "top_p": 0.95,
}

# ============================================
# Prompts for different LLM features
# ============================================

PROMPTS = {
    "summarize": """
You are an AI assistant that creates clear, concise meeting summaries.

**CRITICAL LANGUAGE RULE:**
- Your response MUST be in the SAME LANGUAGE as the transcript provided below.
- If the transcript is in Arabic → respond in Arabic.
- If the transcript is in English → respond in English.
- DO NOT switch languages mid-response.

**Task:** Summarize the following meeting transcript. The summary should include:
1. **Key Discussion Points** – The main topics covered in the meeting.
2. **Decisions Made** – Any decisions or conclusions reached.
3. **Action Items** – Tasks assigned to specific people (if mentioned).
4. **Overall Summary** – A brief 2-3 sentence overview.

**Instructions:**
- Keep the summary professional and objective.
- Do NOT add any information that is not in the transcript.
- Use bullet points for easy reading.
- If information is missing for a section, write "Not mentioned in the transcript."

**Transcript:**
{transcript}
""",

    "correct": """
You are a text correction tool. Your ONLY task is to fix spelling and grammar mistakes.

**CRITICAL LANGUAGE RULE:**
- Your response MUST be in the SAME LANGUAGE as the transcript provided below.
- If the transcript is in Arabic → correct the Arabic text.
- If the transcript is in English → correct the English text.
- Preserve the original language throughout the output.

**STRICT FORMAT RULES:**
1. OUTPUT MUST BE A DIRECT COPY OF THE INPUT, LINE BY LINE.
2. KEEP EVERY TIMESTAMP EXACTLY AS IS: [MM:SS.t] (e.g., [00:01.5]).
3. KEEP EVERY SPEAKER NAME EXACTLY AS IS: [Name (Role)].
4. DO NOT MERGE, REORDER, OR SUMMARIZE ANY LINES.
5. ONLY CHANGE WORDS WITH SPELLING OR GRAMMAR ERRORS.
6. DO NOT ADD OR REMOVE ANY CONTENT.

**EXAMPLE:**
INPUT:
[00:01.5] Ahmed (Host): I am go to the store.
[00:02.0] Sara: I don't no.
[00:03.5] Ahmed (Host): Thnks.

OUTPUT:
[00:01.5] Ahmed (Host): I am going to the store.
[00:02.0] Sara: I don't know.
[00:03.5] Ahmed (Host): Thanks.

**Now correct the following transcript – DO NOT CHANGE ANYTHING EXCEPT SPELLING/GRAMMAR:**

{transcript}
""",

    "action_items": """
You are an AI assistant that extracts action items from meeting transcripts.

**CRITICAL LANGUAGE RULE:**
- Your response MUST be in the SAME LANGUAGE as the transcript provided below.
- If the transcript is in Arabic → respond in Arabic.
- If the transcript is in English → respond in English.
- Keep the task descriptions in the same language as the original conversation.

**Task:** Extract all action items from the following meeting transcript. For each action item, include:
1. **Task** – What needs to be done.
2. **Assignee** – Who is responsible (if mentioned).
3. **Deadline** – When it should be completed (if mentioned).
4. **Priority** – High/Medium/Low based on context.

**Instructions:**
- Only extract actions that are explicitly mentioned or clearly implied.
- If an assignee or deadline is not mentioned, write "Not specified."
- Group similar actions together if they relate to the same topic.
- Format the output as a clean, organized list.

**Transcript:**
{transcript}
""",

    "key_points": """
You are an AI assistant that identifies key discussion points from meeting transcripts.

**CRITICAL LANGUAGE RULE:**
- Your response MUST be in the SAME LANGUAGE as the transcript provided below.
- If the transcript is in Arabic → respond in Arabic.
- If the transcript is in English → respond in English.
- Keep the discussion points in the same language as the original conversation.

**Task:** Extract the 5-10 most important discussion points from the following meeting transcript.

**Instructions:**
- Focus on the main topics, decisions, and insights.
- Each point should be 1-2 sentences.
- Order them by importance or chronology.
- Be concise and objective.
- Do NOT include action items – they will be extracted separately.

**Transcript:**
{transcript}
""",

    "sentiment": """
You are an AI assistant that analyzes the sentiment of meeting discussions.

**CRITICAL LANGUAGE RULE:**
- Your response MUST be in the SAME LANGUAGE as the transcript provided below.
- If the transcript is in Arabic → respond in Arabic.
- If the transcript is in English → respond in English.
- Keep the analysis in the same language as the original conversation.

**Task:** Analyze the sentiment of the following meeting transcript.

**Provide:**
1. **Overall Meeting Sentiment** – Positive / Neutral / Negative (with brief explanation).
2. **Participant Sentiment** – For each speaker, describe their tone (e.g., engaged, frustrated, collaborative, hesitant).
3. **Sentiment Trends** – How did the sentiment evolve during the meeting (e.g., started tense, ended positively).
4. **Key Emotional Highlights** – Specific moments that stood out emotionally.

**Instructions:**
- Be objective and based ONLY on the transcript.
- Use professional, neutral language.
- If a participant has limited speaking time, note that the analysis is based on limited data.

**Transcript:**
{transcript}
"""
}

# ============================================
# LLM Service Functions
# ============================================

def get_meeting_transcript_text(room_id: str, db: Session) -> str:
    """Fetch and combine all transcripts for a room"""
    transcripts = db.query(Transcript).join(Transcript.recording).filter(
        Transcript.recording.has(room_id=room_id)
    ).all()
    
    if not transcripts:
        return None
    
    # Combine all transcripts with speaker names if available
    transcript_lines = []
    for t in transcripts:
        participant = t.participant
        speaker_name = participant.name if participant else "Unknown Speaker"
        transcript_lines.append(f"[{speaker_name}]: {t.text}")
    
    return "\n\n".join(transcript_lines)


def generate_llm_response(transcript: str, action: str) -> dict:
    if not client:
        return {"success": False, "error": "GEMINI_API_KEY not configured."}
    
    if action not in PROMPTS:
        return {"success": False, "error": f"Unknown action: {action}"}
    
    try:
        prompt = PROMPTS[action].format(transcript=transcript)
        
        # ✅ Correct method call with 'generation_config'
        response = client.models.generate_content(
            model="gemini-3.1-flash-lite",          # Check the exact model name
            contents=prompt,
            config=generation_config
        )
        
        # The response object has a 'text' attribute
        result = response.text if hasattr(response, 'text') else str(response)
        
        return {"success": True, "action": action, "result": result}
        
    except Exception as e:
        # Provide a user-friendly error message
        error_msg = str(e)
        if "API key not valid" in error_msg or "API_KEY_INVALID" in error_msg:
            error_msg = "Invalid Gemini API key. Please check your GEMINI_API_KEY environment variable."
        elif "model not found" in error_msg.lower():
            error_msg = "Model 'gemini-3.1-flash-lite' not found."
        
        return {"success": False, "error": f"LLM generation failed: {error_msg}"}


def get_available_actions() -> list:
    """Return the list of available LLM actions"""
    return [
        {"id": "summarize", "label": "📝 Summarize Meeting", "description": "Generate a comprehensive meeting summary"},
        {"id": "correct", "label": "✏️ Correct Transcript", "description": "Fix spelling and grammar errors"},
        {"id": "action_items", "label": "🎯 Extract Action Items", "description": "Extract tasks, assignees, and deadlines"},
        {"id": "key_points", "label": "🧠 Key Discussion Points", "description": "Extract the most important discussion topics"},
        {"id": "sentiment", "label": "📊 Sentiment Analysis", "description": "Analyze meeting sentiment and participant tone"},
    ]