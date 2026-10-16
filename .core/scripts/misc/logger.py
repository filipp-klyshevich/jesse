from pathlib import Path

from colorama import Fore, Back, Style

"""
YELLOW - major events
GREEN - successful results
RED - failed results, abort operation
CYAN - AI-related output
BORDER RED - errors and interruptions
BORDER MAGENTA + YELLOW - temp debug
BLUE - user input request
"""

def print_major(text):
	print(f"\n{Fore.YELLOW}{Style.BRIGHT}{text.upper()}{Style.RESET_ALL}")

def print_success(text):
	print(f"{Fore.GREEN}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def print_failure(text):
	print(f"{Fore.RED}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def print_ai(text):
	print(f"{Fore.CYAN}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def print_interruption(text):
	print(f"{Fore.WHITE}{Back.RED}{Style.BRIGHT}{text.upper()}{Style.RESET_ALL}")

def print_eyesore(text):
	print(f"{Fore.YELLOW}{Back.MAGENTA}{Style.BRIGHT}{text.upper()}{Style.RESET_ALL}")

def ask_input(text):
	return input(f"{Fore.BLUE}{Style.BRIGHT}{text}{Style.RESET_ALL}")


class Logger:
	def __init__(self, session_id):
		self.session_id = session_id

		logs_folder = Path("logs")
		logs_folder.mkdir(parents=True, exist_ok=False)

		self.log_file = logs_folder / f"log-{session_id}"
		self.log_file.write_text(f"LOG {session_id}\n\n", encoding="utf-8")