from colorama import Fore, Back, Style

"""
YELLOW - major events
GREEN - successful results
BLUE - unsuccessful results, abort operation
RED - errors and interruptions
CYAN - AI thinking
MAGENTA - user input request
"""

def print_major(text):
	print(f"{Fore.YELLOW}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def print_success(text):
	print(f"{Fore.GREEN}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def print_failure(text):
	print(f"{Fore.BLUE}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def print_interruption(text):
	print(f"{Fore.RED}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def print_thinking(text):
	print(f"{Fore.CYAN}{Style.BRIGHT}{text}{Style.RESET_ALL}")

def ask_input(text):
	return input(f"{Fore.MAGENTA}{Style.BRIGHT}{text}{Style.RESET_ALL}")