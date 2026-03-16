import json
import threading
import time
from typing import Dict, Literal

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

import butler
import agents

from config import MY_PORT
from decision_engine import (
    inicializar_estado,
    process_request,
    actualizar_estado_despues_recibir,
    estado,
)

app = FastAPI()

# All packets received from other agents
inbox: list[dict] = []


class Packet(BaseModel):
    from_agent: str
    kind: Literal["request", "delivery"]
    resources: Dict[str, int]


@app.post("/buzon")
def receive_message(packet: Packet):
    """Receives a structured packet from another agent and replies."""
    print(f"[INBOX] Received packet: {packet.model_dump()}")
    inbox.append(packet.model_dump())

    if packet.kind == "request":
        result = process_request(
            sender=packet.from_agent,
            requested_resources=packet.resources
        )

        print(f"[INBOX] Decision: {result}")
        print(f"[STATE] {estado}")
        return {
            "msg": "decision made",
            "result": result,
            "estado": estado
        }

    elif packet.kind == "delivery":
        actualizar_estado_despues_recibir(packet.resources)

        print(f"[INBOX] Resources received: {packet.resources}")
        print(f"[STATE] {estado}")
        return {
            "msg": "resources received",
            "estado": estado
        }

    return {"msg": "unknown packet type"}


@app.get("/inbox")
def get_inbox():
    """Returns all received messages (useful for debugging)."""
    return inbox


def start_api_server():
    """Starts the FastAPI /buzon listener in a background thread."""
    uvicorn.run(app, host="0.0.0.0", port=MY_PORT, log_level="warning")


def extract_initial_state(agent_info: dict) -> tuple[dict, dict]:
    """
    从 Butler 返回中提取 inventory 和 goal_needs，忽略大小写。
    """
    if not agent_info:
        raise ValueError("Butler no devolvió información del agente.")

    normalized = {k.lower(): v for k, v in agent_info.items()}

    inventory = (
        normalized.get("inventory")
        or normalized.get("resources")
        or normalized.get("recursos")
        or {}
    )

    goal_needs = (
        normalized.get("goal_needs")
        or normalized.get("objective")
        or normalized.get("objectives")
        or normalized.get("goal")
        or normalized.get("objetivo")
        or {}
    )

    if not isinstance(inventory, dict):
        raise ValueError(f"Formato inválido para inventory/resources: {inventory}")

    if not isinstance(goal_needs, dict):
        raise ValueError(f"Formato inválido para goal_needs/objective: {goal_needs}")

    return inventory, goal_needs


def build_initial_request(goal_needs: dict) -> dict:
    """
    用当前目标需求构造第一次广播请求。
    基础版就直接广播 goal_needs。
    """
    return dict(goal_needs)


def main():
    status = butler.register_agent()
    if status is None:
        print("[MAIN] No se pudo registrar el agente.")
        return

    agent_info = butler.get_my_info()
    if agent_info is None:
        print("[MAIN] No se pudo obtener la información inicial del agente.")
        return

    print("[MY INFO RAW]", json.dumps(agent_info, indent=2, ensure_ascii=False))

    inventory, goal_needs = extract_initial_state(agent_info)

    inicializar_estado(
        inventory=inventory,
        goal_needs=goal_needs
    )

    print("[INIT] Inventory:", estado["inventory"])
    print("[INIT] Goal needs:", estado["goal_needs"])
    print("[INIT] Target resources:", list(estado["target_resources"]))

    server_thread = threading.Thread(target=start_api_server, daemon=True)
    server_thread.start()
    print(f"[MAIN] /buzon listening on port {MY_PORT}...")

    active_agents = butler.get_active_agents()
    print("[ACTIVE AGENTS]", active_agents)

    initial_request = build_initial_request(goal_needs)
    if initial_request:
        print("[MAIN] Broadcasting initial request:", initial_request)
        time.sleep(2)
        agents.broadcast_request(initial_request)
    else:
        print("[MAIN] No hay goal_needs para solicitar inicialmente.")

    print("[MAIN] Agent is running. Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[MAIN] Shutting down.")


if __name__ == "__main__":
    main()