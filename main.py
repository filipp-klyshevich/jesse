from pathlib import Path
from google import genai
from google.genai.errors import ServerError
from datetime import datetime
import json
import subprocess
import re
import shutil
import time



# ====================================================================================================
#  FILE SETUP
# ====================================================================================================



# Preparing paths, files and keys
GEMINI_API_KEYS = [
    "AQ.Ab8RN6LqLmS6xNXSc1pgR18RwqNTQkMzc_VTmYsKH7h71fM5_Q",
    "AQ.Ab8RN6LMkJMfmNLR2l_Xb64CgPa39LgXitvV97T_0lADSToW7w",
    "AQ.Ab8RN6LtO_cHy8AoLZrXf-EexBGHoeIquhYnGjPjGkQeqPp3xQ"
]
INDEX_FILE = Path("prompt_api_index.json")

CV_TEMPLATE_FILE = "cv_template.tex"
COVER_TEMPLATE_FILE = "cover_template.tex"

OUTPUT_DIR = Path(".OUTPUT")
CV_FILE_NAME = "Filipp Klyshevich CV"
COVER_FILE_NAME = "Filipp Klyshevich cover"

CV_OUTPUT_TEX = OUTPUT_DIR / (CV_FILE_NAME + ".tex")
CV_OUTPUT_PDF = OUTPUT_DIR / (CV_FILE_NAME + ".pdf")
COVER_OUTPUT_TEX = OUTPUT_DIR / (COVER_FILE_NAME + ".tex")
COVER_OUTPUT_PDF = OUTPUT_DIR / (COVER_FILE_NAME + ".pdf")

# Cleaning up existing files
CV_OUTPUT_TEX.unlink(missing_ok=True)
CV_OUTPUT_PDF.unlink(missing_ok=True)
COVER_OUTPUT_TEX.unlink(missing_ok=True)
COVER_OUTPUT_PDF.unlink(missing_ok=True)

# To record sent applications
PAST_DIR = Path(".PAST APPLICATIONS")
PAST_DIR.mkdir(exist_ok=True)



# ====================================================================================================
#  HELPER FUNCTIONS
# ====================================================================================================



# Date formatting
def ordinal(n: int) -> str:
    if 11 <= (n % 100) <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"

def replace_curr_date(text: str) -> str:
    now = datetime.now()
    date_str = f"{now.strftime('%B')} {ordinal(now.day)}, {now.year}"
    return text.replace("CURR-DATE-L14", date_str)


# Rotating API keys
def get_next_api_key():
    # Read or default
    try:
        index = json.loads(INDEX_FILE.read_text())["api_index"]
    except (FileNotFoundError, KeyError, json.JSONDecodeError):
        index = 0

    api_key = GEMINI_API_KEYS[index]
    next_index = (index + 1) % len(GEMINI_API_KEYS)

    # Write new index
    INDEX_FILE.write_text(json.dumps({"api_index": next_index}))

    return api_key


# File name sanitization
def safe_file_name(text: str) -> str:
    return "".join(c for c in text if c not in r'\/:*?"<>|').strip()



# ====================================================================================================
#  AI GENERATION
# ====================================================================================================



# Formulating the prompt
prompt_instructions = Path("prompt_instructions.txt").read_text(encoding="utf-8")
candidate_profile = Path("prompt_my_profile.txt").read_text(encoding="utf-8")
role_desc = Path("prompt_role_desc.txt").read_text(encoding="utf-8")

prompt = "\n\n".join([prompt_instructions, candidate_profile, role_desc])


# Generating the response
print("SENDING REQUEST TO AI AGENT")
start_time = datetime.now()
retry_timer = 15;

while True:
    try:
        gemini_client = genai.Client(api_key=get_next_api_key())
        ai_response = gemini_client.models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt
        )

        break  # Indicates success

    except ServerError as e:
        print(f"SERVER NOT RESPONDING, RETRYING IN {retry_timer} SECONDS...")
        time.sleep(retry_timer)
        retry_timer *= 2;
        continue

        raise


if (ai_response.text == "NOT ELIGIBLE"):
    print("Candidate not eligible for the position")
    quit()

elapsed = datetime.now() - start_time
print(f"AI RESPONSE RECEIVED, TOOK {elapsed.total_seconds():.2f} SECONDS")



# ====================================================================================================
#  SANITIZING & ARGS SUBSTITUTION
# ====================================================================================================



# Sanitizing text
ai_response = ai_response.text
ai_response = ai_response.replace('\\n', '') # removing broken new lines
ai_response = re.sub(r'\s*\\par\s*', r' \\par ', ai_response) # surrounds \par with spaces
ai_response = re.sub(r'(?<!\\\\)&', r'\\&', ai_response) # turns & into \&
ai_response = re.sub(r'(?<!\\)\\(?!\\)', r'\\\\', ai_response) # turns \ into \\


# Creating json
args_dictionary = json.loads(ai_response)

# Loading tex templates
cv_template = Path(CV_TEMPLATE_FILE).read_text(encoding="utf-8")
cover_template = Path(COVER_TEMPLATE_FILE).read_text(encoding="utf-8")


# Subst. CV args
cv_result_text = cv_template

for key, value in args_dictionary.items():
    cv_result_text = cv_result_text.replace(key, value)

# Subst. cover args
cover_result_text = cover_template

for key, value in args_dictionary.items():
    cover_result_text = cover_result_text.replace(key, value)

cover_result_text = replace_curr_date(cover_result_text)



# ====================================================================================================
#  COMPILING PDF FILES
# ====================================================================================================



# Output folder
OUTPUT_DIR.mkdir(exist_ok=True)


# CV files
CV_OUTPUT_TEX.write_text(cv_result_text, encoding="utf-8")
print("COMPILING CV PDF FILE")

try:
    subprocess.run(
        [
            "xelatex",
            "-interaction=nonstopmode",
            "-output-directory",
            str(OUTPUT_DIR),
            str(CV_OUTPUT_TEX)
        ],
        check=True
    )

    print(f"CV PDF generated successfully: {CV_OUTPUT_PDF}")

except subprocess.CalledProcessError:
    print("LaTeX compilation failed.")

print("CV COMPILATION DONE")


# Cover files
COVER_OUTPUT_TEX.write_text(cover_result_text, encoding="utf-8")
print("COMPILING COVER PDF FILE")

try:
    subprocess.run(
        [
            "xelatex",
            "-interaction=nonstopmode",
            "-output-directory",
            str(OUTPUT_DIR),
            str(COVER_OUTPUT_TEX)
        ],
        check=True
    )

    print(f"Cover PDF generated successfully: {COVER_OUTPUT_PDF}")

except subprocess.CalledProcessError:
    print("LaTeX compilation failed.")

print("COVER COMPILATION DONE")



# ====================================================================================================
#  CLEANING UP & RECORDING
# ====================================================================================================



# Cleaning up aux files
(OUTPUT_DIR / (CV_FILE_NAME + ".aux")).unlink(missing_ok=True)
(OUTPUT_DIR / (CV_FILE_NAME + ".out")).unlink(missing_ok=True)
(OUTPUT_DIR / (CV_FILE_NAME + ".log")).unlink(missing_ok=True)

(OUTPUT_DIR / (COVER_FILE_NAME + ".aux")).unlink(missing_ok=True)
(OUTPUT_DIR / (COVER_FILE_NAME + ".out")).unlink(missing_ok=True)
(OUTPUT_DIR / (COVER_FILE_NAME + ".log")).unlink(missing_ok=True)


# Creating a past record
record_folder = safe_file_name(f"{args_dictionary['COMPANY-NAME-L50']} - {args_dictionary['ACTUAL-ROLE-L50']}")
record_dir = PAST_DIR / record_folder
try:
    record_dir.mkdir(parents=True, exist_ok=False)

    shutil.copy2(CV_OUTPUT_PDF, record_dir)
    shutil.copy2(COVER_OUTPUT_PDF, record_dir)
    shutil.copy2("prompt_role_desc.txt", record_dir)

except FileExistsError:
    print(f"WARNING, FOLDER ALREADY EXISTS: {record_folder}; RECORD ABORTED")