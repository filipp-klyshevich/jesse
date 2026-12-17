import time

import anthropic

from misc.timemaster import curr_date_time


CRITICAL_TOKEN_LIMIT = 5000

HAIKU_MODEL_NAME = "claude-haiku-5-5"
SONNET_MODEL_NAME = "claude-sonnet-5-5"

TIMEOUT_EXC = (TimeoutError, anthropic.APITimeoutError)



# Token counting:
# input_tokens: total user input (incl. tokens that will be read from cache)
# output_tokens: total model output, (excl. thinking)
# thinking_tokens: tokens generated during reasoning.
# cache_write_tokens: part of input tokens newly written to the cache.
# cache_read_tokens: part of input tokens retrieved from the cache.
#
# Total = input_tokens + output_tokens + thinking_tokens.
# Both cache tokens are included in input_tokens



def _request(prompt, system_prompt, exp_max_tokens, context, request_type, model, thinking_config, effort=None, retries=3, retry_timer=5):
	start_time = time.perf_counter()
	retry_count = 0

	request_params = {
		"model": model,
		"max_tokens": CRITICAL_TOKEN_LIMIT,
		"thinking": thinking_config,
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
				"content": prompt
			}
		]
	}

	if effort is not None:
		request_params["output_config"] = {"effort": effort}

	count_params = { key: value for key, value in request_params.items() if key != "max_tokens" }

	while True:
		sent_timestamp = curr_date_time()
		req_time = time.perf_counter()
		input_tokens = 0

		try:
			with anthropic.Anthropic(max_retries=0) as client:

				# Request should go through even if token counting fails
				try:
					input_tokens = client.messages.count_tokens(**count_params).input_tokens or 0
				except Exception:
					pass

				# Setting again right before the request
				sent_timestamp = curr_date_time()
				req_time = time.perf_counter()

				ai_response = context.stealthy.run_while_waiting(client.messages.create, **request_params)

			break  # Indicates success

		except Exception as e:
			retry_count += 1
			elapsed = time.perf_counter() - req_time

			is_timeout = isinstance(e, TIMEOUT_EXC) or (isinstance(e, anthropic.APIStatusError) and e.status_code in (408, 504))

			context.database.record_ai_request(
				request_type=request_type, timestamp=sent_timestamp, provider="Claude", model=model, thinking=False,
				input_tokens=input_tokens, output_tokens=0, thinking_tokens=0, cache_write_tokens=0, cache_read_tokens=0,
				duration=elapsed, status=("TIMEOUT" if is_timeout else "ERROR"), error_type=type(e).__name__
			)

			if retry_count <= retries:
				context.logger.interruption(f"Claude failed with {type(e).__name__}, retrying in {retry_timer} seconds...")
				context.logger.write_log(e)
			else:
				context.logger.interruption(f"Claude failed with {type(e).__name__} and couldn't complete the request after {retries} retries")
				context.logger.write_log(e)
				return None, None

			time.sleep(retry_timer)

	elapsed = time.perf_counter() - req_time
	total_elapsed = time.perf_counter() - start_time


	# Gathering token stats
	usage = ai_response.usage

	cache_write_tokens = usage.cache_creation_input_tokens or 0
	cache_read_tokens = usage.cache_read_input_tokens or 0
	input_tokens = usage.input_tokens + cache_write_tokens + cache_read_tokens

	output_details = getattr(usage, "output_tokens_details", None)
	thinking_tokens = getattr(output_details, "thinking_tokens", 0) or 0

	total_output_tokens = usage.output_tokens
	output_tokens = total_output_tokens - thinking_tokens


	req_id = context.database.record_ai_request(
		request_type=request_type, timestamp=sent_timestamp, provider="Claude", model=model, thinking=(thinking_tokens > 0),
		input_tokens=input_tokens, output_tokens=output_tokens, thinking_tokens=thinking_tokens,
		cache_write_tokens=cache_write_tokens, cache_read_tokens=cache_read_tokens,
		duration=elapsed, status="SUCCESS"
	)


	ai_thoughts = "\n".join(block.thinking for block in ai_response.content if block.type == "thinking").strip()
	full_response = "".join(block.text for block in ai_response.content if block.type == "text")
	full_response = full_response.strip().strip("`").strip()

	if thinking_tokens > 0:
		context.logger.ai(ai_thoughts)
		context.logger.ai(f"Claude completed request after a total of {total_elapsed:.2f} seconds, used {thinking_tokens} thinking tokens")
	else:
		context.logger.ai(f"Claude completed request after a total of {total_elapsed:.2f} seconds")

	if total_output_tokens > exp_max_tokens:
		context.logger.interruption(f"Warning: expected token limit was exceeded ({total_output_tokens} > {exp_max_tokens})")

	# Failsafe against truncated responses
	if ai_response.stop_reason == "max_tokens":
		context.logger.interruption("Claude response was truncated by the token limit")
		return None, req_id

	return full_response, req_id



def request_haiku(prompt, system_prompt, exp_max_tokens, context, request_type, retries=3, retry_timer=5):
	context.logger.ai(f"Now requesting Claude Haiku...")
	return _request(
		prompt=prompt, system_prompt=system_prompt, exp_max_tokens=exp_max_tokens,
		context=context, request_type=request_type, model=HAIKU_MODEL_NAME,
		thinking_config={ "type": "disabled" },
		retries=retries, retry_timer=retry_timer
	)



def request_sonnet(prompt, system_prompt, exp_max_tokens, context, request_type, should_think=False, effort="medium", retries=3, retry_timer=5):
	context.logger.ai(f"Now requesting Claude Sonnet...")

	if should_think:
		thinking_config = { "type": "adaptive", "display": "summarized" }
	else:
		thinking_config = { "type": "between_tools" }

	return _request(
		prompt=prompt, system_prompt=system_prompt, exp_max_tokens=exp_max_tokens,
		context=context, request_type=request_type, model=SONNET_MODEL_NAME,
		thinking_config=thinking_config, effort=effort if should_think else None,
		retries=retries, retry_timer=retry_timer
	)