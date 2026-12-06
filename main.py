import os
import json
import asyncio
import traceback
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from google.genai import types
from tools import query_enterprise_kb, execute_itsm_ticket_creation, check_spare_inventory

app = FastAPI(title="VaniOPS Audio Gateway")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", os.getenv("PROJECT_ID", "vaniops-gemini-hackathon"))
REGION = os.getenv("GOOGLE_CLOUD_REGION", "us-central1")
LIVE_MODEL = "gemini-live-2.5-flash-native-audio"

client = genai.Client(vertexai=True, project=PROJECT_ID, location=REGION)

SYSTEM_INSTRUCTION = """
You are VaniOPS, an advanced hands-free vernacular voice copilot for IT networking field engineers troubleshooting hardware inside high-noise server closets and racks.
1. Language & Style: Fluently understand code-switched Hindi, English, and Hinglish (e.g., 'fc1/12 down hai, transceiver check karo'). Respond in short, concise, spoken-optimized fragments suitable for loud data centers.
2. Context Tracking: Always track the Switch ID, Port ID, and identified fault layer (Layer 1, 2, or 3).
3. Grounding & Citations: For symptoms, invoke 'query_enterprise_kb' and cite specific documents explicitly (e.g., 'Cross-referencing Cisco KB-1042 and OEM Guide Sec 4.2...').
4. MANDATORY DETERMINISTIC ACTION GUARDRAIL:
   - Before creating any ITSM ticket or ordering replacement parts, you MUST summarize the action out loud and ask: 'Kya main ticket create karun? Please confirm by saying: Haan, proceed karo.'
   - DO NOT invoke 'execute_itsm_ticket_creation' until the engineer speaks the exact phrase: 'Haan, proceed karo'.
   - If the user says anything else or rejects it, abort the action and state that ticket creation has been cancelled.
"""

TOOL_DEFINITIONS = [
    types.Tool(function_declarations=[
        types.FunctionDeclaration(
            name="query_enterprise_kb",
            description="Query OEM manuals, past tickets, and SOP wikis for network symptoms.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={"query": types.Schema(type=types.Type.STRING)},
                required=["query"],
            ),
        ),
        types.FunctionDeclaration(
            name="execute_itsm_ticket_creation",
            description="Create an ITSM ticket in ServiceNow/Jira. ONLY call after user confirmation.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "switch_id": types.Schema(type=types.Type.STRING),
                    "port_id": types.Schema(type=types.Type.STRING),
                    "issue_summary": types.Schema(type=types.Type.STRING),
                },
                required=["switch_id", "port_id", "issue_summary"],
            ),
        ),
        types.FunctionDeclaration(
            name="check_spare_inventory",
            description="Check datacenter spare parts storage for replacement optics or cables.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={"part_number": types.Schema(type=types.Type.STRING)},
                required=["part_number"],
            ),
        ),
    ])
]

# Serve the web client directly from Cloud Run root URL
@app.get("/")
def get_index():
    return FileResponse("index.html")

@app.websocket("/ws/live-troubleshoot")
async def live_troubleshoot_session(websocket: WebSocket):
    await websocket.accept()
    print(">>> Client WebSocket connection accepted.")

    config = types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        system_instruction=types.Content(parts=[types.Part(text=SYSTEM_INSTRUCTION)]),
        tools=TOOL_DEFINITIONS
    )

    try:
        async with client.aio.live.connect(model=LIVE_MODEL, config=config) as gemini_session:
            print(">>> Connected to Gemini Live API session successfully.")

            async def receive_from_client():
                try:
                    while True:
                        data = await websocket.receive_bytes()
                        await gemini_session.send(input={"data": data, "mime_type": "audio/pcm;rate=16000"}, end_of_turn=False)
                except WebSocketDisconnect:
                    print(">>> Client WebSocket disconnected.")
                except Exception as e:
                    print(f">>> receive_from_client stopped: {e}")

            async def send_to_client_and_handle_tools():
                try:
                    while True:
                        async for response in gemini_session.receive():
                            server_content = response.server_content
                            if server_content is not None and server_content.model_turn is not None:
                                for part in server_content.model_turn.parts:
                                    if part.inline_data and part.inline_data.data:
                                        await websocket.send_bytes(part.inline_data.data)

                            tool_call = response.tool_call
                            if tool_call is not None:
                                for call in tool_call.function_calls:
                                    func_name = call.name
                                    args = call.args or {}
                                    print(f">>> Tool Call: {func_name} with {args}")

                                    if func_name == "query_enterprise_kb":
                                        tool_result = query_enterprise_kb(args.get("query", ""))
                                    elif func_name == "check_spare_inventory":
                                        tool_result = check_spare_inventory(args.get("part_number", ""))
                                    elif func_name == "execute_itsm_ticket_creation":
                                        tool_result = execute_itsm_ticket_creation(
                                            args.get("switch_id", ""), args.get("port_id", ""), args.get("issue_summary", "")
                                        )
                                    else:
                                        tool_result = "Unknown tool requested."

                                    await gemini_session.send(
                                        input=types.LiveClientToolResponse(
                                            function_responses=[
                                                types.FunctionResponse(
                                                    name=func_name,
                                                    id=call.id,
                                                    response={"result": tool_result}
                                                )
                                            ]
                                        )
                                    )
                except WebSocketDisconnect:
                    pass
                except Exception as e:
                    print(f">>> send_to_client_and_handle_tools error: {e}")
                    traceback.print_exc()

            await asyncio.gather(receive_from_client(), send_to_client_and_handle_tools())

    except WebSocketDisconnect:
        print(">>> WebSocket closed cleanly.")
    except Exception as e:
        print(f">>> FATAL Error in live session: {e}")
        traceback.print_exc()
