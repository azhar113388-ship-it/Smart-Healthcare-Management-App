"""
GROQ API WALA HISSA (alag file).
Groq se related saara code sirf yahan hai.
"""
import groq

# Groq models waqt ke saath band ho sakte hain. Zaroorat ho to
# Streamlit Secrets mein GROQ_MODEL badal dein (code badalne ki zaroorat nahi).
DEFAULT_MODEL = "openai/gpt-oss-20b"

SYSTEM_PROMPT = (
    "You are a health information assistant inside a clinic management app. "
    "Give general, clear and safe health information. You are not a doctor: "
    "never state a definite diagnosis and never tell the user to start, stop or "
    "change a prescription medicine. If there are warning signs (chest pain, "
    "trouble breathing, stroke signs, heavy bleeding, fainting, thoughts of "
    "self-harm), tell the user first to get emergency help immediately. "
    "Keep answers short and well organised."
)


class AIError(Exception):
    """User ko dikhane layak error message."""


def ask_groq(api_key, messages, language="English", model=DEFAULT_MODEL):
    """messages: [{"role": "user" | "assistant", "content": "..."}]"""
    if not api_key:
        raise AIError("GROQ_API_KEY set nahi hai. README ka Secrets wala step dekhein.")

    system = f"{SYSTEM_PROMPT} Reply in {language}."
    options = {
        "model": model,
        "messages": [{"role": "system", "content": system}, *messages],
        "max_completion_tokens": 2000,
        "temperature": 0.3,
    }
    if model.startswith("openai/gpt-oss"):
        options["reasoning_effort"] = "low"
        options["include_reasoning"] = False

    try:
        client = groq.Groq(api_key=api_key, timeout=60)
        response = client.chat.completions.create(**options)
    except groq.AuthenticationError:
        raise AIError("Groq API key ghalat hai.")
    except groq.RateLimitError:
        raise AIError("Groq ki free limit poori ho gayi. Thori der baad try karein.")
    except groq.NotFoundError:
        raise AIError(f"Model '{model}' available nahi. Secrets mein GROQ_MODEL badlein.")
    except groq.APIConnectionError:
        raise AIError("Groq se connection nahi ho saka. Dobara try karein.")
    except groq.APIError as error:
        raise AIError(f"Groq error: {error.message}")

    answer = response.choices[0].message.content
    if not answer:
        raise AIError("AI ne khali jawab diya. Dobara try karein.")
    return answer


def patient_summary_prompt(age, gender, blood_group, allergies, records):
    """Naam, phone aur address jaan boojh kar Groq ko NAHI bheje jate."""
    lines = [f"Age: {age}, Gender: {gender}, Blood group: {blood_group or 'unknown'}",
             f"Allergies: {allergies or 'none recorded'}", "Recent visits:"]
    for r in records:
        lines.append(
            f"- {r['date']}: BP {r['systolic']}/{r['diastolic']}, HR {r['heart_rate']}, "
            f"Temp {r['temperature']} F, Sugar {r['sugar']} mg/dL, Weight {r['weight']} kg, "
            f"Diagnosis: {r['diagnosis'] or '-'}, Prescription: {r['prescription'] or '-'}"
        )
    lines.append("Summarise this history for a doctor and list points worth reviewing.")
    return "\n".join(lines)
