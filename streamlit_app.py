
import streamlit as st

from app.agent.metro_graph import metro_graph
from app.agent.state import initial_state
from app.services.ticket_service import generate_ticket_qr
from app.services.station_service import get_all_stations


# =========================================
# PAGE CONFIGURATION
# =========================================

st.set_page_config(
    page_title="Metro Sahayak | AI Booking Agent",
    page_icon="🚇",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =========================================
# CUSTOM CSS
# =========================================

st.markdown("""
<style>

.stApp {
    background-color: #F4F7F5;
    color: #172B22;
}

[data-testid="stSidebar"] {
    background-color: #E8F3ED;
}

[data-testid="stChatMessage"] {
    background-color: #FFFFFF;
    color: #172B22;
    border: 1px solid #DFE7E2;
    border-radius: 16px;
    padding: 16px;
    margin-bottom: 12px;
}

[data-testid="stMetric"] {
    background-color: #FFFFFF;
    border: 1px solid #DFE7E2;
    padding: 16px;
    border-radius: 12px;
}

[data-testid="stMetricLabel"],
[data-testid="stMetricValue"] {
    color: #172B22;
}

.metro-header {
    background: linear-gradient(
        110deg, #124D38, #20865C
    );
    padding: 28px;
    border-radius: 16px;
    margin-bottom: 18px;
}

.metro-header h1 {
    color: #FFFFFF;
    font-size: 36px;
    margin: 0;
}

.metro-header p {
    color: #D8F0E3;
    font-size: 16px;
    margin-top: 8px;
}

.demo-label {
    display: inline-block;
    background-color: #FFFFFF;
    color: #145C43;
    padding: 5px 12px;
    border-radius: 20px;
    font-size: 12px;
    font-weight: bold;
}

.stButton > button {
    border-radius: 10px;
    min-height: 42px;
}

.stButton > button[kind="primary"] {
    background-color: #176B45;
    color: white;
    border: none;
}

[data-testid="stChatMessage"] p,
[data-testid="stChatMessage"] li {
    color: #172B22;
}

</style>
""", unsafe_allow_html=True)


# =========================================
# WELCOME MESSAGE
# =========================================

WELCOME_MESSAGE = """
### Namaste! Welcome to Metro Sahayak 🚇

Your intelligent metro journey and booking assistant.

I can help you with:

- Metro route planning
- Station search
- Fare calculation
- Simulated ticket booking
- QR ticket generation

**Currently supporting Mumbai Metro Lines 2A and 7.**

Where would you like to travel today?
"""


# =========================================
# SESSION STATE
# =========================================

def reset_conversation():

    st.session_state.agent_state = initial_state()

    st.session_state.messages = [
        {
            "role": "assistant",
            "content": WELCOME_MESSAGE,
            "tickets": []
        }
    ]


if (
    "agent_state" not in st.session_state
    or "messages" not in st.session_state
):

    reset_conversation()


# =========================================
# MESSAGE PROCESSING
# =========================================

def process_message(user_input):

    user_input = user_input.strip()

    if not user_input:
        return

    # Store customer message

    st.session_state.messages.append({
        "role": "user",
        "content": user_input,
        "tickets": []
    })

    previous_state = st.session_state.agent_state

    try:

        # Send message to LangGraph

        graph_input = {
            **previous_state,
            "user_input": user_input
        }

        new_state = metro_graph.invoke(graph_input)

        # Update conversation state

        st.session_state.agent_state = new_state

        tickets = []

        # Attach tickets only when the booking
        # reaches completion for the first time

        if (
            new_state.get("stage") == "COMPLETED"
            and previous_state.get("stage") != "COMPLETED"
        ):

            tickets = new_state.get("tickets", [])

        # Store assistant response

        st.session_state.messages.append({
            "role": "assistant",
            "content": new_state.get(
                "response",
                "How can I help you?"
            ),
            "tickets": tickets
        })

    except Exception as error:

        print(f"[APP ERROR] {error}")

        st.session_state.messages.append({
            "role": "assistant",
            "content": (
                "Unable to process your request. "
                "Please try again or start a new conversation."
            ),
            "tickets": []
        })


def submit_message(message):

    with st.spinner("Metro Sahayak is processing..."):

        process_message(message)

    st.rerun()


# =========================================
# SIDEBAR
# =========================================

with st.sidebar:

    st.title("🚇 Metro Sahayak")

    st.caption(
        "Conversational AI Metro Booking Agent"
    )

    st.warning("Portfolio Prototype — Simulation Mode")

    st.divider()

    st.markdown("### Supported Metro Network")

    st.markdown("""
    🟡 **Line 2A — Yellow Line**

    Dahisar East to Andheri West

    🔴 **Line 7 — Red Line**

    Dahisar East to Gundavali
    """)

    st.divider()

    st.markdown("### Available Services")

    st.markdown("""
    - Natural language booking
    - English and Hinglish input
    - Intelligent station search
    - Shortest route calculation
    - Interchange detection
    - Simulated fare calculation
    - Simulated payments
    - Downloadable QR tickets
    """)

    st.divider()

    if st.button(
        "➕ New Conversation",
        use_container_width=True
    ):

        reset_conversation()
        st.rerun()

    st.caption(
        "Starting a new conversation does not cancel "
        "previously created database bookings."
    )

    st.divider()

    st.markdown("### Technology Stack")

    st.markdown("""
    - **LLM:** Google Gemini
    - **Orchestration:** LangGraph
    - **Backend:** Python / FastAPI
    - **Database:** SQLite
    - **Frontend:** Streamlit
    - **Algorithm:** BFS
    """)

    st.divider()

    st.caption(
        "Developed as a GenAI portfolio project."
    )


# =========================================
# APPLICATION HEADER
# =========================================

st.markdown("""
<div class="metro-header">

    <span class="demo-label">
        AI POWERED · DEMO MODE
    </span>

    <h1>🚇 Metro Sahayak</h1>

    <p>
        Your intelligent metro journey
        and ticket booking assistant
    </p>

</div>
""", unsafe_allow_html=True)

st.caption(
    "Mumbai Metro | Lines 2A & 7 | "
    "Conversational AI | Simulated Ticket Booking"
)


# =========================================
# APPLICATION METRICS
# =========================================

station_count = len(get_all_stations())

col1, col2, col3 = st.columns(3)

with col1:

    st.metric(
        "Metro Stations",
        station_count
    )

with col2:

    st.metric(
        "Supported Lines",
        2
    )

with col3:

    st.metric(
        "Booking Mode",
        "Demo"
    )


# =========================================
# BOOKING PROGRESS
# =========================================

state = st.session_state.agent_state

stage_labels = {
    "COLLECT_DETAILS": "Planning your journey",
    "CONFIRM_STATION": "Confirming metro station",
    "CONFIRM_BOOKING": "Awaiting booking confirmation",
    "CONFIRM_PAYMENT": "Awaiting simulated payment",
    "COMPLETED": "Test booking completed"
}

stage_progress = {
    "COLLECT_DETAILS": 0.20,
    "CONFIRM_STATION": 0.35,
    "CONFIRM_BOOKING": 0.60,
    "CONFIRM_PAYMENT": 0.80,
    "COMPLETED": 1.0
}

current_stage = state.get(
    "stage",
    "COLLECT_DETAILS"
)

st.progress(
    stage_progress.get(current_stage, 0.20),
    text=stage_labels.get(
        current_stage,
        "Planning your journey"
    )
)

st.divider()


# =========================================
# DISPLAY CONVERSATION HISTORY
# =========================================

for message_index, message in enumerate(
    st.session_state.messages
):

    avatar = (
        "🚇"
        if message["role"] == "assistant"
        else "👤"
    )

    with st.chat_message(
        message["role"],
        avatar=avatar
    ):

        st.markdown(
            message["content"].replace("\n", "  \n")
        )

        tickets = message.get("tickets", [])

        # Display generated tickets

        if tickets:

            st.success(
                f"{len(tickets)} simulated ticket(s) "
                "generated successfully!"
            )

            ticket_columns = st.columns(2)

            for index, ticket in enumerate(tickets):

                ticket_id = ticket["ticket_id"]

                with ticket_columns[index % 2]:

                    with st.container(border=True):

                        st.markdown(
                            f"### Passenger "
                            f"{ticket['passenger_number']}"
                        )

                        try:

                            image = generate_ticket_qr(
                                ticket_id
                            )

                            image_bytes = image.getvalue()

                            st.image(
                                image_bytes,
                                width=380
                            )

                            st.download_button(
                                label="⬇ Download Test Ticket",
                                data=image_bytes,
                                file_name=f"{ticket_id}.png",
                                mime="image/png",
                                key=(
                                    f"download_"
                                    f"{message_index}_{ticket_id}"
                                ),
                                use_container_width=True,
                                on_click="ignore"
                            )

                        except Exception as error:

                            print(f"[QR ERROR] {error}")

                            st.error(
                                "Unable to display ticket image."
                            )

            st.warning(
                "These are simulated tickets and "
                "are not valid for actual metro travel."
            )


# =========================================
# STRUCTURED JOURNEY SUMMARY
# =========================================

current_state = st.session_state.agent_state

fare = current_state.get("fare_details", {})
route = current_state.get("route_details", {})

stage = current_state.get("stage")


if fare and stage == "CONFIRM_BOOKING":

    with st.container(border=True):

        st.subheader("🚇 Journey Summary")

        st.markdown(
            f"### {fare['source']} → "
            f"{fare['destination']}"
        )

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Stops",
            fare["total_stops"]
        )

        c2.metric(
            "Passengers",
            fare["passengers"]
        )

        c3.metric(
            "Interchanges",
            fare["total_interchanges"]
        )

        # Display metro lines

        lines = fare.get("lines_used", [])

        line_names = {
            "2A": "🟡 Line 2A — Yellow Line",
            "7": "🔴 Line 7 — Red Line"
        }

        st.markdown("**Metro Lines**")

        for line in lines:

            st.markdown(
                line_names.get(line, f"Line {line}")
            )

        # Display interchange information

        interchanges = fare.get("interchanges", [])

        if interchanges:

            st.markdown("**Interchange Details**")

            for interchange in interchanges:

                st.info(
                    f"Change at {interchange['station']} "
                    f"from Line {interchange['from_line']} "
                    f"to Line {interchange['to_line']}"
                )

        # Display complete route

        with st.expander("View Complete Route"):

            stations = route.get("route", [])

            for index, station in enumerate(stations):

                if index == 0:

                    st.markdown(
                        f"🟢 **{station} — Source**"
                    )

                elif index == len(stations) - 1:

                    st.markdown(
                        f"🔴 **{station} — Destination**"
                    )

                else:

                    st.markdown(f"⚪ {station}")

        st.divider()

        c4, c5 = st.columns(2)

        c4.metric(
            "Fare per person",
            f"₹{fare['fare_per_person']:.2f}"
        )

        c5.metric(
            "Total test fare",
            f"₹{fare['total_fare']:.2f}"
        )

        st.caption(
            "Simulated fare. No actual payment required."
        )


# =========================================
# STATION CONFIRMATION
# =========================================

if stage == "CONFIRM_STATION":

    with st.container(border=True):

        st.subheader("📍 Confirm Metro Station")

        options = current_state.get(
            "station_options", []
        )

        for index, station in enumerate(
            options, start=1
        ):

            if st.button(
                station["station_name"],
                key=f"station_{index}",
                use_container_width=True
            ):

                submit_message(str(index))

        if st.button(
            "Cancel Station Selection",
            key="cancel_station",
            use_container_width=True
        ):

            submit_message("cancel")


# =========================================
# BOOKING CONFIRMATION
# =========================================

elif stage == "CONFIRM_BOOKING":

    col1, col2 = st.columns(2)

    with col1:

        if st.button(
            "✅ Confirm Booking",
            type="primary",
            use_container_width=True
        ):

            submit_message("confirm")

    with col2:

        if st.button(
            "❌ Cancel Booking",
            use_container_width=True
        ):

            submit_message("cancel")


# =========================================
# SIMULATED PAYMENT
# =========================================

elif stage == "CONFIRM_PAYMENT":

    booking = current_state.get(
        "booking_details", {}
    )

    with st.container(border=True):

        st.subheader("💳 Payment Summary")

        st.caption("Booking Reference")

        st.code(
            current_state.get("booking_id", ""),
            language=None
        )

        c1, c2 = st.columns(2)

        c1.metric(
            "Passengers",
            booking.get("passengers", 0)
        )

        c2.metric(
            "Amount Payable",
            f"₹{booking.get('total_fare', 0):.2f}"
        )

        st.info(
            "This is a simulated payment. "
            "No money will be deducted."
        )

        col1, col2 = st.columns(2)

        with col1:

            if st.button(
                "💳 Simulate Payment",
                type="primary",
                use_container_width=True
            ):

                submit_message("pay")

        with col2:

            if st.button(
                "Cancel Session",
                use_container_width=True
            ):

                submit_message("cancel")


# =========================================
# COMPLETED BOOKING
# =========================================

elif stage == "COMPLETED":

    st.success(
        "🎉 Your simulated metro booking is complete!"
    )

    if st.button(
        "🚇 Book Another Journey",
        type="primary",
        use_container_width=True
    ):

        submit_message("new booking")


# =========================================
# EXAMPLE PROMPTS
# =========================================

if len(st.session_state.messages) == 1:

    st.markdown("### 💡 Try an example")

    examples = [
        (
            "Direct Journey",
            "Book 2 tickets from Borivali West to Malad West"
        ),
        (
            "Hinglish Booking",
            "Mujhe Dahisar East se Gundavali jana hai, 2 tickets"
        ),
        (
            "Interchange Journey",
            "Kandarpada to Devipada, 3 tickets"
        )
    ]

    example_columns = st.columns(3)

    for index, (title, prompt) in enumerate(examples):

        with example_columns[index]:

            with st.container(border=True):

                st.markdown(f"**{title}**")

                st.caption(prompt)

                if st.button(
                    "Try Example",
                    key=f"example_{index}",
                    use_container_width=True
                ):

                    submit_message(prompt)


# =========================================
# CHAT INPUT
# =========================================

user_input = st.chat_input(
    "Where would you like to travel today?",
    max_chars=1000
)

if user_input:

    submit_message(user_input)


# =========================================
# FOOTER
# =========================================

st.divider()

st.caption(
    "Metro Sahayak | AI Public Transport Booking Prototype | "
    "Powered by Gemini and LangGraph | "
    "Not affiliated with any metro operator"
)
