from pathlib import Path
import subprocess


# ====================================================================================================
#  LaTeX PDF compiler
# ====================================================================================================


OUTPUT_DIR = Path(".OUTPUT")
ASSETS_DIR = Path("assets")


def compile_pdf(file_name, dir_path, template_name, args):
	# Loading the template
	TEMPLATE_FILE = ASSETS_DIR / (template_name + ".tex")
	plain_template = TEMPLATE_FILE.read_text(encoding="utf-8")

	# Args substitution
	subbed_template = plain_template
	for key, value in args.items():
		subbed_template = subbed_template.replace(key, value)

	# Ensuring the path exists
	dir_path.mkdir(exist_ok=True)


	# Generating the files
	OUTPUT_TEX_FILE = dir_path / (file_name + ".tex")
	OUTPUT_TEX_FILE.write_text(subbed_template, encoding="utf-8")

	print(f"NOW COMPILING...")

	try:
		subprocess.run(
			[
				"xelatex",
				"-interaction=nonstopmode",
				"-output-directory",
				str(dir_path),
				str(OUTPUT_TEX_FILE)
			],
			check=True,
			stdout=subprocess.DEVNULL
		)

	except subprocess.CalledProcessError:
		print("LATEX COMPILATION FAILED.")
		return

	print(f"FILE {file_name} SUCCESSFULLY COMPILED")

	# Cleaning up aux files
	(dir_path / (file_name + ".aux")).unlink(missing_ok=True)
	(dir_path / (file_name + ".out")).unlink(missing_ok=True)
	(dir_path / (file_name + ".log")).unlink(missing_ok=True)