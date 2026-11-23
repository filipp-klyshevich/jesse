from datetime import datetime
import os
from pathlib import Path
import time

from google import genai
from google.genai.errors import ServerError


INDEX_FILE = Path(".core/scripts/ai/gemini_index")
GEMINI_KEYS_AMOUNT = 3


# Each key gets 500 free daily requests, so we rotate multiple
def get_rotating_api_key():
    try:
        curr_index = int(INDEX_FILE.read_text().strip())
    except (FileNotFoundError, ValueError):
        curr_index = 0

    INDEX_FILE.write_text(str((curr_index + 1) % GEMINI_KEYS_AMOUNT))

    return os.getenv(f"GEMINI_API_KEY_{curr_index}")


def request(prompt, logger, retries=3, retry_timer=5):
	logger.ai("Now requesting Gemini...")

	start_time = datetime.now()
	retry_count = 0

	while True:
		try:
			gemini_client = genai.Client(api_key=get_rotating_api_key(), http_options={"timeout": 20_000})
			gemini_chat = gemini_client.chats.create(
				model="gemini-3.1-flash-lite"
			)

			ai_response = gemini_chat.send_message(prompt)

			break # Indicates success

		except Exception as e:
			retry_count += 1

			if retry_count <= retries:
				logger.interruption(f"Gemini failed with {type(e).__name__}, retrying in {retry_timer} seconds...")
				logger.write_log(e)
			else:
				logger.interruption(f"Gemini failed with {type(e).__name__} and couldn't complete request after {retries} retries")
				logger.write_log(e)
				return None, True

			time.sleep(retry_timer)

	elapsed = datetime.now() - start_time
	logger.ai(f"Gemini completed request in {elapsed.total_seconds():.2f} seconds")

	return ai_response.text, False