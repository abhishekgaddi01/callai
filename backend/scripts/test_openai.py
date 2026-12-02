import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI, OpenAIError

# Load environment variables from backend/.env and fall back to root .env
backend_dir = Path(__file__).resolve().parents[1]
root_dir = backend_dir.parent
load_dotenv(backend_dir / ".env")
if not (os.getenv("OPENAI_API_KEY") or "").strip():
    load_dotenv(root_dir / ".env", override=True)

api_key = (os.getenv("OPENAI_API_KEY") or "").strip()
if not api_key:
    raise RuntimeError("OPENAI_API_KEY is not set in backend/.env or .env")

client = OpenAI(api_key=api_key)


def main() -> None:
    try:
        response = client.responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            input="Hello! Are you working?",
        )
        print(response.output_text)
    except OpenAIError as exc:
        print(f"OpenAI API error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
