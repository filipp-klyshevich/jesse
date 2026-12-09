# AI Job Search & Application Automation System "Jesse"

A Python-based, LLM-powered system that automates the job search process by independently discovering relevant vacancies and generating personalized, submission-ready CVs and cover letters.

The project focuses on a common, repetitive task associated with modern job hunting: finding suitable opportunities and preparing customized CVs and cover letters for each one. Rather than simply assisting candidates, this system completely automates the job discovery process, allowing the candidates to focus their time and energy on more important stages of job hunting.

## Results so far

| Metric | Result |
| --- | ---: |
| Job postings scraped | 6,000+ |
| Selected job postings | 500+ |
| Increase in productivity | ~4× |
| Human–AI agreement on job selection | >90% |
| Reduction in LLM costs (comp. to prototype) | 70% |
| Active internal users | 8 |

These results were achieved during internal testing with users representing different professional backgrounds, skillsets, and career objectives.

## Key features

- **Automated job discovery:** Identifies and processes job postings based on individual user preferences.
- **Multi-stage filtering:** Eliminates duplicate postings, detects reposts, and excludes unsuitable vacancies through strict algorithmic processing.
- **AI-powered job matching:** Evaluates vacancies against candidate experiences, qualifications, skills, and career preferences.
- **Skill and keyword extraction:** Identifies relevant keywords and terminology to improve application relevance and alignment with job descriptions.
- **Personalized application generation:** Produces tailored CVs and cover letters using the candidate's professional background and the job's requirements.
- **Multi-model LLM integration:** Allocates tasks across Claude Haiku, Claude Sonnet, and Gemini Flash according to their complexity and cost.
- **Automated PDF generation:** Converts structured JSON data into formatted LaTeX documents and organizes materials and job metadata into folders.
- **Logging and analytics:** Records job data, candidate statistics, AI usage, and performance metrics to support debugging and statistical analysis.
- **Reliability safeguards:** Uses validation, consistency checks, failure detection, and controlled generation strategies throughout the pipeline.

### Filtering and matching

The six-stage filtering system is designed to be as precise as possible, with the goal of enabling the bot to run autonomously with zero supervision. Algorithmic checks remove unsuitable or repeated postings without unnecessary AI calls, while batch processing improves efficiency. AI-based evaluation itself then considers the relationship between the job information and the candidate's professional background and preferences.

During internal testing, candidate-job matching achieved over 90% agreement with human assessments.

### LLM model routing and cost optimization

The system uses multiple LLMs rather than relying on a single model for every operation. Claude Haiku and Claude Sonnet support vacancy evaluation, skill extraction, and personalized application generation. Gemini Flash handles computing-light tasks that include a large amount of text processing, such as preliminary text optimization.

By implementing model routing, aggressive prompt optimization, caching, and algorithmic pre-screening, I was able to reduce LLM costs by 70% compared with the initial prototype without affecting the quality.

### Data management system

The database and logging system records information about jobs, candidate profiles, AI usage, and processing activity. These records support statistical analysis, troubleshooting, and data-informed improvements to the filtering and generation algorithms.

Validation and data consistency checks are integrated throughout the workflow. Extensive debug logging, failure detection, and controlled AI generation help minimize pipeline failures.

## Technology stack

| Technology | Purpose |
| --- | --- |
| Python | Core application logic, algorithmic filtering, data processing |
| Claude Haiku & Sonnet | Candidate-job matching, job analysis, document data generation |
| Gemini Flash | Lower-cost preliminary text processing |
| LaTeX | Consistent, high-quality PDF document generation |
| SQLite | Persistent storage of job, candidate, and AI usage information |

## Current development status

This project is currently in the internal testing stage. I have begun enrolling users of vastly different professional backgrounds, with their feedback directing and informing further improvements to the pipeline.

I'm currently on the search for more users who are actively job hunting, regardless of your experience level or career goals. If you'd like to help me test the system while also increasing your chances of finding a job, feel free to reach out to me directly.
