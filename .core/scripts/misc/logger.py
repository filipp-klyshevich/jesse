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

class Logger:
	def __init__(self, session_id):
		self.session_id = session_id

		logs_folder = Path("logs")
		logs_folder.mkdir(parents=True, exist_ok=False)

		self.log_file = logs_folder / f"log-{session_id}"
		self.log_file.write_text(f"LOG {session_id}\n", encoding="utf-8")


	def write_log(self, text):
		self.log_file.write_text(f"\n{text}", encoding="utf-8")


	def plain(self, text):
		print(text)
		self.write_log(text)


	def major(self, text):
		self.plain(f"\n{Fore.YELLOW}{Style.BRIGHT}{text.upper()}{Style.RESET_ALL}")


	def success(self, text):
		self.plain(f"{Fore.GREEN}{Style.BRIGHT}{text}{Style.RESET_ALL}")


	def failure(self, text):
		self.plain(f"{Fore.RED}{Style.BRIGHT}{text}{Style.RESET_ALL}")


	def ai(self, text):
		self.plain(f"{Fore.CYAN}{Style.BRIGHT}{text}{Style.RESET_ALL}")


	def interruption(self, text):
		self.plain(f"{Fore.WHITE}{Back.RED}{Style.BRIGHT}{text.upper()}{Style.RESET_ALL}")


	def eyesore(self, text):
		self.plain(f"{Fore.YELLOW}{Back.MAGENTA}{Style.BRIGHT}{text.upper()}{Style.RESET_ALL}")
	

	def ask_input(self, text):
		uinput = input(f"{Fore.BLUE}{Style.BRIGHT}{text}{Style.RESET_ALL}")
		self.write_log(text + uinput)

		return uinput