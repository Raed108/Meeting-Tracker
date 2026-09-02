import os
from google import genai
from dotenv import load_dotenv
load_dotenv()

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
response = client.models.generate_content(
    model="gemini-3.1-flash-lite",
    contents="Hello, world!",
    config={"temperature": 0.7}
)
print(response.text)