from langgraph.graph import StateGraph, START, END

from app.agent.state import MetroState, initial_state

from app.agent.nodes import (
    handle_input,
    extract_details,
    validate_journey,
    calculate_journey,
    book_journey,
    pay_journey
)


def select_next_action(state: MetroState):

    return state["next_action"]


def build_metro_graph():

    workflow = StateGraph(MetroState)

    # Register nodes

    workflow.add_node(
        "handle_input", handle_input
    )

    workflow.add_node(
        "extract", extract_details
    )

    workflow.add_node(
        "validate", validate_journey
    )

    workflow.add_node(
        "calculate", calculate_journey
    )

    workflow.add_node(
        "book", book_journey
    )

    workflow.add_node(
        "pay", pay_journey
    )

    # Entry point

    workflow.add_edge(
        START, "handle_input"
    )

    # Conditional workflow routing

    workflow.add_conditional_edges(
        "handle_input",
        select_next_action,
        {
            "extract": "extract",
            "validate": "validate",
            "book": "book",
            "pay": "pay",
            "end": END
        }
    )

    workflow.add_conditional_edges(
        "extract",
        select_next_action,
        {
            "validate": "validate",
            "end": END
        }
    )

    workflow.add_conditional_edges(
        "validate",
        select_next_action,
        {
            "calculate": "calculate",
            "end": END
        }
    )

    # Terminal nodes for each conversation turn

    workflow.add_edge("calculate", END)
    workflow.add_edge("book", END)
    workflow.add_edge("pay", END)

    return workflow.compile()


metro_graph = build_metro_graph()


def run_agent():

    state = initial_state()

    print("=" * 55)
    print("METRO SAHAYAK - LANGGRAPH BOOKING AGENT")
    print("Simulation Mode")
    print("Type 'exit' to close.")
    print("Type 'new booking' to restart.")
    print("=" * 55)

    print("\nMetro Sahayak: Welcome! Where would you like to go?")

    while True:

        user_input = input("\nYou: ").strip()

        if user_input.lower() == "exit":

            print("Thank you for using Metro Sahayak!")
            break

        if not user_input:
            continue

        try:

            state["user_input"] = user_input

            state = metro_graph.invoke(state)

            print(
                f"\nMetro Sahayak:\n{state['response']}"
            )

            print(
                f"\n[STATE] {state['stage']}"
            )

        except Exception as error:

            print(f"Error: {error}")


if __name__ == "__main__":

    run_agent()