import json
import time
from datetime import datetime
from pathlib import Path

from google import genai
from google.genai.errors import ServerError

import soundboard


# ====================================================================================================
#  Handles all interactions with clankers
# ====================================================================================================


GEMINI_API_KEYS = [
    "AQ.Ab8RN6LqLmS6xNXSc1pgR18RwqNTQkMzc_VTmYsKH7h71fM5_Q",
    "AQ.Ab8RN6LMkJMfmNLR2l_Xb64CgPa39LgXitvV97T_0lADSToW7w",
    "AQ.Ab8RN6LtO_cHy8AoLZrXf-EexBGHoeIquhYnGjPjGkQeqPp3xQ"
]

INDEX_FILE = Path("scripts/agent_api_indexer.json")

MINOR_INDEXER = "minor_api_index"
MAJOR_INDEXER = "major_api_index"

MINOR_MODEL = "gemini-3.1-flash-lite"
MAJOR_MODEL = "gemini-3.5-flash"


# Helper methods for rotating API keys

def load_indexes():
	try:
		return json.loads(INDEX_FILE.read_text())
	except (FileNotFoundError, json.JSONDecodeError):
		return {
			MINOR_INDEXER: 0,
			MAJOR_INDEXER: 0,
		}

def save_indexes(indexes):
	INDEX_FILE.write_text(json.dumps(indexes))

def get_next_api_key(indexer):
	indexes = load_indexes()

	curr_index = indexes.get(indexer, 0)
	api_key = GEMINI_API_KEYS[curr_index]
	indexes[indexer] = (curr_index + 1) % len(GEMINI_API_KEYS)

	save_indexes(indexes)
	return api_key


# The main juice

def process_request(prompt, model, indexer):
	print(f"SENDING REQUEST TO {model}")

	start_time = datetime.now()
	retry_timer = 30;


	# Trying until it responds
	while True:
		try:
			gemini_client = genai.Client(api_key=get_next_api_key(indexer))
			ai_response = gemini_client.models.generate_content(
				model=model,
				contents=prompt
			)

			break  # Indicates success

		except ServerError as e:
			print(f"AI NOT RESPONDING, RETRYING IN {retry_timer} SECONDS...")
			print(e)
			soundboard.whenClankerFails()

			time.sleep(retry_timer)
			retry_timer *= 2;


	elapsed = datetime.now() - start_time
	print(f"AI RESPONSE RECEIVED, TOOK {elapsed.total_seconds():.2f} SECONDS")

	return ai_response.text

def process_minor_request(prompt):
	return process_request(prompt, MINOR_MODEL, MINOR_INDEXER)

def process_major_request(prompt):
	return process_request(prompt, MAJOR_MODEL, MAJOR_INDEXER)