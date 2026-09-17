from datetime import datetime
import os
from pathlib import Path
import time

import anthropic

from misc.colorcoder import print_interruption, print_success, print_thinking


def request_haiku(prompt, system_prompt, max_tokens, retries=3):
	start_time = datetime.now()
	retry_count = 0

	while True:
		try:
			request_params = {
				"model": "claude-haiku-4-5",
				"max_tokens": max_tokens,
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
				print_interruption(f"Claude request failed with {type(e).__name__}, retrying in 10 seconds...")
			else:
				print_interruption(f"Claude couldn't complete the request after {retries} retries")
				return None

			time.sleep(10)

	elapsed = datetime.now() - start_time
	print_success(f"Claude completed request in {elapsed.total_seconds():.2f} seconds")

	full_response = "".join(block.text for block in ai_response.content if block.type == "text")
	full_response = full_response.strip().strip("`").strip()

	return full_response


def request_sonnet(prompt, system_prompt, max_tokens, should_think=False, effort="medium", retries=3):
	start_time = datetime.now()
	retry_count = 0

	while True:
		try:
			request_params = {
				"model": "claude-sonnet-5",
				"max_tokens": max_tokens,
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
				request_params["thinking"] = { "type": "disabled" }

			client = anthropic.Anthropic()
			ai_response = client.messages.create(**request_params)

			break  # Indicates success

		except Exception as e:
			retry_count += 1

			if retry_count <= retries:
				print_interruption(f"Claude request failed with {type(e).__name__}, retrying in 10 seconds...")
			else:
				print_interruption(f"Claude couldn't complete request after {retries} retries")
				return None

			time.sleep(10)

	elapsed = datetime.now() - start_time

	if should_think:
		thinking_tokens = ai_response.usage.output_tokens_details.thinking_tokens

		if thinking_tokens > 0:
			ai_thoughts = "\n".join(block.thinking for block in ai_response.content if block.type == "thinking").strip()
			print_thinking(ai_thoughts)

		print_success(f"Claude completed request in {elapsed.total_seconds():.2f} seconds, used {thinking_tokens} thinking tokens")
	else:
		print_success(f"Claude completed request in {elapsed.total_seconds():.2f} seconds")

	full_response = "".join(block.text for block in ai_response.content if block.type == "text")
	full_response = full_response.strip().strip("`").strip()

	return full_response