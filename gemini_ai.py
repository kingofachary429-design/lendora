import google.generativeai as genai

API_KEY = "YOUR_GEMINI_API_KEY"

genai.configure(api_key=API_KEY)

model = genai.GenerativeModel("gemini-2.5-flash")


def ask_lendora(question):

    prompt = f"""
You are the AI assistant of LENDORA.

Answer professionally.

Question:
{question}
"""

    response = model.generate_content(prompt)

    return response.text