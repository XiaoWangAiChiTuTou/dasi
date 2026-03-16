# _*_ coding : utf-8 _*_
import json
import ollama

estado = {
    "inventory": {},
    "goal_needs": {},
    "target_resources": set()
}


def update_target_resources_with_ollama():
    prompt = f"""
Eres un agente de intercambio de recursos.

Debes identificar qué recursos son actualmente objetivo y NO deben intercambiarse.

Responde SOLO con JSON válido, sin texto adicional.

Formato exacto:
{{
  "target_resources": ["nombre_recurso_1", "nombre_recurso_2"]
}}

Contexto actual:
inventory = {estado["inventory"]}
goal_needs = {estado["goal_needs"]}

Reglas:
- Solo elige recursos que existan en goal_needs.
- Si un recurso sigue siendo necesario, puede ser objetivo.
- Si no hay recursos necesarios, responde con lista vacía.
"""

    response = ollama.chat(
        model="llama3:latest",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    text = response["message"]["content"].strip()
    text = text.replace("```json", "").replace("```", "").strip()

    data = json.loads(text)
    targets = data.get("target_resources", [])

    if not isinstance(targets, list):
        targets = []

    valid_targets = [r for r in targets if r in estado["goal_needs"]]
    estado["target_resources"] = set(valid_targets)


def inicializar_estado(inventory, goal_needs):
    estado["inventory"] = dict(inventory)
    estado["goal_needs"] = dict(goal_needs)
    estado["target_resources"] = set()
    update_target_resources_with_ollama()


def split_requested_resources(requested_resources, current_target_resources):
    exchangeable = {}
    blocked = {}

    for resource, qty in requested_resources.items():
        if resource in current_target_resources:
            blocked[resource] = qty
        else:
            exchangeable[resource] = qty

    return exchangeable, blocked


def basic_decision(exchangeable_resources, inventory):
    if not exchangeable_resources:
        return {
            "decision": "reject",
            "resources": {},
            "reason": "No intercambiamos recursos objetivo."
        }

    offered = {}

    for resource, qty in exchangeable_resources.items():
        available = inventory.get(resource, 0)
        if available > 0:
            offered[resource] = min(qty, available)

    if not offered:
        return {
            "decision": "reject",
            "resources": {},
            "reason": "No tenemos recursos disponibles para intercambiar."
        }

    if offered == exchangeable_resources:
        return {
            "decision": "accept",
            "resources": offered,
            "reason": "Aceptamos toda la petición intercambiable."
        }

    return {
        "decision": "offer",
        "resources": offered,
        "reason": "Solo podemos ofrecer una parte."
    }


def ollama_decision(sender, exchangeable_resources, inventory, goal_needs):
    prompt = f"""
Eres un agente de intercambio de recursos entre grupos.

Debes decidir si responder:
- accept
- offer
- reject

IMPORTANTE:
- Solo puedes decidir sobre los recursos intercambiables que aparecen abajo.
- No inventes recursos nuevos.
- No ofrezcas más cantidad de la disponible en el inventario.
- Responde SOLO con JSON válido, sin texto adicional.

Formato exacto:
{{
  "decision": "accept|offer|reject",
  "resources": {{}},
  "reason": "texto breve"
}}

Contexto actual:
sender = {sender}
exchangeable_resources_requested = {exchangeable_resources}
inventory = {inventory}
goal_needs = {goal_needs}

Reglas:
- Si puedes satisfacer toda la petición intercambiable, puedes aceptar.
- Si solo puedes satisfacer una parte, responde offer.
- Si no hay recursos disponibles, responde reject.
"""

    response = ollama.chat(
        model="llama3:latest",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    text = response["message"]["content"].strip()
    text = text.replace("```json", "").replace("```", "").strip()

    return json.loads(text)


def apply_decision(result):
    if result["decision"] in ["accept", "offer"]:
        actualizar_estado_despues_enviar(result["resources"])


def validate_decision(decision_data, inventory, target_resources):
    if "decision" not in decision_data:
        raise ValueError("Falta la clave 'decision'")

    if decision_data["decision"] not in ["accept", "offer", "reject"]:
        raise ValueError("Decisión inválida")

    if "resources" not in decision_data or not isinstance(decision_data["resources"], dict):
        raise ValueError("Formato inválido en 'resources'")

    for resource, qty in decision_data["resources"].items():
        if resource in target_resources:
            raise ValueError(f"No se puede intercambiar recurso objetivo: {resource}")

        if not isinstance(qty, int):
            raise ValueError(f"Cantidad no entera para {resource}")

        if qty < 0:
            raise ValueError(f"Cantidad negativa para {resource}")

        available = inventory.get(resource, 0)
        if qty > available:
            decision_data["resources"][resource] = available

    return decision_data


def actualizar_estado_despues_recibir(recibidos):
    for recurso, cantidad in recibidos.items():
        estado["inventory"][recurso] = estado["inventory"].get(recurso, 0) + cantidad

        if recurso in estado["goal_needs"]:
            estado["goal_needs"][recurso] -= cantidad
            if estado["goal_needs"][recurso] <= 0:
                del estado["goal_needs"][recurso]

    update_target_resources_with_ollama()


def actualizar_estado_despues_enviar(enviados):
    for recurso, cantidad in enviados.items():
        actual = estado["inventory"].get(recurso, 0)
        estado["inventory"][recurso] = max(0, actual - cantidad)

    update_target_resources_with_ollama()


def process_request(sender, requested_resources):
    update_target_resources_with_ollama()

    exchangeable, blocked = split_requested_resources(
        requested_resources,
        estado["target_resources"]
    )

    try:
        result = ollama_decision(
            sender=sender,
            exchangeable_resources=exchangeable,
            inventory=estado["inventory"],
            goal_needs=estado["goal_needs"]
        )
        result = validate_decision(
            result,
            estado["inventory"],
            estado["target_resources"]
        )
    except Exception as e:
        result = basic_decision(exchangeable, estado["inventory"])
        result["reason"] += f" Fallback por error con Ollama: {str(e)}"

    if blocked:
        blocked_list = ", ".join(blocked.keys())
        result["reason"] += f" Recursos bloqueados por ser objetivo: {blocked_list}."

    apply_decision(result)
    return result