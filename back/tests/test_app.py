import json
import mongomock
from datetime import datetime
from back import app as app_module  # importamos el módulo back/app.py

# ---------- SETUP GLOBAL DEL MÓDULO (Arrange común) ----------

# Reemplazo la colección real por una colección en memoria (mock)
app_module.tareas_collection = mongomock.MongoClient().db.tareas

# Obtenemos la app de Flask
app = app_module.app
app.testing = True  # modo testing
client = app.test_client()


# ---------- TESTS ----------

def test_crear_tarea_ok():
    """
    Arrange: preparo un JSON de tarea válida
    Act: llamo al endpoint POST /tareas
    Assert: me devuelve 201 y la tarea creada
    """
    nueva_tarea = {
        "titulo": "Estudiar Ing de Software",
        "descripcion": "Leer guía de unit tests",
        "prioridad": "alta",
        "categoria": "Facultad",
        "fecha_limite": "2025-11-30"
    }

    response = client.post(
        "/tareas",
        data=json.dumps(nueva_tarea),
        content_type="application/json"
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["mensaje"] == "Tarea creada exitosamente"
    assert data["tarea"]["titulo"] == "Estudiar Ing de Software"
    assert data["tarea"]["prioridad"] == "alta"
    # la tarea debe venir con un _id
    assert "_id" in data["tarea"]


def test_crear_tarea_sin_titulo_devuelve_400():
    """
    Arrange: JSON sin título
    Act: POST /tareas
    Assert: status 400 y mensaje de error
    """
    tarea_sin_titulo = {
        "descripcion": "Falta el título"
    }

    response = client.post(
        "/tareas",
        data=json.dumps(tarea_sin_titulo),
        content_type="application/json"
    )

    assert response.status_code == 400
    data = response.get_json()
    assert "El título es obligatorio" in data["error"]


def test_completar_tarea_cambia_estado_y_fecha():
    """
    Arrange: inserto una tarea pendiente en la colección mock
    Act: PUT /tareas/<id>/completar
    Assert: queda completada y con fecha_completada
    """
    # inserto tarea pendiente en la BD falsa
    result = app_module.tareas_collection.insert_one({
        "titulo": "Hacer TP6",
        "descripcion": "",
        "prioridad": "media",
        "categoria": "Facultad",
        "completada": False,
        "fecha_creacion": datetime.now(),
        "fecha_completada": None
    })
    tarea_id = str(result.inserted_id)

    response = client.put(f"/tareas/{tarea_id}/completar")

    assert response.status_code == 200
    data = response.get_json()
    tarea = data["tarea"]

    assert tarea["completada"] is True
    assert tarea["fecha_completada"] is not None


def test_buscar_tareas_filtra_por_titulo():
    """
    Arrange: cargo varias tareas en la colección mock
    Act: GET /tareas/buscar?q=TP6
    Assert: solo trae las que matchean con el texto
    """
    app_module.tareas_collection.delete_many({})  # limpio colección

    app_module.tareas_collection.insert_many([
        {
            "titulo": "TP6 Pruebas Unitarias",
            "descripcion": "Back + Front",
            "prioridad": "alta",
            "categoria": "Facultad",
            "completada": False,
            "fecha_creacion": datetime.now()
        },
        {
            "titulo": "Comprar comida",
            "descripcion": "Supermercado",
            "prioridad": "baja",
            "categoria": "Personal",
            "completada": False,
            "fecha_creacion": datetime.now()
        }
    ])

    response = client.get("/tareas/buscar?q=TP6")

    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 1
    assert data["tareas"][0]["titulo"] == "TP6 Pruebas Unitarias"


def test_crear_tarea_con_prioridad_invalida_devuelve_400():
    """
    Arrange: JSON con prioridad inválida
    Act: POST /tareas
    Assert: status 400 y mensaje de error de prioridad
    """
    tarea = {
        "titulo": "Tarea rara",
        "descripcion": "prioridad mal escrita",
        "prioridad": "urgente"  # NO es baja/media/alta
    }

    response = client.post(
        "/tareas",
        data=json.dumps(tarea),
        content_type="application/json"
    )

    assert response.status_code == 400
    data = response.get_json()
    assert "Prioridad inválida" in data["error"]


def test_buscar_sin_query_devuelve_400():
    """
    Arrange: no mando parámetro q
    Act: GET /tareas/buscar sin q
    Assert: status 400 y mensaje de parámetro requerido
    """
    response = client.get("/tareas/buscar")

    assert response.status_code == 400
    data = response.get_json()
    assert "Parámetro 'q' es requerido" in data["error"]


def test_completar_tarea_id_invalido_devuelve_400():
    """
    Arrange: id que no es un ObjectId válido
    Act: PUT /tareas/<id>/completar con id inválido
    Assert: status 400 y mensaje de ID inválido
    """
    response = client.put("/tareas/123/completar")  # 123 no es ObjectId

    assert response.status_code == 400
    data = response.get_json()
    assert "ID de tarea inválido" in data["error"]
