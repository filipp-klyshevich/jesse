from colorama import Fore, Back, Style

"""
YELLOW - major events
GREEN - successful results
RED - failed results, abort operation
BORDER RED - errors and interruptions
BLUE - user input request
CYAN - AI-related output
"""

def print_major(text):
	print(f"\n{Fore.YELLOW}{Style.BRIGHT}{text.upper()}{Style.RESET_ALL}")

def print_success(text):
	print(f"{Fore.GREEN}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def print_failure(text):
	print(f"{Fore.RED}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def print_interruption(text):
	print(f"{Fore.WHITE}{Back.RED}{Style.BRIGHT}{text.upper()}{Style.RESET_ALL}")

def print_ai(text):
	print(f"{Fore.CYAN}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def ask_input(text):
	return input(f"{Fore.BLUE}{Style.BRIGHT}{text}{Style.RESET_ALL}")