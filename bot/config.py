import os
from dotenv import load_dotenv

load_dotenv()

config = {
    'BOT_TOKEN': os.getenv('BOT_TOKEN'),
    'LLM_token': os.getenv('TOKEN_LLM_MISTRAL'),
    'DB_URL': os.getenv('DB_URL'),
    'DB_sys': os.getenv('DB_SYS')
}