import os
from pathlib import Path
import time

from google import genai
from google.genai.errors import ServerError

from misc.timemaster import curr_date_time


INDEX_FILE = Path(".core/scripts/ai/gemini_index")
GEMINI_KEYS_AMOUNT = 3
MODEL_NAME = "gemini-3.1-flash-lite"


TIMEOUT_EXCEPTIONS = (TimeoutError,)

try:
    import httpx
    TIMEOUT_EXCEPTIONS += (httpx.TimeoutException,)
except ImportError:
    pass

try:
    import httpx2
    TIMEOUT_EXCEPTIONS += (httpx2.TimeoutException,)
except ImportError:
    pass



# Each key gets 500 free daily requests, so we rotate multiple
def get_rotating_api_key():
    try:
        curr_index = int(INDEX_FILE.read_text().strip())
    except (FileNotFoundError, ValueError):
        curr_index = 0

    INDEX_FILE.write_text(str((curr_index + 1) % GEMINI_KEYS_AMOUNT))

    return os.getenv(f"GEMINI_API_KEY_{curr_index}")



def request(prompt, context, request_type, retries=3, retry_timer=5):
	context.logger.ai("Now requesting Gemini...")

	start_time = time.perf_counter()
	retry_count = 0

	while True:
		sent_timestamp = curr_date_time()
		req_time = time.perf_counter()
		input_tokens = 0

		try:
			with genai.Client(api_key=get_rotating_api_key(), http_options={"timeout": 15_000}) as gemini_client:
				gemini_chat = gemini_client.chats.create(model=MODEL_NAME)

				# Request should go through even if token counting fails
				try:
					input_tokens = gemini_client.models.count_tokens(model=MODEL_NAME, contents=prompt).total_tokens or 0
				except Exception as e:
					pass

				# Setting again right before the request
				sent_timestamp = curr_date_time()
				req_time = time.perf_counter()

				ai_response = context.stealthy.run_while_waiting(gemini_chat.send_message, prompt)

			break # Indicates success

		except Exception as e:
			retry_count += 1
			elapsed = time.perf_counter() - req_time
			is_timeout = isinstance(e, TIMEOUT_EXCEPTIONS) or (isinstance(e, ServerError) and e.code == 504)

			context.database.record_ai_request(
				request_type=request_type, timestamp=sent_timestamp, provider="Gemini", model=MODEL_NAME, thinking=False,
				input_tokens=input_tokens, output_tokens=0, thinking_tokens=0, cache_write_tokens=0, cache_read_tokens=0,
				duration=elapsed, status=("TIMEOUT" if is_timeout else "ERROR"), error_type=type(e).__name__
			)
			
			if retry_count <= retries:
				context.logger.interruption(f"Gemini failed with {type(e).__name__}, retrying in {retry_timer} seconds...")
				context.logger.write_log(e)
			else:
				context.logger.interruption(f"Gemini failed with {type(e).__name__} and couldn't complete request in time")
				context.logger.write_log(e)
				return None, None

			time.sleep(retry_timer)

	elapsed = time.perf_counter() - req_time


	# Gathering token stats
	if ai_response.usage_metadata is not None:
		usage = ai_response.usage_metadata

		input_tokens = usage.prompt_token_count
		output_tokens = usage.candidates_token_count or 0
		thinking_tokens = usage.thoughts_token_count or 0
		cache_read_tokens = usage.cached_content_token_count or 0
	else:
		output_tokens = 0
		thinking_tokens = 0
		cache_read_tokens = 0


	req_id = context.database.record_ai_request(
		request_type=request_type, timestamp=sent_timestamp, provider="Gemini", model=MODEL_NAME, thinking=(thinking_tokens > 0),
		input_tokens=input_tokens, output_tokens=output_tokens, thinking_tokens=thinking_tokens,
		cache_write_tokens=0, cache_read_tokens=cache_read_tokens,
		duration=elapsed, status="SUCCESS"
	)

	context.logger.ai(f"Gemini completed request after a total of {(time.perf_counter() - start_time):.2f} seconds")

	# Failsafe against truncated responses
	if ai_response.candidates and ai_response.candidates[0].finish_reason == "MAX_TOKENS":
		context.logger.interruption("Gemini response was truncated by the token limit")
		return None, req_id

	return ai_response.text, req_id