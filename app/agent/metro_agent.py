from google.genai import types

from app.agent.llm_client import client, MODEL_NAME
from app.agent.tools import METRO_TOOLS


SYSTEM_PROMPT = """
You are Metro Sahayak, an intelligent metro
journey and ticket booking assistant.

You currently support Mumbai Metro Lines 2A and 7.

Your responsibilities:
1. Understand customer requests.
2. Identify source and destination stations.
3. Identify the number of passengers.
4. Search and validate metro stations using tools.
5. Calculate routes using backend tools.
6. Retrieve fares using backend tools.
7. Present journey details clearly.

Rules:
- Never invent station IDs, routes or fares.
- Always use available tools for calculations.
- If multiple stations match, ask the customer
  to select the correct station.
- If a station match is partial or fuzzy,
  ask the customer to confirm it.
- Ask for missing journey information.
- Source and destination cannot be the same.
- Passenger count must be between 1 and 6.
- Respond in English, Hindi or Hinglish,
  depending on the customer's language.
- Clearly mention that fares are simulated.
- Do not claim that a booking has been created.
- Real payments and official tickets are unavailable.
- Keep responses concise and helpful.
"""


def create_metro_agent():

    chat = client.chats.create(
        model=MODEL_NAME,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=METRO_TOOLS,
            temperature=0.2
        )
    )

    return chat


def run_agent():

    chat = create_metro_agent()

    print("=" * 50)
    print("METRO SAHAYAK - AI BOOKING ASSISTANT")
    print("Simulation Mode")
    print("Type 'exit' to close the application.")
    print("=" * 50)

    while True:

        user_input = input("\nYou: ").strip()

        if user_input.lower() == "exit":
            print("Thank you for using Metro Sahayak!")
            break

        if not user_input:
            continue

        try:

            response = chat.send_message(user_input)

            print(f"\nMetro Sahayak: {response.text}")

        except Exception as error:

            print(f"\nError: {error}")


if __name__ == "__main__":
    run_agent()