from pathlib import Path
from colorama import Fore, Back, Style
from misc.timemaster import curr_date_time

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
	def __init__(self):
		timestamp_code = curr_date_time(False).strftime("%Y%m%d%H%M%S")

		logs_folder = Path("logs")
		logs_folder.mkdir(parents=True, exist_ok=True)

		self.log_file = logs_folder / f"log-{timestamp_code}.txt"
		self.write_log(f"LOG {timestamp_code}")


	def write_log(self, text):
		with self.log_file.open("a", encoding="utf-8") as f:
			f.write(f"{text}\n")


	def plain(self, text):
		print(text)
		self.write_log(text)


	def major(self, text):
		print(f"\n{Fore.YELLOW}{Style.BRIGHT}{text.upper()}{Style.RESET_ALL}")
		self.write_log(f"\n{text.upper()}")


	def success(self, text):
		print(f"{Fore.GREEN}{Style.BRIGHT}{text}{Style.RESET_ALL}")
		self.write_log(text)


	def failure(self, text):
		print(f"{Fore.RED}{Style.BRIGHT}{text}{Style.RESET_ALL}")
		self.write_log(text)


	def ai(self, text):
		print(f"{Fore.CYAN}{Style.BRIGHT}{text}{Style.RESET_ALL}")
		self.write_log(text)


	def interruption(self, text):
		print(f"{Fore.WHITE}{Back.RED}{Style.BRIGHT}{text.upper()}{Style.RESET_ALL}")
		self.write_log(text.upper())


	def eyesore(self, text):
		print(f"{Fore.YELLOW}{Back.MAGENTA}{Style.BRIGHT}{text.upper()}{Style.RESET_ALL}")
		self.write_log(text.upper())
	

	def ask_input(self, text):
		uinput = input(f"{Fore.BLUE}{Style.BRIGHT}{text}{Style.RESET_ALL}")
		self.write_log(text + uinput)

		return uinput