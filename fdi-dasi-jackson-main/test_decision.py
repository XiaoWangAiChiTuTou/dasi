# _*_ coding : utf-8 _*_
# @Time : 2026/3/9 20:32
# @Author : Wang Jingyuan
# @File : test_decision.py
# @project : fdi-dasi-jackson-main
from decision_engine import (
    inicializar_estado,
    estado,
    process_request,
    actualizar_estado_despues_recibir,
)

inicializar_estado(
    inventory={"arroz": 0, "madera": 4, "tela": 3, "piedra": 2},
    goal_needs={"arroz": 1, "oro": 2}
)

print("Estado inicial:")
print(estado)

from decision_engine import (
    inicializar_estado,
    estado,
    process_request,
    actualizar_estado_despues_recibir,
    apply_decision,
)

inicializar_estado(
    inventory={"arroz": 0, "madera": 4, "tela": 3, "piedra": 2},
    goal_needs={"arroz": 1, "oro": 2}
)

print("Estado inicial:")
print(estado)

resultado = process_request(
    sender="grupo7",
    requested_resources={"arroz": 1, "madera": 2}
)

print("Resultado de petición:")
print(resultado)

apply_decision(resultado)

print("Estado después de enviar recursos:")
print(estado)

actualizar_estado_despues_recibir({"arroz": 1})

print("Estado después de recibir arroz:")
print(estado)