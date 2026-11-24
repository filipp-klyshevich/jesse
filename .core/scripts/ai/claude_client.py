from datetime import datetime
import os
from pathlib import Path
import time

import anthropic


CRITICAL_TOKEN_LIMIT = 5000


def request_haiku(prompt, system_prompt, expected_max_tokens, logger, retries=3, retry_timer=5):
	logger.ai("Now requesting Claude Haiku...")

	start_time = datetime.now()
	retry_count = 0

	while True:
		try:
			request_params = {
				"model": "claude-haiku-5-5",
				"max_tokens": CRITICAL_TOKEN_LIMIT,
				"thinking": { "type": "disabled" },
				"system": [
					{
						"type": "text",
						"text": system_prompt,
						"cache_control": {
							"type": "ephemeral"
						}
					}
				],
				"messages": [
					{
						"role": "user",
						"content": prompt,
					}
				]
			}

			client = anthropic.Anthropic()
			ai_response = client.messages.create(**request_params)

			break  # Indicates success

		except Exception as e:
			retry_count += 1

			if retry_count <= retries:
				logger.interruption(f"Claude failed with {type(e).__name__}, retrying in {retry_timer} seconds...")
				logger.write_log(e)
			else:
				logger.interruption(f"Claude failed with {type(e).__name__} and couldn't complete the request after {retries} retries")
				logger.write_log(e)
				return None

			time.sleep(retry_timer)

	elapsed = datetime.now() - start_time
	full_response = "".join(block.text for block in ai_response.content if block.type == "text")
	full_response = full_response.strip().strip("`").strip()

	logger.ai(f"Claude completed request in {elapsed.total_seconds():.2f} seconds")

	if ai_response.usage.output_tokens > expected_max_tokens:
		logger.interruption(f"Warning: expected token limit was exceeded ({ai_response.usage.output_tokens} > {expected_max_tokens})")

	return full_response


def request_sonnet(prompt, system_prompt, expected_max_tokens, logger, should_think=False, effort="medium", retries=3, retry_timer=5):
	logger.ai("Now requesting Claude Sonnet...")

	start_time = datetime.now()
	retry_count = 0

	while True:
		try:
			request_params = {
				"model": "claude-sonnet-5-5",
				"max_tokens": CRITICAL_TOKEN_LIMIT,
				"system": [
					{
						"type": "text",
						"text": system_prompt,
						"cache_control": {
							"type": "ephemeral"
						}
					}
				],
				"messages": [
					{
						"role": "user",
						"content": prompt,
					}
				]
			}

			if should_think:
				request_params["thinking"] = { "type": "adaptive", "display": "summarized" }
				request_params["output_config"] = { "effort": effort }
			else:
				request_params["thinking"] = { "type": "between_tools" }

			client = anthropic.Anthropic()
			ai_response = client.messages.create(**request_params)

			break  # Indicates success

		except Exception as e:
			retry_count += 1

			if retry_count <= retries:
				logger.interruption(f"Claude failed with {type(e).__name__}, retrying in {retry_timer} seconds...")
				logger.write_log(e)
			else:
				logger.interruption(f"Claude failed with {type(e).__name__} and couldn't complete the request after {retries} retries")
				logger.write_log(e)
				return None

			time.sleep(retry_timer)

	elapsed = datetime.now() - start_time
	ttokens = ai_response.usage.output_tokens_details.thinking_tokens if should_think else 0

	ai_thoughts = "\n".join(block.thinking for block in ai_response.content if block.type == "thinking").strip()
	full_response = "".join(block.text for block in ai_response.content if block.type == "text")
	full_response = full_response.strip().strip("`").strip()

	if ttokens > 0:
		logger.ai(ai_thoughts)
		logger.ai(f"Claude completed request in {elapsed.total_seconds():.2f} seconds, used {ttokens} thinking tokens")
	else:
		logger.ai(f"Claude completed request in {elapsed.total_seconds():.2f} seconds")
		
	if ai_response.usage.output_tokens + ttokens > expected_max_tokens:
		logger.interruption(f"Warning: expected token limit was exceeded ({ai_response.usage.output_tokens + ttokens} > {expected_max_tokens})")
	
	return full_response