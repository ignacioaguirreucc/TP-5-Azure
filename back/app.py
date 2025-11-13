from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor
import os

app = Flask(__name__)
CORS(app)

# Configuración de base de datos
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'database': os.getenv('DB_NAME', 'tareas_db'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', 'root'),
    'port': os.getenv('DB_PORT', '5432')
}

def get_db():
    """Conexión a PostgreSQL"""
    return psycopg2.connect(**DB_CONFIG)

def init_db():
    """Crear tabla de tareas"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tareas (
            id SERIAL PRIMARY KEY,
            titulo VARCHAR(255) NOT NULL,
            descripcion TEXT,
            completada BOOLEAN DEFAULT FALSE,
            prioridad VARCHAR(10) DEFAULT 'media',
            categoria VARCHAR(50),
            fecha_limite DATE,
            fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            fecha_completada TIMESTAMP
        )
    ''')
    conn.commit()
    cursor.close()
    conn.close()
    print("✅ Base de datos inicializada")

@app.route('/')
def servir_frontend():
    return send_from_directory('../front', 'index.html')

@app.route('/api')
def info_api():
    return jsonify({
        "mensaje": "🚀 API de Tareas funcionando!",
        "version": "2.0",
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
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute("SELECT * FROM tareas ORDER BY fecha_creacion DESC")
    tareas = [formatear_tarea(dict(row)) for row in cursor.fetchall()]
    
    cursor.close()
    conn.close()
    
    return jsonify({
        "tareas": tareas,
        "total": len(tareas)
    })

@app.route('/tareas', methods=['POST'])
def crear_tarea():
    datos = request.get_json()
    
    if not datos or 'titulo' not in datos:
        return jsonify({"error": "El título es obligatorio"}), 400
    
    titulo = datos['titulo']
    descripcion = datos.get('descripcion', '')
    prioridad = datos.get('prioridad', 'media')
    categoria = datos.get('categoria', '')
    fecha_limite = datos.get('fecha_limite', None)
    
    # Validar prioridad
    if prioridad not in ['baja', 'media', 'alta']:
        return jsonify({"error": "Prioridad inválida. Debe ser: baja, media o alta"}), 400
    
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute(
        """INSERT INTO tareas (titulo, descripcion, prioridad, categoria, fecha_limite) 
           VALUES (%s, %s, %s, %s, %s) RETURNING *""",
        (titulo, descripcion, prioridad, categoria, fecha_limite)
    )
    nueva_tarea = dict(cursor.fetchone())
    conn.commit()
    
    if nueva_tarea['fecha_creacion']:
        nueva_tarea['fecha_creacion'] = nueva_tarea['fecha_creacion'].isoformat()
    if nueva_tarea.get('fecha_limite'):
        nueva_tarea['fecha_limite'] = str(nueva_tarea['fecha_limite'])
    
    cursor.close()
    conn.close()
    
    return jsonify({
        "mensaje": "Tarea creada exitosamente",
        "tarea": nueva_tarea
    }), 201

@app.route('/tareas/<int:tarea_id>/completar', methods=['PUT'])
def completar_tarea(tarea_id):
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute(
        "UPDATE tareas SET completada = TRUE, fecha_completada = CURRENT_TIMESTAMP WHERE id = %s RETURNING *",
        (tarea_id,)
    )
    
    if cursor.rowcount == 0:
        cursor.close()
        conn.close()
        return jsonify({"error": "Tarea no encontrada"}), 404
    
    tarea = dict(cursor.fetchone())
    conn.commit()
    
    if tarea['fecha_creacion']:
        tarea['fecha_creacion'] = tarea['fecha_creacion'].isoformat()
    if tarea.get('fecha_completada'):
        tarea['fecha_completada'] = tarea['fecha_completada'].isoformat()
    
    cursor.close()
    conn.close()
    
    return jsonify({
        "mensaje": "Tarea completada",
        "tarea": tarea
    })

@app.route('/tareas/<int:tarea_id>', methods=['GET'])
def obtener_tarea_por_id(tarea_id):
    """Obtener una tarea específica por ID - Ideal para tests unitarios"""
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute("SELECT * FROM tareas WHERE id = %s", (tarea_id,))
    tarea = cursor.fetchone()
    
    cursor.close()
    conn.close()
    
    if not tarea:
        return jsonify({"error": "Tarea no encontrada"}), 404
    
    tarea = dict(tarea)
    if tarea['fecha_creacion']:
        tarea['fecha_creacion'] = tarea['fecha_creacion'].isoformat()
    if tarea.get('fecha_completada'):
        tarea['fecha_completada'] = tarea['fecha_completada'].isoformat()
    
    return jsonify({"tarea": tarea})

@app.route('/tareas/<int:tarea_id>', methods=['PUT'])
def actualizar_tarea(tarea_id):
    """Actualizar título y descripción de una tarea - Ideal para tests"""
    datos = request.get_json()
    
    if not datos:
        return jsonify({"error": "No se enviaron datos"}), 400
    
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    # Construir query dinámicamente según los campos enviados
    campos = []
    valores = []
    
    if 'titulo' in datos:
        campos.append("titulo = %s")
        valores.append(datos['titulo'])
    
    if 'descripcion' in datos:
        campos.append("descripcion = %s")
        valores.append(datos['descripcion'])
    
    if not campos:
        cursor.close()
        conn.close()
        return jsonify({"error": "No hay campos para actualizar"}), 400
    
    valores.append(tarea_id)
    query = f"UPDATE tareas SET {', '.join(campos)} WHERE id = %s RETURNING *"
    
    cursor.execute(query, valores)
    
    if cursor.rowcount == 0:
        cursor.close()
        conn.close()
        return jsonify({"error": "Tarea no encontrada"}), 404
    
    tarea = dict(cursor.fetchone())
    conn.commit()
    
    if tarea['fecha_creacion']:
        tarea['fecha_creacion'] = tarea['fecha_creacion'].isoformat()
    if tarea.get('fecha_completada'):
        tarea['fecha_completada'] = tarea['fecha_completada'].isoformat()
    
    cursor.close()
    conn.close()
    
    return jsonify({
        "mensaje": "Tarea actualizada exitosamente",
        "tarea": tarea
    })

@app.route('/tareas/<int:tarea_id>/descompletar', methods=['PUT'])
def marcar_pendiente(tarea_id):
    """Marcar una tarea como pendiente - Útil para tests de cambio de estado"""
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute(
        "UPDATE tareas SET completada = FALSE, fecha_completada = NULL WHERE id = %s RETURNING *",
        (tarea_id,)
    )
    
    if cursor.rowcount == 0:
        cursor.close()
        conn.close()
        return jsonify({"error": "Tarea no encontrada"}), 404
    
    tarea = dict(cursor.fetchone())
    conn.commit()
    
    if tarea['fecha_creacion']:
        tarea['fecha_creacion'] = tarea['fecha_creacion'].isoformat()
    
    cursor.close()
    conn.close()
    
    return jsonify({
        "mensaje": "Tarea marcada como pendiente",
        "tarea": tarea
    })

@app.route('/tareas/buscar', methods=['GET'])
def buscar_tareas():
    """Buscar tareas por título o descripción - Ideal para tests de búsqueda"""
    query = request.args.get('q', '')
    
    if not query:
        return jsonify({"error": "Parámetro 'q' es requerido"}), 400
    
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute(
        "SELECT * FROM tareas WHERE titulo ILIKE %s OR descripcion ILIKE %s ORDER BY fecha_creacion DESC",
        (f'%{query}%', f'%{query}%')
    )
    tareas = [dict(row) for row in cursor.fetchall()]
    
    for tarea in tareas:
        if tarea['fecha_creacion']:
            tarea['fecha_creacion'] = tarea['fecha_creacion'].isoformat()
        if tarea.get('fecha_completada'):
            tarea['fecha_completada'] = tarea['fecha_completada'].isoformat()
    
    cursor.close()
    conn.close()
    
    return jsonify({
        "tareas": tareas,
        "total": len(tareas),
        "query": query
    })

@app.route('/tareas/estadisticas', methods=['GET'])
def obtener_estadisticas():
    """Obtener estadísticas de tareas - Perfecta para tests de lógica de negocio"""
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    # Total de tareas
    cursor.execute("SELECT COUNT(*) as total FROM tareas")
    total = cursor.fetchone()['total']
    
    # Tareas completadas
    cursor.execute("SELECT COUNT(*) as completadas FROM tareas WHERE completada = TRUE")
    completadas = cursor.fetchone()['completadas']
    
    # Tareas pendientes
    cursor.execute("SELECT COUNT(*) as pendientes FROM tareas WHERE completada = FALSE")
    pendientes = cursor.fetchone()['pendientes']
    
    cursor.close()
    conn.close()
    
    porcentaje_completado = (completadas / total * 100) if total > 0 else 0
    
    return jsonify({
        "total": total,
        "completadas": completadas,
        "pendientes": pendientes,
        "porcentaje_completado": round(porcentaje_completado, 2)
    })

def formatear_tarea(tarea):
    """Helper para formatear fechas de una tarea"""
    if tarea.get('fecha_creacion'):
        tarea['fecha_creacion'] = tarea['fecha_creacion'].isoformat()
    if tarea.get('fecha_completada'):
        tarea['fecha_completada'] = tarea['fecha_completada'].isoformat()
    if tarea.get('fecha_limite'):
        tarea['fecha_limite'] = str(tarea['fecha_limite'])
    return tarea

@app.route('/tareas/filtrar', methods=['GET'])
def filtrar_tareas():
    """Filtrar tareas por prioridad, categoría, estado - Ideal para tests complejos"""
    prioridad = request.args.get('prioridad', None)
    categoria = request.args.get('categoria', None)
    completada = request.args.get('completada', None)
    
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    query = "SELECT * FROM tareas WHERE 1=1"
    params = []
    
    if prioridad:
        query += " AND prioridad = %s"
        params.append(prioridad)
    
    if categoria:
        query += " AND categoria ILIKE %s"
        params.append(f'%{categoria}%')
    
    if completada is not None:
        completada_bool = completada.lower() == 'true'
        query += " AND completada = %s"
        params.append(completada_bool)
    
    query += " ORDER BY fecha_creacion DESC"
    
    cursor.execute(query, params)
    tareas = [formatear_tarea(dict(row)) for row in cursor.fetchall()]
    
    cursor.close()
    conn.close()
    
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
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute(
        """SELECT * FROM tareas 
           WHERE fecha_limite < CURRENT_DATE 
           AND completada = FALSE 
           ORDER BY fecha_limite ASC"""
    )
    tareas = [formatear_tarea(dict(row)) for row in cursor.fetchall()]
    
    cursor.close()
    conn.close()
    
    return jsonify({
        "tareas": tareas,
        "total": len(tareas)
    })

@app.route('/tareas/proximas', methods=['GET'])
def obtener_tareas_proximas():
    """Obtener tareas con fecha límite en los próximos 7 días"""
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute(
        """SELECT * FROM tareas 
           WHERE fecha_limite BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '7 days'
           AND completada = FALSE 
           ORDER BY fecha_limite ASC"""
    )
    tareas = [formatear_tarea(dict(row)) for row in cursor.fetchall()]
    
    cursor.close()
    conn.close()
    
    return jsonify({
        "tareas": tareas,
        "total": len(tareas)
    })

@app.route('/tareas/categorias', methods=['GET'])
def obtener_categorias():
    """Listar todas las categorías únicas con conteo de tareas"""
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute(
        """SELECT categoria, COUNT(*) as total 
           FROM tareas 
           WHERE categoria IS NOT NULL AND categoria != '' 
           GROUP BY categoria 
           ORDER BY total DESC"""
    )
    categorias = [dict(row) for row in cursor.fetchall()]
    
    cursor.close()
    conn.close()
    
    return jsonify({"categorias": categorias})

@app.route('/tareas/exportar', methods=['GET'])
def exportar_tareas():
    """Exportar todas las tareas en formato JSON completo"""
    conn = get_db()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute("SELECT * FROM tareas ORDER BY fecha_creacion DESC")
    tareas = [formatear_tarea(dict(row)) for row in cursor.fetchall()]
    
    cursor.close()
    conn.close()
    
    return jsonify({
        "tareas": tareas,
        "total": len(tareas),
        "exportado_en": datetime.now().isoformat()
    })

@app.route('/tareas/completadas', methods=['DELETE'])
def eliminar_completadas():
    """Eliminar todas las tareas completadas - Útil para limpieza"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tareas WHERE completada = TRUE")
    cantidad = cursor.rowcount
    conn.commit()
    
    cursor.close()
    conn.close()
    
    return jsonify({
        "mensaje": f"{cantidad} tarea(s) completada(s) eliminada(s)",
        "cantidad": cantidad
    })

@app.route('/tareas/<int:tarea_id>', methods=['DELETE'])
def eliminar_tarea(tarea_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tareas WHERE id = %s", (tarea_id,))
    
    if cursor.rowcount > 0:
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"mensaje": "Tarea eliminada exitosamente"})
    else:
        cursor.close()
        conn.close()
        return jsonify({"error": "Tarea no encontrada"}), 404

if __name__ == '__main__':
    print("🚀 Iniciando Gestor de Tareas...")
    print("💾 Base de datos: PostgreSQL")
    print("🌐 Frontend: http://localhost:5000")
    
    init_db()
    
    app.run(debug=True, host='0.0.0.0', port=5000)