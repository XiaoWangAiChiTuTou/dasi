import requests
from loguru import logger
from config import SERVER_URL, AGENT_NAME


def register_agent() -> int | None:
    """Registers the agent in Butler."""
    url = f"{SERVER_URL}alias/{AGENT_NAME}"
    logger.info(f"Trying to register agent at: {url}")
    try:
        response = requests.post(url)
        response.raise_for_status()
        logger.success(f"Registered as '{AGENT_NAME}' | Status: {response.status_code}")
        return response.status_code
    except requests.RequestException as error:
        if hasattr(error, "response") and error.response is not None:
            logger.error(
                f"Failed to register agent | status={error.response.status_code} "
                f"| body={error.response.text}"
            )
        else:
            logger.error(f"Failed to register agent: {error}")
        return None


def get_my_info() -> dict | None:
    """Fetches my current resources and objective from Butler."""
    url = f"{SERVER_URL}info"
    logger.debug(f"Fetching agent info from {url}")
    try:
        response = requests.get(url)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as error:
        logger.error(f"Failed to fetch my info: {error}")
        return None


def get_active_agents() -> list | None:
    """Fetches active agents list (alias + IP) from Butler."""
    url = f"{SERVER_URL}gente"
    logger.debug(f"Fetching active agents from {url}")
    try:
        response = requests.get(url)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as error:
        logger.error(f"Failed to fetch active agents: {error}")
        return None


def send_resources(target_agent: str, resource_package: dict) -> dict | None:
    """Sends a resource package to another agent via Butler."""
    url = f"{SERVER_URL}paquete/{target_agent}"
    logger.info(f"Preparing to send package to '{target_agent}': {resource_package}")
    try:
        response = requests.post(url, json=resource_package)
        response.raise_for_status()
        logger.success(
            f"Package sent successfully to '{target_agent}' | Server response: {response.json()}"
        )
        return response.json()
    except requests.RequestException as error:
        logger.error(f"Failed to send resources to '{target_agent}': {error}")
        return None