from textwrap import dedent
from dotenv import load_dotenv
from agno.agent import Agent
from agno.models.groq import Groq
from agno.tools.youtube import YouTubeTools

load_dotenv()

youtube_agent = Agent(
    name="YouTube Agent",
    model=Groq(id="llama-3.3-70b-versatile"), # Try switching to this standard Groq model
    tools=[YouTubeTools()],
    markdown=True,
    instructions=dedent("""\
        You are an expert YouTube content analyst. 
        Summarize the core sections of the provided video efficiently without exceeding token limits.
        Provide:
        1. Category & Metadata
        2. Concise Summary
        3. Key Timestamps
        """),
)

if __name__ == "__main__":
    youtube_agent.print_response(
        "Analyze this video and provide a summary with timestamps: https://www.youtube.com/watch?v=zjkBMFhNj_g",
        stream=True,
    )