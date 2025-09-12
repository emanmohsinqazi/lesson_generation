import os
import json
from openai import OpenAI
from dotenv import load_dotenv

# Load API key
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Folder containing PDF files
PDF_FOLDER_PATH = r"G:\fyp relevant\work\New folder\ai-lesson-generation\data\Professional Dev Resources PDFs"
OUTPUT_JSON_PATH = "pdf_descriptions_output.json"

# Prompt that works for you
detailed_prompt = (
    "You are an expert visual content analyzer. Read the entire PDF thoroughly and extract every piece of visible information. "
    "This includes all written text, image captions, diagram descriptions, and visual elements like arrows, shapes, layout, and spatial structure. "
    "Pay special attention to any colors used, and describe what they represent or how they are used to convey meaning. "
    "If the PDF contains diagrams, posters, timelines, or infographics, explain their purpose, structure, and the message they are trying to convey. "
    "Include full descriptions of how visual and textual elements are combined — don't summarize or skip details. "
    "Output everything in a structured, readable way, maintaining the original flow and sectioning of the PDF as much as possible."
)

results = []

# Process each PDF in the folder
for filename in os.listdir(PDF_FOLDER_PATH):
    if filename.lower().endswith(".pdf"):
        file_path = os.path.join(PDF_FOLDER_PATH, filename)
        print(f"\n Processing: {filename}")

        try:
            # Upload the PDF file
            uploaded_file = client.files.create(
                file=open(file_path, "rb"),
                purpose="user_data"
            )

            # Create the response using the uploaded file
            response = client.responses.create(
                model="gpt-5",
                input=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "input_file", "file_id": uploaded_file.id},
                            {"type": "input_text", "text": detailed_prompt}
                        ]
                    }
                ]
            )

            # Extract text from response
            full_text = ""
            for output in response.output:
                if hasattr(output, "text"):
                    full_text += output.text + "\n"
                elif hasattr(output, "type") and output.type == "text":
                    full_text += output.content + "\n"
                else:
                    full_text += str(output) + "\n"

            # Save result
            results.append({
                "filename": filename,
                "description": full_text.strip()
            })

        except Exception as e:
            print(f"Error processing {filename}: {str(e)}")
            results.append({
                "filename": filename,
                "description": f"Error: {str(e)}"
            })

# Save all outputs to a JSON file
with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

print(f"\nAll done. Results saved to: {OUTPUT_JSON_PATH}")
