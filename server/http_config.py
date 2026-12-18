"""Public provider identification; local model requests remain separate."""
import os
PUBLIC_HEADERS = {"User-Agent": os.getenv("SIMON_PUBLIC_USER_AGENT", "SIMONBot/0.5.2 (https://github.com/Br-Jones/SIMON) Python-httpx")}
