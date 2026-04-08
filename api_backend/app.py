from flask import Flask, jsonify, request
from redis import Redis
from flask_cors import CORS

app = Flask(__name__)
CORS(app)


# Conexión a Redis
r = Redis(host='redis-tp3', port=6379, decode_responses=True)

@app.route('/')
def home():
    try:
        respuesta_redis = r.ping()
        return jsonify({
            "mensaje": "¡API Turismo funcionando!",
            "estado_redis": "Conectado" if respuesta_redis else "Error"
        })
    except Exception as e:
        return jsonify({"error_conexion": str(e)}), 500

@app.route('/agregar_lugar', methods=['POST'])
def agregar_lugar():
    try:
        datos = request.get_json()

        grupo = datos.get('grupo')       
        nombre = datos.get('nombre')     
        longitud = datos.get('longitud')
        latitud = datos.get('latitud')  

        if not all([grupo, nombre, longitud is not None, latitud is not None]):
            return jsonify({"error": "Faltan datos requeridos"}), 400

        longitud = float(longitud)
        latitud = float(latitud)

        # Guardamos en Redis
        r.geoadd(grupo, (longitud, latitud, nombre))

        return jsonify({"mensaje": f"'{nombre}' agregado exitosamente a '{grupo}'"}), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/buscar_cercanos', methods=['GET'])
def buscar_cercanos():
    try:
        grupo = request.args.get('grupo')
        longitud = request.args.get('longitud')
        latitud = request.args.get('latitud')
        
        radio = 5 
        unidad = 'km'

        if not all([grupo, longitud, latitud]):
            return jsonify({"error": "Faltan parámetros (grupo, longitud, latitud)"}), 400

        longitud = float(longitud)
        latitud = float(latitud)

        # AGREGAMOS withcoord=True para que Redis nos devuelva las coordenadas exactas de cada lugar
        lugares_cercanos = r.georadius(
            grupo, longitud, latitud, radio, unit=unidad, 
            withdist=True, withcoord=True, sort='ASC' 
        )

        resultados = []
        for lugar in lugares_cercanos:
            # lugar ahora es una lista así: ['Nombre', Distancia, (Longitud, Latitud)]
            resultados.append({
                "lugar": lugar[0],
                "distancia_km": round(lugar[1], 2),
                "longitud": lugar[2][0], # <-- Extraemos longitud
                "latitud": lugar[2][1]   # <-- Extraemos latitud
            })

        return jsonify({
            "ubicacion_usuario": {"longitud": longitud, "latitud": latitud},
            "radio_busqueda": f"{radio} {unidad}",
            "grupo": grupo,
            "lugares_encontrados": resultados
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/distancia', methods=['GET'])
def calcular_distancia():
    try:
        # Recibimos los parámetros
        grupo = request.args.get('grupo')
        lugar = request.args.get('lugar') # El nombre del lugar que eligió (Ej: "Cerveceria 7 Colinas")
        longitud = request.args.get('longitud')
        latitud = request.args.get('latitud')

        if not all([grupo, lugar, longitud, latitud]):
            return jsonify({"error": "Faltan parámetros (grupo, lugar, longitud, latitud)"}), 400

        longitud = float(longitud)
        latitud = float(latitud)

        # 1. Guardamos temporalmente al usuario en la base de datos
        r.geoadd(grupo, (longitud, latitud, "Usuario_Temp"))

        # 2. Calculamos la distancia exacta con GEODIST
        distancia = r.geodist(grupo, "Usuario_Temp", lugar, unit='km')

        # 3. Borramos al "Usuario_Temp" usando ZREM (los índices GEO son listas ordenadas o 'Sorted Sets' en Redis)
        r.zrem(grupo, "Usuario_Temp")

        # Si 'distancia' es None, significa que el usuario escribió mal el nombre del lugar
        if distancia is None:
            return jsonify({"error": f"El lugar '{lugar}' no se encontró en el grupo '{grupo}'"}), 404

        return jsonify({
            "origen": "Tu ubicación actual",
            "destino": lugar,
            "distancia_exacta_km": round(distancia, 2)
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500



if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

