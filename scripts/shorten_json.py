import os
import json
from openai import OpenAI
from typing import Optional, Dict, Any
from app.config import settings  # your settings.py containing openai_api_key

# Initialize OpenAI client
client = OpenAI(api_key=settings.openai_api_key)

# Paths
input_path = r"G:\fyp relevant\work\New folder\ai-lesson-generation\scripts\pdf_descriptions_output.json"
output_path = r"G:\fyp relevant\work\New folder\ai-lesson-generation\scripts\pdf_descriptions_short.json"

# Load the JSON
with open(input_path, "r", encoding="utf-8") as f:
    data = json.load(f)

def summarize_text(text: str) -> str:
    """
    Call OpenAI to summarize a long description into 2 lines.
    """
    prompt = (
        "You are an assistant that converts long PDF descriptions into a concise, clear 2-line description. "
        "Keep the key info but make it short and readable.\n\n"
        f"Original description:\n{text}\n\nShort description:"
    )
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5
    )
    short_desc = response.choices[0].message.content.strip()
    return short_desc

# Process each entry
for entry in data:
    original_desc = entry.get("description", "")
    if original_desc:
        short_desc = summarize_text(original_desc)
        entry["description"] = short_desc

# Save the new JSON
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"Shortened JSON saved to {output_path}")
