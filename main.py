# main.py

import os, json, logging, sqlite3
from typing import Dict, List, Any, Optional
from pydantic import BaseModel
from fastapi import FastAPI, HTTPException

from dotenv import load_dotenv
from openai import OpenAI

from intents import detect_intent
from tools_kg import kg_query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from model_config import SYSTEM_PROMPT, MODEL_NAME, TOOL_CHOICE, MAX_TOKENS
from tools import fts_product_search, fts_school_search, price_search, call_tool, TOOLS, db

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/assets", StaticFiles(directory=os.path.join(".", "chat_ui")), name="assets")


@app.get("/")
def root_page():
    return FileResponse(os.path.join("chat_ui", "index.html"))


conversations: Dict[str, List[Dict[str, str]]] = {}

class ConversationRequest(BaseModel):
    conversation_id: str
    message: str

class Message(BaseModel):
    role: str
    content: str

class ConversationResponse(BaseModel):
    conversation_id: str
    reply: str
    history: List[Message]
    citations: List[Dict] = []
    matches: List[Dict] = []

def get_conversation_context(conv_history: List[Dict[str, str]], max_messages: int = 5) -> str:
    """Create a summary of recent conversation history for context."""
    if not conv_history:
        return ""
    
    recent_msgs = conv_history[-max_messages:]
    summary = []
    for msg in recent_msgs:
        if msg["role"] == "user":
            summary.append(f"User asked: {msg['content']}")
        elif msg["role"] == "assistant" and "matches" in msg:
            summary.append(f"You showed products and responded: {msg['content']}")
        elif msg["role"] == "assistant":
            summary.append(f"You responded: {msg['content']}")
    
    return "\n".join(summary)

@app.post("/chat", response_model=ConversationResponse)
def chat(req: ConversationRequest):
    try:
        logger.info(f"Received chat request - conversation_id: {req.conversation_id}, message: {req.message}")
        conv_id = req.conversation_id
        conversations.setdefault(conv_id, []).append({"role": "user", "content": req.message})
        intent = detect_intent(req.message)

        kg_context = ""
        citations: List[Dict] = []
        try:
            kg_result = kg_query(req.message, depth=2, max_triples=40)
            ctx_lines = kg_result.get("context_triples", [])
            
            if ctx_lines:
                kg_context = "\n".join(ctx_lines)
                
                for line in ctx_lines[:6]:
                    src, page = None, None
                    if "source=" in line:
                        tail = line.split("source=", 1)[1].split(")")[0]
                        if " p." in tail:
                            src, page = tail.split(" p.", 1)
                        else:
                            src = tail
                    citations.append({"type": "kg", "triple": line, "source": src, "page": page})
        except Exception as e:
            logger.exception("KG query failed, will proceed without KG context")

        if intent in ("kg_policy", "kg_faq",) and kg_context:
            try:
                messages = [
                    {"role": "system", "content": f"{SYSTEM_PROMPT}\n\nYou are Carton Caps Assistant. Answer using the provided knowledge graph context. If the context is insufficient, say you are unsure and suggest a next step."},
                    {"role": "user", "content": f"Question: {req.message}\n\nKnowledge Graph context:\n{kg_context}\n\nAnswer succinctly and cite node labels if helpful."}
                ]
                
                try:
                    resp = client.chat.completions.create(
                        model=MODEL_NAME,
                        messages=messages,
                        temperature=0.2,
                        max_tokens=300
                    )
                    answer = (resp.choices[0].message.content or "").strip()
                except Exception as e:
                    logger.exception("Failed to generate response from KG context")
                    answer = "I couldn't generate an answer based on our knowledge graph right now."

                conversations[conv_id].append({"role": "assistant", "content": answer})
                return ConversationResponse(
                    conversation_id=conv_id,
                    reply=answer,
                    history=[Message(**m) for m in conversations[conv_id]],
                    citations=citations,
                    matches=[]
                )
            except Exception as e:
                logger.exception("KG response generation failed, falling back to tool/direct model answer")

        conv_context = get_conversation_context(conversations[conv_id])
        
        system_message = SYSTEM_PROMPT
        if conv_context:
            system_message += "\n\nRecent conversation history:\n" + conv_context
        
        if kg_context:
            system_message += f"\n\nKnowledge Graph context that might be helpful:\n{kg_context}"
        
        msgs = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": req.message},
        ]
        logger.info("Initial messages prepared for OpenAI with conversation context and KG context")

        logger.info("Making first OpenAI API call with tools enabled")
        first = client.chat.completions.create(
            model=MODEL_NAME,
            messages=msgs,
            tools=TOOLS,
            tool_choice=TOOL_CHOICE,
            max_tokens=MAX_TOKENS,
        )

        choice = first.choices[0].message
        tool_calls = choice.tool_calls or []
        logger.info(f"First API call complete. Tool calls received: {len(tool_calls)}")

        matches: List[Dict[str, Any]] = []

        if tool_calls:
            msgs.append({
                "role": "assistant",
                "content": choice.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,  
                        },
                    }
                    for tc in tool_calls
                ],
            })

            for tc in tool_calls:
                name = tc.function.name
                args = json.loads(tc.function.arguments or "{}")

                try:
                    result = call_tool(name, args)
                except Exception as e:
                    result = {"error": str(e)}

                if name == "fts_product_search" and isinstance(result, dict):
                    matches = result.get("items", [])

                msgs.append({
                    "role": "tool",
                    "tool_call_id": tc.id,             
                    "content": json.dumps(result),
                })

            second = client.chat.completions.create(
                model=MODEL_NAME,  
                messages=msgs,
                max_tokens=MAX_TOKENS,
            )
            final_text = (second.choices[0].message.content or "").strip()

        else:
            final_text = (choice.content or "I couldn’t generate a reply. Try rephrasing or add more detail.").strip()

        conversations[conv_id].append({"role": "assistant", "content": final_text})
        return ConversationResponse(
            conversation_id=conv_id,
            reply=final_text,
            history=[Message(**m) for m in conversations[conv_id]],
            citations=citations,  
            matches=matches,
        )

    except Exception as e:
        logger.exception("chat error")
        raise HTTPException(status_code=500, detail=str(e))

