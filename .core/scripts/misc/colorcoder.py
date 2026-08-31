from colorama import Fore, Back, Style

"""
MAGENTA - major events
GREEN - successful results
YELLOW - unsuccessful results, abort operation
RED - errors and interruptions
BLUE - AI thinking
CYAN - user input request
"""

def print_major(text):
	print(f"{Fore.MAGENTA}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def print_success(text):
	print(f"{Fore.GREEN}{text}{Style.RESET_ALL}")

def print_failure(text):
	print(f"{Fore.YELLOW}{text}{Style.RESET_ALL}")

def print_interruption(text):
	print(f"{Fore.RED}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def print_thinking(text):
	print(f"{Fore.BLUE}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def ask_input(text):
	return input(f"{Fore.CYAN}{Style.BRIGHT}{text}{Style.RESET_ALL}")