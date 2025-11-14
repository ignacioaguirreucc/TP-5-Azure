from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from datetime import datetime
from pymongo import MongoClient
from bson import ObjectId
import os


app = Flask(__name__)
CORS(app)

# Configuración de MongoDB
MONGO_URI = os.getenv('MONGO_URI', 'mongodb://localhost:27017/')
DB_NAME = os.getenv('DB_NAME', 'tareas_db')

# Cliente de MongoDB
client = MongoClient(MONGO_URI)
db = client[DB_NAME]
tareas_collection = db['tareas']

def init_db():
    """Inicializar colección de MongoDB con índices"""
    try:
        # Crear índices para mejorar performance
        tareas_collection.create_index('fecha_creacion')
        tareas_collection.create_index('prioridad')
        tareas_collection.create_index('categoria')
        tareas_collection.create_index('completada')
        print("✅ Base de datos MongoDB inicializada")
    except Exception as e:
        print(f"⚠️  Error inicializando DB: {e}")

def serializar_tarea(tarea):
    """Convertir ObjectId a string y fechas a ISO format"""
    if tarea:
        tarea['_id'] = str(tarea['_id'])
        if 'fecha_creacion' in tarea and isinstance(tarea['fecha_creacion'], datetime):
            tarea['fecha_creacion'] = tarea['fecha_creacion'].isoformat()
        if 'fecha_completada' in tarea and isinstance(tarea['fecha_completada'], datetime):
            tarea['fecha_completada'] = tarea['fecha_completada'].isoformat()
        if 'fecha_limite' in tarea and isinstance(tarea['fecha_limite'], datetime):
            tarea['fecha_limite'] = tarea['fecha_limite'].strftime('%Y-%m-%d')
    return tarea

@app.route('/')
def servir_frontend():
    """Servir el frontend (intenta carpeta de desarrollo y luego raíz para despliegue)"""
    # Intento 1: carpeta de desarrollo ../front
    try:
        return send_from_directory('../front', 'index.html')
    except Exception:
        pass

    # Intento 2: raíz del paquete (útil en despliegues como Azure)
    try:
        return send_from_directory('.', 'index.html')
    except Exception:
        return jsonify({
            "mensaje": "Frontend no disponible",
            "api": "/api"
        })

@app.route('/api')
def info_api():
    return jsonify({
        "mensaje": "🚀 API de Tareas funcionando!",
        "version": "2.0",
        "database": "MongoDB",
        "endpoints": {
            "GET /tareas": "Ver todas las tareas",
            "GET /tareas/<id>": "Obtener una tarea por ID",
            "POST /tareas": "Crear nueva tarea (soporta: titulo, descripcion, prioridad, categoria, fecha_limite)",
            "PUT /tareas/<id>": "Actualizar título/descripción de una tarea",
            "PUT /tareas/<id>/completar": "Completar una tarea",
            "PUT /tareas/<id>/descompletar": "Marcar tarea como pendiente",
            "DELETE /tareas/<id>": "Eliminar una tarea",
            "DELETE /tareas/completadas": "Eliminar todas las tareas completadas",
            "GET /tareas/buscar?q=<query>": "Buscar tareas por título o descripción",
            "GET /tareas/filtrar?prioridad=&categoria=&completada=": "Filtrar tareas por múltiples criterios",
            "GET /tareas/vencidas": "Obtener tareas vencidas (fecha límite pasada)",
            "GET /tareas/proximas": "Obtener tareas con fecha límite en próximos 7 días",
            "GET /tareas/categorias": "Listar todas las categorías con conteo",
            "GET /tareas/estadisticas": "Obtener estadísticas de tareas",
            "GET /tareas/exportar": "Exportar todas las tareas en JSON"
        }
    })

@app.route('/tareas', methods=['GET'])
def obtener_tareas():
    tareas = list(tareas_collection.find().sort('fecha_creacion', -1))
    tareas = [serializar_tarea(tarea) for tarea in tareas]
    
    return jsonify({
        "tareas": tareas,
        "total": len(tareas)
    })

@app.route('/tareas', methods=['POST'])
def crear_tarea():
    datos = request.get_json()
    
    if not datos or 'titulo' not in datos:
        return jsonify({"error": "El título es obligatorio"}), 400
    
    prioridad = datos.get('prioridad', 'media')
    
    # Validar prioridad
    if prioridad not in ['baja', 'media', 'alta']:
        return jsonify({"error": "Prioridad inválida. Debe ser: baja, media o alta"}), 400
    
    nueva_tarea = {
        "titulo": datos['titulo'],
        "descripcion": datos.get('descripcion', ''),
        "prioridad": prioridad,
        "categoria": datos.get('categoria', ''),
        "completada": False,
        "fecha_creacion": datetime.now(),
        "fecha_completada": None
    }
    
    # Agregar fecha límite si existe
    if datos.get('fecha_limite'):
        try:
            nueva_tarea['fecha_limite'] = datetime.strptime(datos['fecha_limite'], '%Y-%m-%d')
        except:
            return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400
    
    resultado = tareas_collection.insert_one(nueva_tarea)
    nueva_tarea['_id'] = str(resultado.inserted_id)
    
    return jsonify({
        "mensaje": "Tarea creada exitosamente",
        "tarea": serializar_tarea(nueva_tarea)
    }), 201

@app.route('/tareas/<tarea_id>/completar', methods=['PUT'])
def completar_tarea(tarea_id):
    try:
        resultado = tareas_collection.find_one_and_update(
            {"_id": ObjectId(tarea_id)},
            {
                "$set": {
                    "completada": True,
                    "fecha_completada": datetime.now()
                }
            },
            return_document=True
        )
        
        if not resultado:
            return jsonify({"error": "Tarea no encontrada"}), 404
        
        return jsonify({
            "mensaje": "Tarea completada",
            "tarea": serializar_tarea(resultado)
        })
    except:
        return jsonify({"error": "ID de tarea inválido"}), 400

@app.route('/tareas/<tarea_id>', methods=['GET'])
def obtener_tarea_por_id(tarea_id):
    """Obtener una tarea específica por ID"""
    try:
        tarea = tareas_collection.find_one({"_id": ObjectId(tarea_id)})
        if not tarea:
            return jsonify({"error": "Tarea no encontrada"}), 404
        
        return jsonify({"tarea": serializar_tarea(tarea)})
    except:
        return jsonify({"error": "ID de tarea inválido"}), 400

@app.route('/tareas/<tarea_id>', methods=['PUT'])
def actualizar_tarea(tarea_id):
    """Actualizar título y descripción de una tarea"""
    datos = request.get_json()
    
    if not datos:
        return jsonify({"error": "No se enviaron datos"}), 400
    
    campos_actualizar = {}
    
    if 'titulo' in datos:
        campos_actualizar['titulo'] = datos['titulo']
    
    if 'descripcion' in datos:
        campos_actualizar['descripcion'] = datos['descripcion']
    
    if not campos_actualizar:
        return jsonify({"error": "No hay campos para actualizar"}), 400
    
    try:
        resultado = tareas_collection.find_one_and_update(
            {"_id": ObjectId(tarea_id)},
            {"$set": campos_actualizar},
            return_document=True
        )
        
        if not resultado:
            return jsonify({"error": "Tarea no encontrada"}), 404
        
        return jsonify({
            "mensaje": "Tarea actualizada exitosamente",
            "tarea": serializar_tarea(resultado)
        })
    except:
        return jsonify({"error": "ID de tarea inválido"}), 400

@app.route('/tareas/<tarea_id>/descompletar', methods=['PUT'])
def marcar_pendiente(tarea_id):
    """Marcar una tarea como pendiente"""
    try:
        resultado = tareas_collection.find_one_and_update(
            {"_id": ObjectId(tarea_id)},
            {
                "$set": {
                    "completada": False,
                    "fecha_completada": None
                }
            },
            return_document=True
        )
        
        if not resultado:
            return jsonify({"error": "Tarea no encontrada"}), 404
        
        return jsonify({
            "mensaje": "Tarea marcada como pendiente",
            "tarea": serializar_tarea(resultado)
        })
    except:
        return jsonify({"error": "ID de tarea inválido"}), 400

@app.route('/tareas/buscar', methods=['GET'])
def buscar_tareas():
    """Buscar tareas por título o descripción"""
    query = request.args.get('q', '')
    
    if not query:
        return jsonify({"error": "Parámetro 'q' es requerido"}), 400
    
    # Búsqueda con regex (case insensitive)
    filtro = {
        "$or": [
            {"titulo": {"$regex": query, "$options": "i"}},
            {"descripcion": {"$regex": query, "$options": "i"}}
        ]
    }
    
    tareas = list(tareas_collection.find(filtro).sort('fecha_creacion', -1))
    tareas = [serializar_tarea(tarea) for tarea in tareas]
    
    return jsonify({
        "tareas": tareas,
        "total": len(tareas),
        "query": query
    })

@app.route('/tareas/estadisticas', methods=['GET'])
def obtener_estadisticas():
    """Obtener estadísticas de tareas"""
    total = tareas_collection.count_documents({})
    completadas = tareas_collection.count_documents({"completada": True})
    pendientes = tareas_collection.count_documents({"completada": False})
    
    porcentaje_completado = (completadas / total * 100) if total > 0 else 0
    
    return jsonify({
        "total": total,
        "completadas": completadas,
        "pendientes": pendientes,
        "porcentaje_completado": round(porcentaje_completado, 2)
    })

@app.route('/tareas/filtrar', methods=['GET'])
def filtrar_tareas():
    """Filtrar tareas por prioridad, categoría, estado"""
    prioridad = request.args.get('prioridad', None)
    categoria = request.args.get('categoria', None)
    completada = request.args.get('completada', None)
    
    filtro = {}
    
    if prioridad:
        filtro['prioridad'] = prioridad
    
    if categoria:
        filtro['categoria'] = {"$regex": categoria, "$options": "i"}
    
    if completada is not None:
        filtro['completada'] = completada.lower() == 'true'
    
    tareas = list(tareas_collection.find(filtro).sort('fecha_creacion', -1))
    tareas = [serializar_tarea(tarea) for tarea in tareas]
    
    return jsonify({
        "tareas": tareas,
        "total": len(tareas),
        "filtros": {
            "prioridad": prioridad,
            "categoria": categoria,
            "completada": completada
        }
    })

@app.route('/tareas/vencidas', methods=['GET'])
def obtener_tareas_vencidas():
    """Obtener tareas vencidas (fecha límite pasada y no completadas)"""
    filtro = {
        "fecha_limite": {"$lt": datetime.now()},
        "completada": False
    }
    
    tareas = list(tareas_collection.find(filtro).sort('fecha_limite', 1))
    tareas = [serializar_tarea(tarea) for tarea in tareas]
    
    return jsonify({
        "tareas": tareas,
        "total": len(tareas)
    })

@app.route('/tareas/proximas', methods=['GET'])
def obtener_tareas_proximas():
    """Obtener tareas con fecha límite en los próximos 7 días"""
    from datetime import timedelta
    hoy = datetime.now()
    siete_dias = hoy + timedelta(days=7)
    
    filtro = {
        "fecha_limite": {
            "$gte": hoy,
            "$lte": siete_dias
        },
        "completada": False
    }
    
    tareas = list(tareas_collection.find(filtro).sort('fecha_limite', 1))
    tareas = [serializar_tarea(tarea) for tarea in tareas]
    
    return jsonify({
        "tareas": tareas,
        "total": len(tareas)
    })

@app.route('/tareas/categorias', methods=['GET'])
def obtener_categorias():
    """Listar todas las categorías únicas con conteo de tareas"""
    pipeline = [
        {"$match": {"categoria": {"$ne": ""}}},
        {"$group": {
            "_id": "$categoria",
            "total": {"$sum": 1}
        }},
        {"$project": {
            "_id": 0,
            "categoria": "$_id",
            "total": 1
        }},
        {"$sort": {"total": -1}}
    ]
    
    categorias = list(tareas_collection.aggregate(pipeline))
    
    return jsonify({"categorias": categorias})

@app.route('/tareas/exportar', methods=['GET'])
def exportar_tareas():
    """Exportar todas las tareas en formato JSON completo"""
    tareas = list(tareas_collection.find().sort('fecha_creacion', -1))
    tareas = [serializar_tarea(tarea) for tarea in tareas]
    
    return jsonify({
        "tareas": tareas,
        "total": len(tareas),
        "exportado_en": datetime.now().isoformat()
    })

@app.route('/tareas/completadas', methods=['DELETE'])
def eliminar_completadas():
    """Eliminar todas las tareas completadas"""
    resultado = tareas_collection.delete_many({"completada": True})
    
    return jsonify({
        "mensaje": f"{resultado.deleted_count} tarea(s) completada(s) eliminada(s)",
        "cantidad": resultado.deleted_count
    })

@app.route('/tareas/<tarea_id>', methods=['DELETE'])
def eliminar_tarea(tarea_id):
    try:
        resultado = tareas_collection.delete_one({"_id": ObjectId(tarea_id)})
        
        if resultado.deleted_count > 0:
            return jsonify({"mensaje": "Tarea eliminada exitosamente"})
        else:
            return jsonify({"error": "Tarea no encontrada"}), 404
    except:
        return jsonify({"error": "ID de tarea inválido"}), 400

if __name__ == '__main__':
    print("🚀 Iniciando Gestor de Tareas...")
    print("💾 Base de datos: MongoDB")
    print("🌐 Frontend: http://localhost:5000")
    
    init_db()
    
    app.run(debug=True, host='0.0.0.0', port=5000)