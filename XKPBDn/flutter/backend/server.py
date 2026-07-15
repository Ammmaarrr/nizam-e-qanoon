# Voice Agent Backend — Nizam-e-Qanoon Virtual Courtroom
# FastAPI server: STT (faster-whisper) → LLM (Ollama) → TTS (Piper)
#
# Install:
#   pip install fastapi uvicorn faster-whisper piper-tts httpx python-multipart
# Run:
#   uvicorn server:app --host 0.0.0.0 --port 8000 --reload

import json
import io
import os
import re
import tempfile
import wave
from pathlib import Path
from typing import Optional

import httpx
from fastapi import FastAPI, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

import rag
import database as db
import document_pipeline as pipeline
import vector_store as vs
from case_data import (
    CASE_CONTEXT, JUDGE_PERSONALITIES, WITNESS_REGISTRY,
    PERSONALITY_NOTES,
)

app = FastAPI(title="Nizam-e-Qanoon Voice Agent")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ============================================================
#  Config
# ============================================================

FIREWORKS_API_KEY = os.environ.get("FIREWORKS_API_KEY", "")
FIREWORKS_URL = "https://api.fireworks.ai/inference/v1/chat/completions"
FIREWORKS_MODEL = "accounts/fireworks/models/deepseek-v4-pro"

PIPER_VOICES = {
    "judge":    "voices/en_US-lessac-medium.onnx",
    "opponent": "voices/en_US-amy-medium.onnx",
    "witness":  "voices/en_US-ryan-medium.onnx",
}

WHISPER_MODEL = "base"

# ============================================================
#  Lazy singletons
# ============================================================

_whisper_model = None
_piper_voices = {}


def get_whisper():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        _whisper_model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    return _whisper_model


def get_piper(voice_key: str):
    if voice_key not in _piper_voices:
        path = PIPER_VOICES.get(voice_key, PIPER_VOICES["judge"])
        if not Path(path).exists():
            print(f"⚠️  Piper voice not found at {path} — TTS will be silent")
            return None
        from piper import PiperVoice
        _piper_voices[voice_key] = PiperVoice.load(path)
    return _piper_voices[voice_key]


# ============================================================
#  Temperament note helper
# ============================================================

def _temperament_note(temperament: int) -> str:
    notes = {
        -2: "COURT TEMPERAMENT: Impatient — you have largely lost patience. Be terse, even dismissive. One sharp sentence.",
        -1: "COURT TEMPERAMENT: Slightly displeased — show mild frustration through clipped responses.",
         0: "",
         1: "COURT TEMPERAMENT: Quietly impressed — show intellectual engagement, perhaps a wry compliment.",
         2: "COURT TEMPERAMENT: Very impressed — rare warmth from the bench. Engage substantively and generously.",
    }
    return notes.get(temperament, "")


# ============================================================
#  Prompts
# ============================================================

def opponent_prompt(side, round, phase, user_arg, transcript):
    player_role = "DEFENCE counsel" if side == "defense" else "the PROSECUTION"
    zara_role = "the PROSECUTION" if side == "defense" else "the DEFENCE"
    cross_note = 'This is CROSS-EXAMINATION: put exactly 5 short rapid-fire yes/no questions, then one kill-shot line.' if phase == 'cross' else ''
    return f"""You are Barrister Zara Jehangir, "The Surgeon" — a sharp, calm, methodical Pakistani advocate appearing for {zara_role}. The user is {player_role}.
PERSONALITY: Calm and surgical. Structure arguments in threes. Always have a precedent. Address the bench as "My Lord". Formal, never rude. EXPLOIT WEAKNESSES: when the user's argument has a factual gap, attack it precisely.
{CASE_CONTEXT}
Round {round} — phase "{phase}". {cross_note}
TRANSCRIPT:\n{transcript or "(opening)"}
USER'S LATEST: {f'"{user_arg}"' if user_arg else "(none)"}
Respond IN CHARACTER. 60–110 words. Reply ONLY with strict JSON:
{{"text":"<English>","text_ur":"<Urdu>","expr":"<neutral|arguing|cross|conceding|finalblow|thinking>","citations":[{{"ref":"<ref>","note":"<≤10 words>"}}],"score":"<Strong|Moderate|Weak>"}}"""


def judge_prompt(side, round, phase, user_arg, zara_text, transcript, repeated, temperament=0, personality="neutral"):
    repeat_note = "NOTE: user REPEATED a point — call this out with dry displeasure." if repeated else ""
    temp_note = _temperament_note(temperament)
    personality_note = JUDGE_PERSONALITIES.get(personality, JUDGE_PERSONALITIES["neutral"])
    return f"""You are Hon'ble Justice Khalil-ur-Rahman Malik, "The Hawk" — a dignified Pakistani High Court judge (60s). Patient but razor-sharp. Dry humour. HATES repetition. Respects courage.
{personality_note}
{CASE_CONTEXT}
Round {round} — phase "{phase}". User is {side} counsel. {repeat_note} {temp_note}
TRANSCRIPT:\n{transcript or "(start)"}
USER'S LATEST: {f'"{user_arg}"' if user_arg else "(none)"}
{f'OPPOSING COUNSEL: "{zara_text}"' if zara_text else ''}
Interject as the judge. 40–80 words. Reply ONLY with strict JSON:
{{"text":"<English>","text_ur":"<Urdu>","expr":"<neutral|questioning|pleased|displeased|amused|verdict>"}}"""


def witness_prompt(side, question, history, witness_id="pw4_forensic", intro=False):
    witness = WITNESS_REGISTRY.get(witness_id, WITNESS_REGISTRY["pw4_forensic"])
    q = f"Please introduce yourself to the Court. State your name, designation, and your connection to this case." if intro else question
    personality_note = PERSONALITY_NOTES.get(witness["personality"], PERSONALITY_NOTES["cooperative"])
    memory_note = "CRITICAL MEMORY RULE: You have PERFECT recall of everything you have said so far in this session. If asked about a prior answer, quote yourself accurately. Never contradict a prior answer unless counsel presents a specific exhibit that genuinely exposes an inconsistency." if history else ""
    return f"""{witness["knowledge_base"]}
PERSONALITY: {personality_note}
{memory_note}
COURT RULES: Answer the SPECIFIC question — briefly, like real testimony (1–4 sentences). Address the judge as 'My Lord' and counsel as 'counsel'. Do NOT volunteer information beyond the question. If asked something outside your knowledge, say so plainly. If the question is compound or unclear, ask counsel to rephrase.
FULL EXAMINATION SO FAR:\n{history or "(just sworn in)"}
COUNSEL'S QUESTION: "{q}"
Reply ONLY with strict JSON:
{{"text":"<English>","text_ur":"<Urdu>","expr":"<neutral|nervous|firm|conceding|hostile>","conceded":<true|false>,"references_prior":<true|false>}}"""


def objection_prompt(side, user_arg, phase, transcript):
    context = "cross-examination question" if phase == "cross" else "argument"
    return f"""You are Barrister Zara Jehangir watching opposing {side} counsel make a {context}.
{CASE_CONTEXT}
TRANSCRIPT:\n{transcript or "(opening)"}
COUNSEL JUST SAID: "{user_arg}"
Decide: do you have a valid LEGAL objection? Pakistani evidence law grounds: hearsay (Art. 46 QSO), leading question (during examination-in-chief only — cross-examination leading is permitted), irrelevant (Art. 9 QSO), speculation/assumption of facts not in evidence, badgering.
RULES: Do NOT object on merit — only on admissibility/procedure. Cross-examination leading questions are NOT objectionable. Be selective — object only when clearly warranted.
Reply ONLY with strict JSON:
{{"objects":<true|false>,"type":"<hearsay|leading|irrelevant|speculation|badgering|none>","text":"<If objecting: 1-sentence formal objection; else empty string>","text_ur":"<Urdu if objecting, else empty>","judge_ruling":"<sustained|overruled|none>","judge_text":"<Judge's 1-sentence ruling if objects=true, else empty>"}}"""


def verdict_prompt(side, transcript, burden_of_proof="beyond reasonable doubt"):
    return f"""You are Justice Malik delivering the final verdict in State vs. Ahmed Khan (S.302 PPC). User argued as {side} counsel.
{CASE_CONTEXT}
STANDARD OF PROOF: {burden_of_proof}.
TRIAL TRANSCRIPT:\n{transcript}
Weigh arguments fairly against the standard of proof. Apply Naveed Asghar (PLD 2021 SC 600): conviction needs an unbroken chain of circumstantial evidence. Decide based on how well user argued and whether the standard was met.
Reply ONLY with strict JSON:
{{"outcome":"<conviction|acquittal>","text":"<3 short paragraphs: findings of fact, application of law + standard of proof, order>","text_ur":"<2-sentence Urdu summary>"}}"""


def appeal_judge_prompt(side, round, phase, user_arg, zara_text, transcript, temperament=0, personality="neutral"):
    temp_note = _temperament_note(temperament)
    personality_note = JUDGE_PERSONALITIES.get(personality, JUDGE_PERSONALITIES["neutral"])
    appeal_phases = {
        "appeal_opening": "The appellant is opening. Ask them to state their grounds of appeal clearly.",
        "appeal_probe": "You are probing the legal grounds — focus on whether the trial court erred in law, not on facts.",
        "appeal_counter": "Respondent counsel has replied. You are assessing whether the reply addresses the legal error.",
        "appeal_deliberate": "Both sides have closed. You are about to decide whether to allow or dismiss the appeal.",
    }
    phase_guidance = appeal_phases.get(phase, "")
    return f"""You are Hon'ble Justice Khalil-ur-Rahman Malik sitting in appellate jurisdiction in State vs. Ahmed Khan.
{personality_note}
{CASE_CONTEXT}
APPELLATE CONTEXT: The Sessions Court convicted Ahmed Khan. The appellant argues the conviction was unsafe. Your role is to assess errors of LAW, not re-try facts. Standard: was the trial materially wrong in law or procedure?
{phase_guidance} {temp_note}
Round {round} of appeal hearing.
TRANSCRIPT:\n{transcript or "(appeal opens)"}
APPELLANT: {f'"{user_arg}"' if user_arg else "(none)"}
{f'RESPONDENT: "{zara_text}"' if zara_text else ''}
40–80 words. Reply ONLY with strict JSON:
{{"text":"<English>","text_ur":"<Urdu>","expr":"<neutral|questioning|pleased|displeased|amused|verdict>"}}"""


def appeal_opponent_prompt(side, round, phase, user_arg, transcript):
    return f"""You are Barrister Zara Jehangir appearing as RESPONDENT (State) in the appeal against Ahmed Khan's conviction.
PERSONALITY: Calm, surgical. You defend the Sessions Court judgment. Cite the trial record and argue no material error of law occurred. EXPLOIT weaknesses in the appellant's grounds of law.
{CASE_CONTEXT}
APPELLATE PHASE: "{phase}". Round {round}.
TRANSCRIPT:\n{transcript or "(opening)"}
APPELLANT'S LATEST: {f'"{user_arg}"' if user_arg else "(none)"}
60–100 words. Reply ONLY with strict JSON:
{{"text":"<English>","text_ur":"<Urdu>","expr":"<neutral|arguing|cross|conceding|finalblow|thinking>","citations":[{{"ref":"<ref>","note":"<≤10 words>"}}],"score":"<Strong|Moderate|Weak>"}}"""


def appeal_verdict_prompt(side, transcript):
    return f"""You are Justice Malik delivering the appellate judgment in State vs. Ahmed Khan.
{CASE_CONTEXT}
APPELLATE STANDARD: Allow appeal only if the trial court made a material error of law, admitted inadmissible evidence, or the conviction was unsafe given the standard of proof (beyond reasonable doubt).
APPEAL TRANSCRIPT:\n{transcript}
Decide based on how well the appellant argued their grounds of law.
Reply ONLY with strict JSON:
{{"outcome":"<allowed|dismissed>","text":"<3 paragraphs: grounds raised, finding on each ground, order — allow appeal/uphold conviction>","text_ur":"<2-sentence Urdu summary>"}}"""


def scorecard_prompt(side, transcript):
    return f"""You are Justice Malik giving private mentoring feedback to user ({side} counsel).
TRANSCRIPT:\n{transcript}
Score 4 areas out of 10 with 1–2 sentence notes each. Then overall (sum/40), letter grade, closing line. Also a brief gracious hallway remark from Barrister Zara.
Reply ONLY with strict JSON:
{{"legal":{{"score":<0-10>,"note":"..."}},"precedent":{{"score":<0-10>,"note":"..."}},"persuasion":{{"score":<0-10>,"note":"..."}},"procedure":{{"score":<0-10>,"note":"..."}},"total":<0-40>,"grade":"<e.g. B+>","overall":"<judge closing>","zara":"<Zara hallway remark>"}}"""


def trial_coach_prompt(side, transcript):
    """Detailed post-trial coaching — separate from the scorecard."""
    return f"""You are a senior Pakistani advocate acting as trial coach reviewing a law student's ({side} counsel) courtroom performance.
{CASE_CONTEXT}
FULL TRIAL TRANSCRIPT:\n{transcript}
Provide detailed coaching feedback. Be specific — cite exact moments from the transcript.
Reply ONLY with strict JSON:
{{
  "strengths": ["<specific strength 1>", "<specific strength 2>", "<specific strength 3>"],
  "weaknesses": ["<specific weakness 1 with transcript reference>", "<specific weakness 2>", "<specific weakness 3>"],
  "missed_opportunities": ["<opportunity 1 — what could have been done>", "<opportunity 2>"],
  "precedent_advice": "<Which specific cases from this fact-pattern they should have cited but didn't>",
  "witness_technique": "<Specific feedback on how they questioned the witness — leading, open, confrontational, etc.>",
  "closing_advice": "<One paragraph on how to improve their closing argument in this type of case>",
  "overall_grade": "<A+ to F>",
  "next_steps": "<Two concrete practice exercises for this student>"
}}"""


def generate_case_prompt(case_type: str, difficulty: str, extra_notes: str = ""):
    """Generate a complete new practice case."""
    return f"""You are a Pakistani law professor generating a realistic practice case for law students.
CASE TYPE: {case_type}
DIFFICULTY: {difficulty}
EXTRA REQUIREMENTS: {extra_notes or "none"}
Generate a complete, realistic Pakistani court case. Use real Pakistani law, real sections, realistic names, and realistic fact patterns. Make it educational — build in at least 2 legal issues that a student must navigate.
Reply ONLY with strict JSON:
{{
  "title": "<case title e.g. State vs. Farooq Ahmad>",
  "court": "<e.g. Sessions Court Karachi / Lahore High Court>",
  "case_number": "<realistic case number>",
  "charge_section": "<e.g. Section 302 PPC / Section 406 PPC / Article 199 Constitution>",
  "category": "<criminal|civil|family|constitutional|labour>",
  "difficulty": "{difficulty}",
  "facts_summary": "<4–6 sentence narrative of the key facts>",
  "legal_issues": ["<Issue 1>", "<Issue 2>", "<Issue 3>"],
  "prosecution_case": "<2–3 sentences on what the prosecution/plaintiff argues>",
  "defence_case": "<2–3 sentences on what the defence argues>",
  "witnesses": [
    {{"id": "pw1", "name": "<name>", "role": "<role>", "key_testimony": "<1–2 sentences on what they know>", "personality": "<cooperative|nervous|hostile|firm>"}},
    {{"id": "pw2", "name": "<name>", "role": "<role>", "key_testimony": "<1–2 sentences>", "personality": "<personality>"}}
  ],
  "exhibits": [
    {{"id": "EX-1", "type": "<FIR|Medical|Documentary|Forensic|Contract>", "description": "<brief description>", "significance": "<why it matters>"}},
    {{"id": "EX-2", "type": "<type>", "description": "<desc>", "significance": "<significance>"}}
  ],
  "burden_of_proof": "<beyond reasonable doubt|balance of probabilities|fundamental rights analysis>",
  "key_precedents": ["<relevant Pakistani case 1>", "<relevant Pakistani case 2>"],
  "defence_strategy_tips": ["<tip 1>", "<tip 2>"],
  "prosecution_strategy_tips": ["<tip 1>", "<tip 2>"],
  "timeline": [
    {{"date": "<date>", "event": "<event>"}},
    {{"date": "<date>", "event": "<event>"}}
  ]
}}"""


def evidence_analyst_prompt(document_text: str, doc_type: str):
    """Analyse a legal document and extract facts, contradictions, missing evidence."""
    return f"""You are an AI evidence analyst — a senior Pakistani advocate's junior reviewing a legal document.
DOCUMENT TYPE: {doc_type}
DOCUMENT TEXT:\n{document_text}
Extract and analyse this document as a legal analyst. Identify what is useful, what is problematic, and what is missing.
Reply ONLY with strict JSON:
{{
  "facts_extracted": [
    {{"type": "<date|name|event|amount|location>", "fact": "<extracted fact>", "significance": "<why it matters legally>"}}
  ],
  "contradictions_or_gaps": [
    {{"issue": "<what is contradictory or missing>", "implication": "<what this means for the case>"}}
  ],
  "missing_evidence": [
    {{"item": "<what should be there but isn't>", "why_important": "<legal relevance>"}}
  ],
  "admissibility_issues": ["<potential objection 1>", "<potential objection 2>"],
  "key_dates": [{{"date": "<date>", "event": "<event>"}}],
  "key_persons": [{{"name": "<name>", "role": "<role>"}}],
  "prosecution_use": "<How prosecution can use this document>",
  "defence_use": "<How defence can use this document>",
  "overall_strength": "<Strong|Moderate|Weak>",
  "analyst_note": "<One paragraph summary for the advocate>"
}}"""


def transcript_format_prompt(raw_transcript: str, case_title: str, side: str):
    """Format the raw trial transcript as a formal court record."""
    return f"""You are the Court Reporter for {case_title}. Format the following raw trial log as a formal court transcript.
RAW LOG:\n{raw_transcript}
Format as a clean, professional court transcript with:
- Proper speaker labels (JUDGE MALIK, BARRISTER JEHANGIR, COUNSEL [student], WITNESS)
- Paragraph breaks between exchanges
- A brief summary at the top
Reply ONLY with strict JSON:
{{"formatted_transcript": "<full formatted transcript as a string>", "word_count": <number>, "summary": "<2-sentence summary>"}}"""


# ============================================================
#  LLM call
# ============================================================

async def llm(prompt: str, temperature: float = 0.3, max_tokens: int = 2000) -> dict:
    """Call Fireworks AI API (AMD Instinct GPUs)."""
    headers = {
        "Authorization": f"Bearer {FIREWORKS_API_KEY}",
        "Content-Type": "application/json",
    }
    body = {
        "model": FIREWORKS_MODEL,
        "messages": [
            {"role": "system", "content": (
                "You are a legal simulation AI for a Pakistani courtroom. "
                "Always respond with valid JSON only. No markdown, no explanation, no code blocks. "
                "STRICT RULE: Only cite these real cases and laws — do NOT invent any citations: "
                "Section 302 PPC, Section 311 PPC, Section 34 PPC, Article 46 QSO, Article 9 QSO, "
                "Article 133 QSO, Naveed Asghar v State PLD 2021 SC 600, "
                "Muhammad Akram v State 2009 SCMR 230, Ghulam Qadir v State PLD 2008 SC 433. "
                "If you do not know a citation, do not mention one."
            )},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(FIREWORKS_URL, json=body, headers=headers)
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]
        parsed = _parse_json(text)
        if parsed:
            return parsed
        print(f"⚠️  Fireworks returned unparseable JSON: {text[:200]}")
    except Exception as e:
        print(f"⚠️  Fireworks API failed: {e}")
    return {}


def _parse_json(raw: str) -> dict:
    s = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    a, b = s.find("{"), s.rfind("}")
    if a == -1 or b == -1:
        return {}
    chunk = s[a:b + 1]
    try:
        return json.loads(chunk)
    except json.JSONDecodeError:
        chunk = re.sub(r",\s*([}\]])", r"\1", chunk)
        try:
            return json.loads(chunk)
        except json.JSONDecodeError:
            return {}


# ============================================================
#  TTS
# ============================================================

def synthesize(text: str, voice_key: str) -> bytes:
    piper = get_piper(voice_key)
    if piper is None:
        return b""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(piper.config.sample_rate)
        for audio_bytes in piper.synthesize_stream_raw(text):
            wav.writeframes(audio_bytes)
    return buf.getvalue()


# ============================================================
#  Request models
# ============================================================

class OpponentReq(BaseModel):
    side: str
    round: int
    phase: str
    user_arg: str = ""
    transcript: str = ""
    appeal_mode: bool = False

class JudgeReq(BaseModel):
    side: str
    round: int
    phase: str
    user_arg: str = ""
    zara_text: str = ""
    transcript: str = ""
    repeated: bool = False
    temperament: int = 0
    appeal_mode: bool = False
    judge_personality: str = "neutral"

class WitnessReq(BaseModel):
    side: str
    question: str = ""
    history: str = ""
    witness_id: str = "pw4_forensic"
    intro: bool = False

class ObjectionReq(BaseModel):
    side: str
    user_arg: str
    phase: str = "substantive"
    transcript: str = ""

class VerdictReq(BaseModel):
    side: str
    transcript: str
    burden_of_proof: str = "beyond reasonable doubt"
    appeal_mode: bool = False

class ScorecardReq(BaseModel):
    side: str
    transcript: str

class CoachReq(BaseModel):
    side: str
    transcript: str

class GenerateCaseReq(BaseModel):
    case_type: str = "criminal"
    difficulty: str = "intermediate"
    extra_notes: str = ""

class EvidenceAnalystReq(BaseModel):
    document_text: str
    doc_type: str = "FIR"

class TranscriptReq(BaseModel):
    raw_transcript: str
    case_title: str = "State vs. Ahmed Khan"
    side: str = "defense"

class TTSReq(BaseModel):
    text: str
    voice: str = "judge"


# ============================================================
#  API routes
# ============================================================

@app.post("/agent/opponent")
async def agent_opponent(req: OpponentReq):
    if req.appeal_mode:
        prompt = appeal_opponent_prompt(req.side, req.round, req.phase, req.user_arg, req.transcript)
    else:
        prompt = opponent_prompt(req.side, req.round, req.phase, req.user_arg, req.transcript)
    prompt = rag.enrich_opponent(prompt, req.user_arg)
    result = await llm(prompt)
    if not result.get("text"):
        result = {"text": "My Lord, I maintain my submission.", "expr": "neutral", "score": "Moderate"}
    return result


@app.post("/agent/judge")
async def agent_judge(req: JudgeReq):
    personality = req.judge_personality or "neutral"
    if req.appeal_mode:
        prompt = appeal_judge_prompt(req.side, req.round, req.phase, req.user_arg, req.zara_text, req.transcript, req.temperament, personality)
    else:
        prompt = judge_prompt(req.side, req.round, req.phase, req.user_arg, req.zara_text, req.transcript, req.repeated, req.temperament, personality)
    prompt = rag.enrich_judge(prompt, req.user_arg, req.zara_text)
    result = await llm(prompt)
    if not result.get("text"):
        result = {"text": "The Court notes the submission. Proceed.", "expr": "neutral"}
    return result


@app.post("/agent/witness")
async def agent_witness(req: WitnessReq):
    prompt = witness_prompt(req.side, req.question, req.history, req.witness_id, req.intro)
    prompt = rag.enrich_witness(prompt, req.question)
    result = await llm(prompt)
    if not result.get("text"):
        result = {"text": "I can only testify to what I personally observed, counsel.", "expr": "neutral", "conceded": False, "references_prior": False}
    # Add witness metadata to the response
    w = WITNESS_REGISTRY.get(req.witness_id, WITNESS_REGISTRY["pw4_forensic"])
    result["witness_name"] = w["name"]
    result["witness_role"] = w["designation"]
    result["witness_personality"] = w["personality"]
    return result


@app.post("/agent/objection")
async def agent_objection(req: ObjectionReq):
    prompt = objection_prompt(req.side, req.user_arg, req.phase, req.transcript)
    prompt = rag.enrich_objection(prompt, req.user_arg)
    result = await llm(prompt)
    if not result.get("objects"):
        result = {"objects": False, "type": "none", "text": "", "text_ur": "", "judge_ruling": "none", "judge_text": ""}
    return result


@app.post("/agent/verdict")
async def agent_verdict(req: VerdictReq):
    if req.appeal_mode:
        prompt = appeal_verdict_prompt(req.side, req.transcript)
        prompt = rag.enrich_verdict(prompt, req.transcript)
        result = await llm(prompt)
        if not result.get("text"):
            result = {"outcome": "dismissed", "text": "The appeal is dismissed. The Sessions Court committed no error of law.", "text_ur": ""}
    else:
        prompt = verdict_prompt(req.side, req.transcript, req.burden_of_proof)
        prompt = rag.enrich_verdict(prompt, req.transcript)
        result = await llm(prompt)
        if not result.get("text"):
            result = {"outcome": "acquittal" if req.side == "defense" else "conviction",
                      "text": "The Court finds the chain of circumstantial evidence incomplete. This Court is adjourned.",
                      "text_ur": ""}
    return result


@app.post("/agent/scorecard")
async def agent_scorecard(req: ScorecardReq):
    prompt = scorecard_prompt(req.side, req.transcript)
    result = await llm(prompt)
    for k in ("legal", "precedent", "persuasion", "procedure"):
        if k not in result or not isinstance(result[k], dict):
            result[k] = {"score": 5, "note": "No detailed feedback available."}
    result.setdefault("total", sum(result[k]["score"] for k in ("legal", "precedent", "persuasion", "procedure")))
    result.setdefault("grade", "B")
    result.setdefault("overall", "You may appear before this Court again.")
    result.setdefault("zara", "Well argued, learned friend. See you in court.")
    return result


@app.post("/agent/coach")
async def agent_coach(req: CoachReq):
    """Detailed post-trial coaching report — more granular than scorecard."""
    prompt = trial_coach_prompt(req.side, req.transcript)
    result = await llm(prompt, max_tokens=800)
    result.setdefault("strengths", ["You attempted the case."])
    result.setdefault("weaknesses", ["More specific citations needed."])
    result.setdefault("missed_opportunities", ["Review the CDR chain of custody."])
    result.setdefault("precedent_advice", "Study Naveed Asghar v. State PLD 2021 SC 600.")
    result.setdefault("witness_technique", "Practice more targeted cross-examination.")
    result.setdefault("closing_advice", "Structure your closing in three clear propositions.")
    result.setdefault("overall_grade", "B")
    result.setdefault("next_steps", "Moot the witness cross-examination. Practice EX-4 chain-of-custody argument.")
    return result


@app.post("/agent/generate_case")
async def agent_generate_case(req: GenerateCaseReq):
    """Generate a complete new practice case."""
    prompt = generate_case_prompt(req.case_type, req.difficulty, req.extra_notes)
    result = await llm(prompt, temperature=0.85, max_tokens=1200)
    result.setdefault("title", "Generated Case")
    result.setdefault("category", req.case_type)
    result.setdefault("difficulty", req.difficulty)
    return result


@app.post("/agent/analyze_evidence")
async def agent_analyze_evidence(req: EvidenceAnalystReq):
    """Analyse a legal document — extract facts, contradictions, missing evidence."""
    prompt = evidence_analyst_prompt(req.document_text, req.doc_type)
    result = await llm(prompt, max_tokens=900)
    result.setdefault("facts_extracted", [])
    result.setdefault("contradictions_or_gaps", [])
    result.setdefault("missing_evidence", [])
    result.setdefault("admissibility_issues", [])
    result.setdefault("overall_strength", "Moderate")
    result.setdefault("analyst_note", "Analysis complete.")
    return result


@app.post("/agent/transcript")
async def agent_transcript(req: TranscriptReq):
    """Format raw trial log as a formal court transcript."""
    prompt = transcript_format_prompt(req.raw_transcript, req.case_title, req.side)
    result = await llm(prompt, max_tokens=1000)
    result.setdefault("formatted_transcript", req.raw_transcript)
    result.setdefault("summary", "Trial concluded.")
    return result


@app.get("/witnesses")
async def list_witnesses():
    """Return the witness registry for the current case (metadata only)."""
    return {
        wid: {
            "name": w["name"],
            "designation": w["designation"],
            "personality": w["personality"],
        }
        for wid, w in WITNESS_REGISTRY.items()
    }


@app.post("/voice/stt")
async def voice_stt(audio: UploadFile = File(...)):
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    content = await audio.read()
    tmp.write(content)
    tmp.flush()
    model = get_whisper()
    segments, _ = model.transcribe(tmp.name, language="en")
    text = " ".join(seg.text for seg in segments).strip()
    tmp.close()
    Path(tmp.name).unlink(missing_ok=True)
    return {"text": text}


@app.post("/voice/tts")
async def voice_tts(req: TTSReq):
    audio = synthesize(req.text, req.voice)
    if not audio:
        return JSONResponse(
            status_code=503,
            content={
                "available": False,
                "message": "Piper voice model not installed — place .onnx files in backend/voices/",
            },
        )
    return Response(content=audio, media_type="audio/wav")


@app.get("/health")
async def health():
    tts_available = any(Path(p).exists() for p in PIPER_VOICES.values())
    return {
        "status": "ok",
        "model": FIREWORKS_MODEL,
        "tts_available": tts_available,
        "witnesses": list(WITNESS_REGISTRY.keys()),
    }


# ============================================================
#  Document ingestion & RAG pipeline endpoints
# ============================================================

@app.post("/ingest/document")
async def ingest_document(
    file: UploadFile = File(...),
    case_id: str = Form("c1"),
    doc_type: str = Form(""),
    collection: str = Form("evidence"),
):
    """Upload and ingest a document (PDF or text) through the full pipeline."""
    content = await file.read()
    result = pipeline.ingest_bytes(content, file.filename, case_id, doc_type, collection)
    return result


@app.post("/ingest/text")
async def ingest_text(
    text: str = Form(...),
    case_id: str = Form("c1"),
    doc_type: str = Form(""),
    collection: str = Form("evidence"),
):
    """Ingest raw text through the pipeline."""
    result = pipeline.ingest_text(text, case_id, doc_type, "pasted_text", collection)
    return result


@app.post("/ingest/seed")
async def seed_data():
    """Seed Case 1 into SQLite and the vector store."""
    db.seed_case1()
    seed_result = pipeline.seed_case1_exhibits()
    return {"status": "seeded", **seed_result}


@app.get("/pipeline/stats")
async def pipeline_stats():
    """Return vector store collection counts and document counts."""
    vector_stats = vs.collection_stats()
    docs = db.get_documents_for_case("c1")
    return {
        "vector_collections": vector_stats,
        "ingested_documents": len(docs),
    }


@app.get("/rag/search")
async def rag_search(query: str, case_id: str = "c1", top_k: int = 5):
    """Test RAG retrieval — search across all collections."""
    results = vs.search_all(query, case_id, top_k)
    return results
