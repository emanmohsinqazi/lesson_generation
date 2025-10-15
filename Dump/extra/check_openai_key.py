"""
Test your OpenAI API key by sending a simple query and printing the response.
"""

from openai import OpenAI
import os
from dotenv import load_dotenv

def main():
    # Load environment variables
    load_dotenv()

    # Load key from .env or hardcode for testing (not recommended)
    api_key = os.getenv("OPENAI_API_KEY") or "sk-proj-your-key-here"

    if not api_key or not api_key.startswith("sk-"):
        print("❌ No valid API key found. Please set OPENAI_API_KEY in your .env file.")
        return

    # Initialize client
    client = OpenAI(api_key=api_key)

    print("🔑 Testing OpenAI API key...")
    try:
        # Send a test chat request
        completion = client.chat.completions.create(
            model="gpt-4.1-mini",  # lightweight model for quick testing
            messages=[
                {"role": "system", "content": "You are a creative storyteller."},
                {"role": "user", "content": "Write a one-sentence bedtime story about a unicorn who loves coding."}
            ]
        )

        # Display the response
        print("\n✅ API key works successfully!")
        print("📘 OpenAI Response:")
        print(completion.choices[0].message.content.strip())

    except Exception as e:
        print("\n❌ Failed to connect to OpenAI API.")
        print("Error details:", e)

if __name__ == "__main__":
    main()
