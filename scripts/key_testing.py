from openai import OpenAI
from openai._exceptions import (
    AuthenticationError,
    RateLimitError,
    APIConnectionError,
    PermissionDeniedError,
    BadRequestError,
    OpenAIError
)

def test_openai_key(api_key):
    client = OpenAI(api_key=api_key)
    try:
        
        models = client.models.list()
        model_ids = [model.id for model in models.data]
        print("OpenAI API key is valid.")
        print(f"Available models: {', '.join(model_ids[:5])} ...")
        return True

    except AuthenticationError as e:
        print("Invalid API key. Authentication failed.")
        print(f"Details: {e}")

    except PermissionDeniedError as e:
        print("Permission denied. The API key might not have the required access.")
        print(f"Details: {e}")

    except RateLimitError as e:
        print("Rate limit exceeded. Too many requests in a short time.")
        print(f"Details: {e}")

    except APIConnectionError as e:
        print(" Network error or timeout while connecting to OpenAI.")
        print(f"Details: {e}")

    except BadRequestError as e:
        print(" Bad request. Possibly malformed input.")
        print(f"Details: {e}")

    except OpenAIError as e:
        print("General OpenAI error occurred.")
        print(f"Details: {e}")

    except Exception as e:
        print(" An unexpected error occurred.")
        print(f"Details: {type(e).__name__}: {e}")

    return False

def main():
    print("OpenAI API Key Validator\n")
    while True:
        api_key = input(" Enter your OpenAI API key: ").strip()
        if not api_key:
            print("API key cannot be empty.\n")
            continue

        valid = test_openai_key(api_key)

        if valid:
            break
        else:
            choice = input(" Try again? (y/n): ").strip().lower()
            if choice != 'y':
                print(" Exiting")
                break
            print("\nRetry\n")

if __name__ == "__main__":
    main()
