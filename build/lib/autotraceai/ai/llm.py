import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI


def create_llm():

    load_dotenv()

    if not os.getenv("OPENAI_API_KEY"):

        raise ValueError("OPENAI_API_KEY is not configured.")

    return ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        temperature=0,
        timeout=30,
        max_retries=2,
    )