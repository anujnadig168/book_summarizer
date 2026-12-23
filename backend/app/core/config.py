import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Project directories
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# API settings
API_PREFIX = "/api"
# Where the frontend is served from, for CORS
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")

# Book source settings
GUTENBERG_URL = "https://www.gutenberg.org"

# LLM settings
# Ollama settings (local deployment)
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3:4b-instruct")
# Tokens the model can take in, prompt and answer together. Text is chunked to fit this.
# Ollama silently drops whatever does not fit, so don't set it above the model's real limit.
LLM_NUM_CTX = int(os.getenv("LLM_NUM_CTX", "4096"))
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "300"))

# Summarize chapters of an opened book ahead of its recap, when nothing else needs the model
BACKGROUND_SUMMARIES = os.getenv("BACKGROUND_SUMMARIES", "true").lower() not in ("false", "off", "no", "0")

# Searchable copy of the catalogue. It can be deleted, and is downloaded again when needed.
CATALOGUE_DB_PATH = os.getenv("CATALOGUE_DB_PATH", os.path.join(ROOT_DIR, "data", "catalogue.db"))

# Parsed books and generated summaries
CACHE_DB_PATH = os.getenv("CACHE_DB_PATH", os.path.join(ROOT_DIR, "data", "cache.db"))
