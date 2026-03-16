from loguru import logger
import requests
from typing import Dict
from config import AGENT_NAME, MY_PORT
import butler


def send_packet_to_agent(agent_ip: str, packet: dict) -> dict | None:
    """Sends a structured packet directly to another agent's /buzon."""
    url = f"http://{agent_ip}:{MY_PORT}/buzon"
    logger.debug(f"Target URL: {url}")
    logger.debug(f"Packet: {packet}")

    try:
        response = requests.post(url, json=packet)
        response.raise_for_status()
        logger.success(f"Packet successfully sent to {agent_ip}")
        return response.json()
    except requests.RequestException as error:
        logger.error(f"Failed to send packet to agent at {agent_ip}: {error}")
        return None


def send_request_to_agent(agent_ip: str, resources: Dict[str, int]) -> dict | None:
    """Sends a resource request to another agent."""
    packet = {
        "from_agent": AGENT_NAME,
        "kind": "request",
        "resources": resources
    }
    return send_packet_to_agent(agent_ip, packet)


def send_delivery_to_agent(agent_ip: str, resources: Dict[str, int]) -> dict | None:
    """Sends delivered resources to another agent."""
    packet = {
        "from_agent": AGENT_NAME,
        "kind": "delivery",
        "resources": resources
    }
    return send_packet_to_agent(agent_ip, packet)


def broadcast_request(resources: Dict[str, int]):
    """Broadcasts the same resource request to all active agents."""
    active_agents = butler.get_active_agents()

    if not active_agents:
        logger.warning("No active agents found for broadcasting.")
        return

    sent = False

    for agent in active_agents:
        alias = agent.get("alias", "?")
        ip = agent.get("ip")

        if alias == AGENT_NAME or alias in ["bunny", "GATO"]:
            continue

        sent = True
        logger.info(f"Broadcasting request to '{alias}' ({ip})")

        response = send_request_to_agent(ip, resources)

        if not response:
            logger.warning(f"No response from '{alias}'")
            continue

        logger.info(f"Response from '{alias}': {response}")

        result = response.get("result")
        if not result:
            logger.warning(f"No 'result' found in response from '{alias}'")
            continue

        decision = result.get("decision")
        delivered_resources = result.get("resources", {})

        if decision in ["accept", "offer"] and delivered_resources:
            logger.info(
                f"Sending delivery to '{alias}' with resources: {delivered_resources}"
            )
            delivery_response = send_delivery_to_agent(ip, delivered_resources)
            logger.info(f"Delivery response from '{alias}': {delivery_response}")
        else:
            logger.info(f"'{alias}' rejected the request or no resources to deliver.")

    if not sent:
        logger.warning("No other active agents available to receive the broadcast.")